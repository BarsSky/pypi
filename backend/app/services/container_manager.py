"""
Модуль управления контейнерами с разделением ответственности.

Этот модуль предоставляет отдельные классы для разных режимов работы:
- WrapperContainerManager: Управление через HTTP API wrapper
- DockerContainerManager: Прямое управление через Docker SDK (legacy)

Оба класса реализуют общий интерфейс ContainerManagerProtocol.

Пример использования:
    from app.services.container_manager import create_container_manager
    
    manager = create_container_manager()
    status = manager.get_status()
    if status and status.status == "running":
        print("Container is running")
"""
import os
import asyncio
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Dict, Any, List, AsyncGenerator, Protocol
from dataclasses import dataclass, field
from datetime import datetime
import structlog

from app.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class ContainerStatus:
    """Статус контейнера"""
    container_id: str
    name: str
    status: str  # running, stopped, paused, restarting, dead, created, exited
    image: str
    created_at: str
    started_at: Optional[str] = None
    health: Optional[str] = None
    ports: Dict[str, Any] = field(default_factory=dict)
    volumes: Dict[str, Any] = field(default_factory=dict)
    environment: Dict[str, str] = field(default_factory=dict)
    logs: str = ""
    error: Optional[str] = None


@dataclass
class ValidationResult:
    """Результат валидации конфигурации"""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    config_path: Optional[str] = None
    mirror_path: Optional[str] = None


class ContainerManagerProtocol(Protocol):
    """Протокол для менеджеров контейнеров"""
    
    async def start(self, repo_path: Optional[str] = None) -> ContainerStatus:
        """Запуск контейнера"""
        ...
    
    async def stop(self, timeout: int = 10) -> ContainerStatus:
        """Остановка контейнера"""
        ...
    
    async def restart(self, timeout: int = 10) -> ContainerStatus:
        """Перезапуск контейнера"""
        ...
    
    async def remove(self) -> bool:
        """Удаление контейнера"""
        ...
    
    def get_status(self) -> Optional[ContainerStatus]:
        """Получение статуса контейнера"""
        ...
    
    def validate_config(self, repo_path: Optional[str] = None) -> ValidationResult:
        """Валидация конфигурации"""
        ...
    
    async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
        """Потоковая передача логов"""
        ...


class BaseContainerManager(ABC):
    """Базовый класс для менеджеров контейнеров"""
    
    BANDERSNATCH_CONTAINER_NAME = "bandersnatch-mirror"
    
    def __init__(self):
        self._initialized = False
    
    @abstractmethod
    async def start(self, repo_path: Optional[str] = None) -> ContainerStatus:
        """Запуск контейнера"""
        pass
    
    @abstractmethod
    async def stop(self, timeout: int = 10) -> ContainerStatus:
        """Остановка контейнера"""
        pass
    
    @abstractmethod
    async def restart(self, timeout: int = 10) -> ContainerStatus:
        """Перезапуск контейнера"""
        pass
    
    @abstractmethod
    async def remove(self) -> bool:
        """Удаление контейнера"""
        pass
    
    @abstractmethod
    def get_status(self) -> Optional[ContainerStatus]:
        """Получение статуса контейнера"""
        pass
    
    @abstractmethod
    def validate_config(self, repo_path: Optional[str] = None) -> ValidationResult:
        """Валидация конфигурации"""
        pass
    
    @abstractmethod
    async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
        """Потоковая передача логов"""
        pass
    
    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Проверка доступности"""
        pass


class WrapperContainerManager(BaseContainerManager):
    """
    Менеджер контейнеров через HTTP API wrapper.
    
    Использует HTTP API внутри контейнера bandersnatch для управления.
    """
    
    def __init__(self):
        super().__init__()
        self._wrapper = None
        self._init()
    
    def _init(self) -> None:
        """Инициализация wrapper"""
        logger.debug("WrapperContainerManager initialization started",
                     wrapper_host=settings.BANDERSNATCH_WRAPPER_HOST,
                     wrapper_port=settings.BANDERSNATCH_WRAPPER_PORT)
        try:
            from app.services.bandersnatch_wrapper import BandersnatchWrapperService
            self._wrapper = BandersnatchWrapperService()
            self._initialized = True
            wrapper_available = self._wrapper.is_available
            logger.info("WrapperContainerManager initialized",
                       initialized=self._initialized,
                       wrapper_available=wrapper_available,
                       wrapper_url=f"http://{settings.BANDERSNATCH_WRAPPER_HOST}:{settings.BANDERSNATCH_WRAPPER_PORT}")
        except Exception as e:
            logger.error("Failed to initialize WrapperContainerManager", error=str(e), exc_info=True)
            self._initialized = False
    
    @property
    def is_available(self) -> bool:
        """Проверка доступности wrapper"""
        if not self._initialized or not self._wrapper:
            return False
        return self._wrapper.is_available
    
    def validate_config(self, repo_path: Optional[str] = None) -> ValidationResult:
        """Валидация конфигурации"""
        logger.debug("WrapperContainerManager validating config", repo_path=repo_path)
        result = ValidationResult(is_valid=True)
        
        if not self.is_available:
            result.is_valid = False
            result.errors.append("Bandersnatch wrapper недоступен. Убедитесь, что контейнер запущен.")
            logger.warning("Wrapper validation failed: wrapper not available")
            return result
        
        if self._wrapper and self._initialized:
            try:
                # Проверяем, есть ли уже запущенный event loop
                try:
                    loop = asyncio.get_running_loop()
                    # Loop запущен - используем sync проверку через socket
                    logger.debug("Running loop detected, using sync validation")
                    result.config_path = "N/A (async context)"
                    result.mirror_path = "N/A (async context)"
                except RuntimeError:
                    # Loop не запущен - можно использовать run_until_complete
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        info = loop.run_until_complete(self._wrapper.get_info())
                        logger.debug("Wrapper info received", info_keys=list(info.keys()) if isinstance(info, dict) else None)
                        if "error" not in info:
                            result.config_path = info.get("config", {}).get("bandersnatch_config")
                            result.mirror_path = info.get("config", {}).get("mirror_path")
                            logger.debug("Config paths extracted",
                                        config_path=result.config_path,
                                        mirror_path=result.mirror_path)
                    finally:
                        loop.close()
            except Exception as e:
                logger.warning("Failed to get wrapper info for validation", error=str(e))
                result.warnings.append(f"Не удалось получить информацию о конфигурации: {e}")
        
        return result
    
    async def get_status_async(self) -> Optional[ContainerStatus]:
        """
        Асинхронное получение статуса контейнера через wrapper.
        
        Этот метод должен вызываться из async контекста.
        """
        logger.debug("WrapperContainerManager getting status (async)")
        if not self._wrapper:
            logger.warning("Wrapper not initialized, returning None status")
            return None
        
        try:
            logger.debug("Calling wrapper.get_status() asynchronously")
            wrapper_status = await self._wrapper.get_status()
            logger.debug("Wrapper status received",
                        wrapper_available=wrapper_status.wrapper_available if wrapper_status else None,
                        sync_stage=wrapper_status.sync_status.stage if wrapper_status else None,
                        container_id=wrapper_status.container.container_id if wrapper_status and wrapper_status.container else None)
            
            if not wrapper_status or not wrapper_status.wrapper_available:
                logger.info("Wrapper not available or not running")
                return None

            sync = wrapper_status.sync_status
            
            # Маппинг статуса
            if sync.running:
                status = "running"
            elif sync.stage == "error":
                status = "error"
            else:
                status = "exited"
            
            logger.debug("Status mapped", mapped_status=status, stage=sync.stage, running=sync.running)

            # Получение логов
            logs = ""
            try:
                logs_list = await self._wrapper.get_logs(tail=100)
                logs = "\n".join(logs_list) if logs_list else ""
                logger.debug("Logs fetched", log_lines=len(logs_list) if logs_list else 0)
            except Exception as e:
                logger.warning("Failed to fetch logs", error=str(e))

            result = ContainerStatus(
                container_id=wrapper_status.container.container_id if wrapper_status.container else "",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status=status,
                image="pypa/bandersnatch:latest (with wrapper)",
                created_at=wrapper_status.container.started_at if wrapper_status.container else "",
                started_at=sync.started_at,
                health="healthy" if not sync.error else "unhealthy",
                ports={"8080/tcp": [{"HostPort": "8080"}]} if wrapper_status.wrapper_available else {},
                environment={
                    "WRAPPER_HOST": os.environ.get("BANDERSNATCH_WRAPPER_HOST", "bandersnatch"),
                    "WRAPPER_PORT": os.environ.get("BANDERSNATCH_WRAPPER_PORT", "8080"),
                },
                logs=logs,
                error=sync.error,
            )
            logger.info("ContainerStatus created", status=result.status, health=result.health, error=result.error)
            return result

        except Exception as e:
            logger.error("Failed to get status via wrapper", error=str(e), exc_info=True)
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error=str(e),
            )
    
    def get_status(self) -> Optional[ContainerStatus]:
        """
        Синхронное получение статуса контейнера чере�� wrapper.
        
        Этот метод может вызываться как из sync, так и из async контекста.
        В async контексте используется новый async метод.
        """
        logger.debug("WrapperContainerManager getting status (sync method)")
        if not self._wrapper:
            logger.warning("Wrapper not initialized, returning None status")
            return None
        
        # Проверяем, есть ли уже запущенный event loop
        loop_running = False
        try:
            asyncio.get_running_loop()
            loop_running = True
            logger.warning("RUNNING LOOP DETECTED in get_status() - using sync fallback",
                          call_stack=traceback.format_stack()[:5])
        except RuntimeError:
            logger.debug("No running loop detected - will use run_until_complete")
        
        if loop_running:
            # Event loop уже запущен - используем sync проверку через socket
            logger.debug("Using sync availability check in async context")
            wrapper_available = self._wrapper.is_available
            logger.debug("Wrapper socket check result", available=wrapper_available)
            if wrapper_available:
                return ContainerStatus(
                    container_id="wrapper-mode",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="running",
                    image="pypa/bandersnatch:latest (with wrapper)",
                    created_at="",
                    started_at="",
                    health="healthy",
                    ports={"8080/tcp": [{"HostPort": "8080"}]},
                    environment={
                        "WRAPPER_HOST": os.environ.get("BANDERSNATCH_WRAPPER_HOST", "bandersnatch"),
                        "WRAPPER_PORT": os.environ.get("BANDERSNATCH_WRAPPER_PORT", "8080"),
                    },
                    logs="",
                    error=None,
                )
            else:
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="error",
                    image="",
                    created_at="",
                    error="Wrapper not available",
                )
        
        # Loop не запущен - используем полноценную проверку
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                logger.debug("Calling wrapper.get_status() via run_until_complete")
                wrapper_status = loop.run_until_complete(self._wrapper.get_status())
                logger.debug("Wrapper status received",
                            wrapper_available=wrapper_status.wrapper_available if wrapper_status else None,
                            sync_stage=wrapper_status.sync_status.stage if wrapper_status else None)
                
                if not wrapper_status or not wrapper_status.wrapper_available:
                    logger.info("Wrapper not available or not running")
                    return None

                sync = wrapper_status.sync_status
                
                # Маппинг статуса
                if sync.running:
                    status = "running"
                elif sync.stage == "error":
                    status = "error"
                else:
                    status = "exited"
                
                logger.debug("Status mapped", mapped_status=status)

                # Получение логов
                logs = ""
                try:
                    logs_list = loop.run_until_complete(self._wrapper.get_logs(tail=100))
                    logs = "\n".join(logs_list)
                    logger.debug("Logs fetched", log_lines=len(logs_list))
                except Exception as e:
                    logger.warning("Failed to fetch logs", error=str(e))

                return ContainerStatus(
                    container_id=wrapper_status.container.container_id if wrapper_status.container else "",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status=status,
                    image="pypa/bandersnatch:latest (with wrapper)",
                    created_at=wrapper_status.container.started_at if wrapper_status.container else "",
                    started_at=sync.started_at,
                    health="healthy" if not sync.error else "unhealthy",
                    ports={"8080/tcp": [{"HostPort": "8080"}]} if wrapper_status.wrapper_available else {},
                    environment={
                        "WRAPPER_HOST": os.environ.get("BANDERSNATCH_WRAPPER_HOST", "bandersnatch"),
                        "WRAPPER_PORT": os.environ.get("BANDERSNATCH_WRAPPER_PORT", "8080"),
                    },
                    logs=logs,
                    error=sync.error,
                )

            finally:
                logger.debug("Closing event loop")
                loop.close()

        except Exception as e:
            logger.error("Failed to get status via wrapper", error=str(e), exc_info=True,
                        call_stack=traceback.format_stack()[:5])
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error=str(e),
            )
    
    async def start(self, repo_path: Optional[str] = None) -> ContainerStatus:
        """Запуск синхронизации через wrapper"""
        logger.info("WrapperContainerManager starting", repo_path=repo_path)
        if not self._wrapper:
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error="Wrapper не инициализирован",
            )
        
        result = await self._wrapper.start_sync()
        logger.info("Wrapper start result", success=result.get("success"), error=result.get("error"))
        
        if result.get("success"):
            status = await self.get_status_async()
            logger.debug("Start: status received", status=status.status if status else None)
            return status or ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="running",
                image="",
                created_at="",
            )
        else:
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error=result.get("error", "Unknown error"),
            )
    
    async def stop(self, timeout: int = 10) -> ContainerStatus:
        """Остановка синхронизации через wrapper"""
        logger.info("WrapperContainerManager stopping", timeout=timeout)
        if not self._wrapper:
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error="Wrapper не инициализирован",
            )
        
        result = await self._wrapper.stop_sync(timeout=timeout)
        logger.info("Wrapper stop result", success=result.get("success"), error=result.get("error"))
        
        if result.get("success"):
            status = await self.get_status_async()
            logger.debug("Stop: status received", status=status.status if status else None)
            return status or ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="stopped",
                image="",
                created_at="",
            )
        else:
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error=result.get("error", "Failed to stop"),
            )
    
    async def restart(self, timeout: int = 10) -> ContainerStatus:
        """Перезапуск синхронизации через wrapper"""
        logger.info("WrapperContainerManager restarting", timeout=timeout)
        if not self._wrapper:
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error="Wrapper не инициализирован",
            )
        
        result = await self._wrapper.restart_sync(timeout=timeout)
        logger.info("Wrapper restart result", success=result.get("success"), error=result.get("error"))
        
        if result.get("success"):
            status = await self.get_status_async()
            logger.debug("Restart: status received", status=status.status if status else None)
            return status or ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="running",
                image="",
                created_at="",
            )
        else:
            return ContainerStatus(
                container_id="",
                name=self.BANDERSNATCH_CONTAINER_NAME,
                status="error",
                image="",
                created_at="",
                error=result.get("error", "Failed to restart"),
            )
    
    async def remove(self) -> bool:
        """Удаление не поддерживается через wrapper"""
        logger.warning("WrapperContainerManager remove not supported")
        return False
    
    async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
        """Потоковая передача логов через wrapper SSE"""
        logger.info("WrapperContainerManager streaming logs", follow=follow, tail=tail)
        if not self._wrapper:
            yield "Wrapper не инициализирован"
            return
        
        async for line in self._wrapper.stream_logs(follow=follow, tail=tail):
            yield line
    
    async def auto_start(self) -> Optional[ContainerStatus]:
        """
        Автоматический запуск при инициализации.
        
        При использовании wrapper, контейнер уже должен быть запущен
        через docker compose. Этот метод просто проверяет доступность.
        """
        logger.info("=== WrapperContainerManager auto-start check ===")
        
        if not self.is_available:
            logger.warning("Bandersnatch wrapper not available")
            return None
        
        if self._wrapper and self._initialized:
            try:
                logger.info("Getting status via async method")
                result = await self.get_status_async()
                logger.info("Bandersnatch wrapper auto-start complete",
                           status=result.status if result else None,
                           health=result.health if result else None)
                return result
            except Exception as e:
                logger.error("Failed to get status via wrapper", error=str(e), exc_info=True)
                return None
        
        return None


class DockerContainerManager(BaseContainerManager):
        """
        Менеджер контейнеров через Docker SDK (legacy режим).
        
        Использует прямое Docker API для управления контейнерами.
        Этот режим считается legacy и рекомендуется использовать wrapper режим.
        """
        
        def __init__(self):
            super().__init__()
            self._docker_client = None
            self._init()
        
        def _init(self) -> None:
            """Инициализация Docker клиента"""
            docker_host = os.environ.get("DOCKER_HOST", "")
            tls_verify = os.environ.get("DOCKER_TLS_VERIFY", "0") == "1"
            tls_ca_cert = os.environ.get("DOCKER_TLS_CA_CERT", "")
            tls_client_cert = os.environ.get("DOCKER_TLS_CLIENT_CERT", "")
            tls_client_key = os.environ.get("DOCKER_TLS_CLIENT_KEY", "")
            tls_hostname = os.environ.get("DOCKER_TLS_HOSTNAME", "localhost")
            
            logger.info("DockerContainerManager initializing",
                        host=docker_host,
                        tls_verify=tls_verify)
            
            try:
                import docker
                from docker.errors import DockerException, NotFound, APIError
                from docker.models.containers import Container
                
                self._docker = docker
                self._DockerException = DockerException
                self._NotFound = NotFound
                self._APIError = APIError
                self._Container = Container
                
                if docker_host:
                    if tls_verify and tls_ca_cert:
                        logger.debug("Creating TLS config for Docker connection")
                        tls_config = docker.tls.TLSConfig(
                            client_cert=(tls_client_cert, tls_client_key),
                            ca_cert=tls_ca_cert,
                            verify=tls_verify,
                            assert_hostname=tls_hostname,
                        )
                        self._docker_client = docker.DockerClient(
                            base_url=docker_host,
                            tls=tls_config,
                            version='auto'
                        )
                    else:
                        logger.debug("Creating non-TLS Docker connection")
                        self._docker_client = docker.DockerClient(
                            base_url=docker_host,
                            version='auto'
                        )
                    
                    logger.debug("Pinging Docker daemon")
                    ping_result = self._docker_client.ping()
                    logger.info("Docker daemon ping result", ping_result=ping_result)
                    self._initialized = True
                    logger.info("DockerContainerManager initialized",
                               initialized=self._initialized,
                               docker_host=docker_host)
                else:
                    logger.warning("DOCKER_HOST not set, DockerContainerManager unavailable")
                    self._initialized = False
                    
            except ImportError:
                logger.error("Docker SDK not installed, DockerContainerManager unavailable")
                self._initialized = False
            except Exception as e:
                logger.error("Failed to initialize DockerContainerManager", error=str(e), exc_info=True)
                self._initialized = False
        
        @property
        def is_available(self) -> bool:
            """Проверка доступности Docker"""
            if not self._initialized or not self._docker_client:
                return False
            try:
                self._docker_client.ping()
                return True
            except Exception:
                return False
        
        def _get_container(self):
            """Получение контейнера через Docker SDK"""
            if not self._docker_client:
                return None
            
            try:
                containers = self._docker_client.containers.list(
                    all=True,
                    filters={"name": self.BANDERSNATCH_CONTAINER_NAME}
                )
                return containers[0] if containers else None
            except Exception as e:
                logger.error("Failed to get container", error=str(e))
                return None
        
        def validate_config(self, repo_path: Optional[str] = None) -> ValidationResult:
            """Валидация конфигурации для Docker режима"""
            logger.debug("DockerContainerManager validating config", repo_path=repo_path)
            result = ValidationResult(is_valid=True)
            
            if not self.is_available:
                result.is_valid = False
                result.errors.append("Docker daemon недоступен.")
                logger.warning("Docker validation failed: daemon not available")
                return result
            
            mirror_path = repo_path or os.environ.get("REPO_PATH") or settings.PYPI_MIRROR_PATH
            mirror_path_obj = Path(mirror_path)
            
            if not mirror_path_obj.exists():
                result.warnings.append(f"Директория репозитория не существует: {mirror_path}")
            elif not mirror_path_obj.is_dir():
                result.is_valid = False
                result.errors.append(f"Путь к репозиторию не является директорией: {mirror_path}")
            
            config_path = Path(settings.BANDERSNATCH_CONFIG_PATH)
            if config_path.exists():
                result.config_path = str(config_path)
            else:
                result.is_valid = False
                result.errors.append(f"Конфигурация bandersnatch не найдена: {config_path}")
            
            result.mirror_path = str(mirror_path_obj.absolute())
            logger.debug("Docker validation complete", is_valid=result.is_valid)
            
            return result
        
        def get_status(self) -> Optional[ContainerStatus]:
            """Получение статуса контейнера через Docker SDK"""
            logger.debug("DockerContainerManager getting status")
            container = self._get_container()
            
            if not container:
                logger.debug("Container not found")
                return None
            
            try:
                container.reload()
                
                logs = ""
                try:
                    logs = container.logs(tail=100).decode('utf-8', errors='replace')
                except Exception:
                    pass
                
                health = None
                if container.attrs.get("State", {}).get("Health"):
                    health = container.attrs["State"]["Health"].get("Status")
                
                ports = {}
                if container.attrs.get("NetworkSettings", {}).get("Ports"):
                    ports = container.attrs["NetworkSettings"]["Ports"]
                
                volumes = {}
                if container.attrs.get("Mounts"):
                    for mount in container.attrs["Mounts"]:
                        volumes[mount.get("Destination", "")] = mount.get("Source", "")
                
                environment = {}
                if container.attrs.get("Config", {}).get("Env"):
                    for env in container.attrs["Config"]["Env"]:
                        if "=" in env:
                            key, value = env.split("=", 1)
                            environment[key] = value
                
                logger.debug("Container status retrieved", status=container.status)
                
                return ContainerStatus(
                    container_id=container.short_id,
                    name=container.name,
                    status=container.status,
                    image=container.image.tags[0] if container.image.tags else str(container.image.id),
                    created_at=container.attrs["Created"],
                    started_at=container.attrs["State"].get("StartedAt"),
                    health=health,
                    ports=ports,
                    volumes=volumes,
                    environment=environment,
                    logs=logs,
                )
            except Exception as e:
                logger.error("Failed to get container status", error=str(e), exc_info=True)
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="error",
                    image="",
                    created_at="",
                    error=str(e),
                )
        
        async def start(self, repo_path: Optional[str] = None) -> ContainerStatus:
            """Запуск контейнера через Docker SDK"""
            logger.info("DockerContainerManager starting", repo_path=repo_path)
            validation = self.validate_config(repo_path)
            
            if not validation.is_valid:
                logger.warning("Docker start failed: validation failed", errors=validation.errors)
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="error",
                    image="",
                    created_at="",
                    error="; ".join(validation.errors),
                )
            
            if not self.is_available:
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="error",
                    image="",
                    created_at="",
                    error="Docker daemon недоступен",
                )
            
            try:
                existing = self._get_container()
                
                if existing:
                    if existing.status == "running":
                        logger.info("Container already running")
                        return ContainerStatus(
                            container_id=existing.short_id,
                            name=existing.name,
                            status="running",
                            image=existing.image.tags[0] if existing.image.tags else "",
                            created_at=existing.attrs["Created"],
                        )
                    
                    logger.info("Starting existing container")
                    existing.start()
                    return self.get_status() or ContainerStatus(
                        container_id=existing.short_id,
                        name=existing.name,
                        status="running",
                        image="",
                        created_at="",
                    )
                
                logger.info("Creating new container")
                
                mirror_path = Path(repo_path or os.environ.get("REPO_PATH") or settings.PYPI_MIRROR_PATH)
                mirror_path.mkdir(parents=True, exist_ok=True)
                
                config_path = Path(validation.config_path or settings.BANDERSNATCH_CONFIG_PATH)
                logs_path = Path("./logs")
                logs_path.mkdir(parents=True, exist_ok=True)
                
                container = self._docker_client.containers.run(
                    "pypa/bandersnatch:latest",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    volumes={
                        str(config_path.parent): {"bind": "/conf", "mode": "ro"},
                        str(mirror_path): {"bind": "/srv/pypi/packages", "mode": "rw"},
                        str(logs_path): {"bind": "/repo/bandersnatch", "mode": "rw"},
                    },
                    command="bandersnatch -c /conf/bandersnatch.conf mirror",
                    detach=True,
                    remove=False,
                    network_mode="pypi-mirror-manager_backend_net",
                )
                
                logger.info("Container created", container_id=container.short_id)
                
                return self.get_status() or ContainerStatus(
                    container_id=container.short_id,
                    name=container.name,
                    status="running",
                    image="pypa/bandersnatch:latest",
                    created_at=container.attrs["Created"],
                )
                
            except self._APIError as e:  # type: ignore
                logger.error("Docker API error", error=str(e))
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="error",
                    image="",
                    created_at="",
                    error=f"Docker API error: {str(e)}",
                )
            except Exception as e:
                logger.error("Failed to start container", error=str(e), exc_info=True)
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="error",
                    image="",
                    created_at="",
                    error=str(e),
                )
        
        async def stop(self, timeout: int = 10) -> ContainerStatus:
            """Остановка контейнера через Docker SDK"""
            logger.info("DockerContainerManager stopping", timeout=timeout)
            container = self._get_container()
            
            if not container:
                return ContainerStatus(
                    container_id="",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status="not_found",
                    image="",
                    created_at="",
                    error="Контейнер не найден",
                )
            
            try:
                logger.info("Stopping container", container_id=container.short_id)
                container.stop(timeout=timeout)
                return self.get_status() or ContainerStatus(
                    container_id=container.short_id,
                    name=container.name,
                    status="stopped",
                    image="",
                    created_at="",
                )
            except Exception as e:
                logger.error("Failed to stop container", error=str(e), exc_info=True)
                return ContainerStatus(
                    container_id=container.short_id,
                    name=container.name,
                    status="error",
                    image="",
                    created_at="",
                    error=str(e),
                )
        
        async def restart(self, timeout: int = 10) -> ContainerStatus:
            """Перезапуск контейнера через Docker SDK"""
            logger.info("DockerContainerManager restarting", timeout=timeout)
            container = self._get_container()
            
            if not container:
                logger.info("Container not found, attempting start")
                return await self.start()
            
            try:
                logger.info("Restarting container", container_id=container.short_id)
                container.restart(timeout=timeout)
                return self.get_status() or ContainerStatus(
                    container_id=container.short_id,
                    name=container.name,
                    status="running",
                    image="",
                    created_at="",
                )
            except Exception as e:
                logger.error("Failed to restart container", error=str(e), exc_info=True)
                return ContainerStatus(
                    container_id=container.short_id,
                    name=container.name,
                    status="error",
                    image="",
                    created_at="",
                    error=str(e),
                )
        
        async def remove(self) -> bool:
            """Удаление контейнера через Docker SDK"""
            logger.info("DockerContainerManager removing container")
            container = self._get_container()
            
            if not container:
                logger.warning("Container not found for removal")
                return False
            
            try:
                logger.info("Removing container", container_id=container.short_id)
                container.stop(timeout=5)
                container.remove()
                logger.info("Container removed successfully")
                return True
            except Exception as e:
                logger.error("Failed to remove container", error=str(e), exc_info=True)
                return False
        
        async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
            """Потоковая передача логов через Docker SDK"""
            logger.info("DockerContainerManager streaming logs", follow=follow, tail=tail)
            container = self._get_container()
            
            if not container:
                yield "Контейнер не найден"
                return
            
            try:
                logs = container.logs(stream=True, follow=follow, tail=tail)
                
                for line in logs:
                    try:
                        yield line.decode('utf-8', errors='replace')
                    except Exception as e:
                        logger.warning("Failed to decode log line", error=str(e))
                        yield str(e)
                        
            except Exception as e:
                logger.error("Failed to stream logs", error=str(e), exc_info=True)
                yield f"Ошибка потоковой передачи логов: {str(e)}"
        
        async def auto_start(self) -> Optional[ContainerStatus]:
            """
            Автоматический запуск контейнера при инициализации.
            """
            logger.info("=== DockerContainerManager auto-start check ===")
            
            if not self.is_available:
                logger.warning("Docker unavailable, skipping auto-start")
                return None
            
            validation = self.validate_config()
            
            if not validation.is_valid:
                logger.error("Config validation failed", errors=validation.errors)
                return None
            
            existing_status = self.get_status()
            if existing_status and existing_status.status == "running":
                logger.info("Container already running")
                return existing_status
            
            logger.info("Starting bandersnatch container")
            result = await self.start()
            return result


def create_container_manager(mode: Optional[str] = None) -> BaseContainerManager:
    """
    Фабричная функция для создания менеджера контейнеров.
    
    Args:
        mode: Режим работы ('wrapper' или 'docker').
              Если None, используется переменная окружения BANDERSNATCH_MODE.
    
    Returns:
        Экземпляр соответствующего менеджера контейнеров.
    
    Example:
        manager = create_container_manager('wrapper')
        status = manager.get_status()
    """
    manager_mode = mode or os.environ.get("BANDERSNATCH_MODE", "wrapper")
    
    logger.info("Creating container manager", mode=manager_mode)
    
    if manager_mode == "wrapper":
        return WrapperContainerManager()
    elif manager_mode == "docker":
        return DockerContainerManager()
    else:
        logger.warning(f"Unknown mode '{manager_mode}', defaulting to wrapper")
        return WrapperContainerManager()


# Глобальный экземпляр по умолчанию
container_manager = create_container_manager()
