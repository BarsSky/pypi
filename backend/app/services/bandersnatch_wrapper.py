"""
Сервис для общения с bandersnatch wrapper через HTTP API.

Этот сервис предоставляет опосредованное управление bandersnatch контейнером
через HTTP API wrapper, вместо прямого взаимодействия с Docker API.
"""

import asyncio
import json
import os
from typing import Optional, Dict, Any, List, AsyncGenerator
from dataclasses import dataclass, field, asdict
from datetime import datetime
import structlog
import httpx
from httpx_sse import aconnect_sse

from app.config import settings

logger = structlog.get_logger(__name__)


# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class SyncStatus:
    """Статус синхронизации bandersnatch"""
    running: bool = False
    pid: Optional[int] = None
    started_at: Optional[str] = None
    last_sync: Optional[str] = None
    packages_synced: int = 0
    current_package: str = ""
    error: Optional[str] = None
    exit_code: Optional[int] = None
    stage: str = "idle"  # idle, initializing, downloading, indexing, complete, error


@dataclass
class ContainerInfo:
    """Информация о контейнере"""
    container_id: str = ""
    hostname: str = ""
    started_at: str = ""
    config_path: str = ""
    mirror_path: str = ""


@dataclass
class WrapperStatus:
    """Полный статус wrapper"""
    sync_status: SyncStatus = field(default_factory=SyncStatus)
    container: Optional[ContainerInfo] = None
    wrapper_available: bool = False
    last_check: Optional[str] = None


# =============================================================================
# Bandersnatch Wrapper Service
# =============================================================================


class BandersnatchWrapperService:
    """
    Сервис для общения с bandersnatch wrapper через HTTP API.
    
    Вместо прямого управления Docker контейнером, этот сервис общается
    с HTTP API, которое запущено внутри контейнера bandersnatch.
    """

    def __init__(self):
        # URL wrapper API - определяется через переменные окружения
        self.wrapper_host = os.environ.get("BANDERSNATCH_WRAPPER_HOST", "bandersnatch")
        self.wrapper_port = int(os.environ.get("BANDERSNATCH_WRAPPER_PORT", "8080"))
        self.base_url = f"http://{self.wrapper_host}:{self.wrapper_port}"
        
        logger.info("BandersnatchWrapperService initializing",
                    base_url=self.base_url,
                    timeout=self._client_timeout if hasattr(self, '_client_timeout') else 30)
        
        # HTTP клиент для подключения к wrapper
        self._client: Optional[httpx.AsyncClient] = None
        self._client_timeout = float(os.environ.get("BANDERSNATCH_WRAPPER_TIMEOUT", "30"))
        
        # Кэш статуса
        self._status_cache: Optional[WrapperStatus] = None
        self._status_cache_time: Optional[datetime] = None
        self._cache_ttl = 5  # секунд
        
        logger.debug("Wrapper service initialized",
                    host=self.wrapper_host,
                    port=self.wrapper_port,
                    cache_ttl=self._cache_ttl)

    async def _get_client(self) -> httpx.AsyncClient:
        """Получение HTTP клиента"""
        if self._client is None or self._client.is_closed:
            logger.debug("Creating new HTTP client", timeout=self._client_timeout, base_url=self.base_url)
            self._client = httpx.AsyncClient(
                timeout=self._client_timeout,
                headers={"Accept": "application/json"},
            )
        else:
            logger.debug("Reusing existing HTTP client", client_closed=self._client.is_closed)
        return self._client

    async def close(self):
        """Закрытие HTTP клиента"""
        if self._client and not self._client.is_closed:
            logger.debug("Closing HTTP client")
            await self._client.aclose()
            logger.info("HTTP client closed")
        else:
            logger.debug("HTTP client already closed or None")

    @property
    def is_available(self) -> bool:
        """Проверка доступности wrapper (синхронная)"""
        # Быстрая проверка без async
        try:
            import socket
            logger.debug("Checking wrapper availability via socket", host=self.wrapper_host, port=self.wrapper_port)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((self.wrapper_host, self.wrapper_port))
            sock.close()
            logger.debug("Wrapper socket check result", available=result == 0)
            return result == 0
        except Exception as e:
            logger.warning("Wrapper socket check failed", error=str(e))
            return False

    async def check_health(self) -> bool:
        """Проверка health endpoint wrapper"""
        try:
            logger.debug("Checking wrapper health", url=f"{self.base_url}/health")
            client = await self._get_client()
            response = await client.get(f"{self.base_url}/health")
            logger.debug("Wrapper health check result", status_code=response.status_code)
            return response.status_code == 200
        except Exception as e:
            logger.warning("Wrapper health check failed", error=str(e))
            return False

    async def get_status(self) -> Optional[WrapperStatus]:
        """
        Получение статуса wrapper.
        
        Returns:
            WrapperStatus или None если wrapper недоступен
        """
        # Проверка кэша
        now = datetime.utcnow()
        if (self._status_cache and self._status_cache_time and
                (now - self._status_cache_time).total_seconds() < self._cache_ttl):
            cache_age = (now - self._status_cache_time).total_seconds()
            logger.debug("Returning cached wrapper status", age_seconds=cache_age, stage=self._status_cache.sync_status.stage)
            return self._status_cache

        logger.debug("Fetching fresh wrapper status", url=f"{self.base_url}/status")
        try:
            client = await self._get_client()
            response = await client.get(f"{self.base_url}/status")
            logger.debug("Wrapper status response", status_code=response.status_code)
            
            if response.status_code != 200:
                logger.warning("Wrapper status endpoint returned non-200", status_code=response.status_code)
                return None

            data = response.json()
            logger.debug("Wrapper status data parsed", keys=list(data.keys()))
            
            # Парсинг данных
            sync_data = data.get("sync_status", {})
            container_data = data.get("container", {})
            
            sync_status = SyncStatus(
                running=sync_data.get("running", False),
                pid=sync_data.get("pid"),
                started_at=sync_data.get("started_at"),
                last_sync=sync_data.get("last_sync"),
                packages_synced=sync_data.get("packages_synced", 0),
                current_package=sync_data.get("current_package", ""),
                error=sync_data.get("error"),
                exit_code=sync_data.get("exit_code"),
                stage=sync_data.get("stage", "idle"),
            )
            
            container = None
            if container_data:
                container = ContainerInfo(
                    container_id=container_data.get("container_id", ""),
                    hostname=container_data.get("hostname", ""),
                    started_at=container_data.get("started_at", ""),
                    config_path=container_data.get("config_path", ""),
                    mirror_path=container_data.get("mirror_path", ""),
                )
            
            status = WrapperStatus(
                sync_status=sync_status,
                container=container,
                wrapper_available=True,
                last_check=now.isoformat() + "Z",
            )
            
            # Кэширование
            self._status_cache = status
            self._status_cache_time = now
            logger.info("Wrapper status fetched and cached",
                       stage=sync_status.stage,
                       running=sync_status.running,
                       error=sync_status.error)
            
            return status

        except httpx.ConnectError as e:
            logger.warning("Wrapper connection error", error=str(e))
            return None
        except Exception as e:
            logger.error("Failed to get wrapper status", error=str(e), exc_info=True)
            return None

    async def get_logs(self, tail: int = 100) -> List[str]:
        """
        Получение логов от wrapper.
        
        Args:
            tail: Количество последних строк для получения
        
        Returns:
            Список строк логов
        """
        logger.debug("Fetching wrapper logs", tail=tail, url=f"{self.base_url}/logs")
        try:
            client = await self._get_client()
            response = await client.get(f"{self.base_url}/logs", params={"tail": tail})
            logger.debug("Wrapper logs response", status_code=response.status_code)
            
            if response.status_code != 200:
                logger.warning("Wrapper logs endpoint returned non-200", status_code=response.status_code)
                return []

            data = response.json()
            logs = data.get("logs", [])
            logger.debug("Wrapper logs fetched", log_count=len(logs))
            return logs

        except Exception as e:
            logger.error("Failed to get logs from wrapper", error=str(e), exc_info=True)
            return [f"Error getting logs: {e}"]

    async def start_sync(self) -> Dict[str, Any]:
        """
        Запуск синхронизации через wrapper.
        
        Returns:
            Dict с результатом операции
        """
        logger.info("Starting sync via wrapper", url=f"{self.base_url}/start")
        try:
            client = await self._get_client()
            logger.debug("Sending POST request to start endpoint")
            response = await client.post(f"{self.base_url}/start")
            logger.debug("Start response received", status_code=response.status_code)
            
            if response.status_code != 200:
                logger.warning("Start endpoint returned non-200", status_code=response.status_code)
                return {"success": False, "error": f"HTTP {response.status_code}"}

            result = response.json()
            logger.info("Sync start result", success=result.get("success"), error=result.get("error"))
            return result

        except Exception as e:
            logger.error("Failed to start sync via wrapper", error=str(e), exc_info=True)
            return {"success": False, "error": str(e)}

    async def stop_sync(self, timeout: int = 30) -> Dict[str, Any]:
        """
        Остановка синхронизации через wrapper.
        
        Args:
            timeout: Таймаут остановки (не используется wrapper, но оставлен для совместимости)
        
        Returns:
            Dict с результатом операции
        """
        logger.info("Stopping sync via wrapper", timeout=timeout, url=f"{self.base_url}/stop")
        try:
            client = await self._get_client()
            logger.debug("Sending POST request to stop endpoint")
            response = await client.post(f"{self.base_url}/stop")
            logger.debug("Stop response received", status_code=response.status_code)
            
            if response.status_code != 200:
                logger.warning("Stop endpoint returned non-200", status_code=response.status_code)
                return {"success": False, "error": f"HTTP {response.status_code}"}

            result = response.json()
            logger.info("Sync stop result", success=result.get("success"), error=result.get("error"))
            return result

        except Exception as e:
            logger.error("Failed to stop sync via wrapper", error=str(e), exc_info=True)
            return {"success": False, "error": str(e)}

    async def restart_sync(self, timeout: int = 30) -> Dict[str, Any]:
        """
        Перезапуск синхронизации через wrapper.
        
        Returns:
            Dict с результатом операции
        """
        logger.info("Restarting sync via wrapper", timeout=timeout, url=f"{self.base_url}/restart")
        try:
            client = await self._get_client()
            logger.debug("Sending POST request to restart endpoint")
            response = await client.post(f"{self.base_url}/restart")
            logger.debug("Restart response received", status_code=response.status_code)
            
            if response.status_code != 200:
                logger.warning("Restart endpoint returned non-200", status_code=response.status_code)
                return {"success": False, "error": f"HTTP {response.status_code}"}

            result = response.json()
            logger.info("Sync restart result", success=result.get("success"), error=result.get("error"))
            return result

        except Exception as e:
            logger.error("Failed to restart sync via wrapper", error=str(e), exc_info=True)
            return {"success": False, "error": str(e)}

    async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
        """
        Пот��ковая передача логов через SSE.
        
        Args:
            follow: Следовать за новыми записями
            tail: Количество строк для начальной загрузки
        
        Yields:
            Строки логов
        """
        try:
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "GET",
                    f"{self.base_url}/sse/logs",
                    params={"tail": tail} if not follow else {},
                ) as response:
                    if response.status_code != 200:
                        yield f"Error: HTTP {response.status_code}"
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                data = json.loads(line[6:])
                                if data.get("type") == "log":
                                    yield data.get("data", "")
                            except json.JSONDecodeError:
                                yield line[6:]

        except Exception as e:
            logger.error("SSE logs stream error", error=str(e))
            yield f"Error streaming logs: {e}"

    async def stream_status(self, interval: int = 5) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Потоковая передача статуса через SSE.
        
        Args:
            interval: Интервал обновления в секундах
        
        Yields:
            Dict со статусом
        """
        try:
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "GET",
                    f"{self.base_url}/sse/status",
                    params={"interval": interval},
                ) as response:
                    if response.status_code != 200:
                        yield {"error": f"HTTP {response.status_code}"}
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                data = json.loads(line[6:])
                                yield data
                            except json.JSONDecodeError:
                                pass

        except Exception as e:
            logger.error("SSE status stream error", error=str(e))
            yield {"error": str(e)}

    async def get_info(self) -> Dict[str, Any]:
        """
        Получение информации о wrapper и контейнере.
        
        Returns:
            Dict с информацией
        """
        logger.debug("Fetching wrapper info", url=f"{self.base_url}/info")
        try:
            client = await self._get_client()
            response = await client.get(f"{self.base_url}/info")
            logger.debug("Wrapper info response", status_code=response.status_code)
            
            if response.status_code != 200:
                logger.warning("Wrapper info endpoint returned non-200", status_code=response.status_code)
                return {"error": f"HTTP {response.status_code}"}

            result = response.json()
            logger.debug("Wrapper info fetched", keys=list(result.keys()) if isinstance(result, dict) else None)
            return result

        except Exception as e:
            logger.error("Failed to get wrapper info", error=str(e), exc_info=True)
            return {"error": str(e)}


# =============================================================================
# Compatibility Layer для DockerService
# =============================================================================


class DockerServiceWrapper:
    """
    Совместимый интерфейс для DockerService, использующий HTTP wrapper.
    
    Этот класс предоставляет тот же интерфейс, что и оригинальный DockerService,
    но использует HTTP API wrapper вместо прямого Docker API.
    """

    BANDERSNATCH_CONTAINER_NAME = "bandersnatch-mirror"

    def __init__(self):
        self.wrapper = BandersnatchWrapperService()
        self._initialized = False

    async def initialize(self):
        """Инициализация сервиса"""
        # Проверка доступности wrapper
        if await self.wrapper.check_health():
            self._initialized = True
            logger.info("Bandersnatch wrapper service initialized")
        else:
            logger.warning("Bandersnatch wrapper not available")

    @property
    def is_available(self) -> bool:
        """Проверка доступности"""
        return self.wrapper.is_available

    def validate_config(self, repo_path: Optional[str] = None) -> "ValidationResult":
        """
        Валидация конфигурации.
        
        При использовании wrapper, валидация упрощена - проверяется
        только доступность wrapper.
        """
        from app.services.docker_service import ValidationResult
        
        result = ValidationResult(is_valid=True)
        
        if not self.is_available:
            result.is_valid = False
            result.errors.append("Bandersnatch wrapper недоступен. Убедитесь, что контейнер запущен.")
        
        # Проверка путей через wrapper
        if self._initialized:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                info = loop.run_until_complete(self.wrapper.get_info())
                if "error" not in info:
                    result.config_path = info.get("config", {}).get("bandersnatch_config")
                    result.mirror_path = info.get("config", {}).get("mirror_path")
            except Exception as e:
                result.warnings.append(f"Не удалось получить информацию о конфигурации: {e}")
        
        return result

    def get_status(self) -> Optional["ContainerStatus"]:
        """
        Получение статуса контейнера через wrapper.
        
        Возвращает ContainerStatus для совместимости с оригинальным API.
        Этот метод может вызываться как из sync, так и из async контекста.
        """
        import traceback
        logger.debug("DockerServiceWrapper.get_status() called",
                    call_stack=traceback.format_stack()[:5])
        from app.services.docker_service import ContainerStatus
        
        if not self._initialized:
            logger.debug("DockerServiceWrapper not initialized")
            return None

        import asyncio
        
        # Проверяем, есть ли уже запущенный event loop
        try:
            asyncio.get_running_loop()
            # Event loop уже запущен - используем socket проверку
            logger.debug("Running loop detected - using socket check")
            if self.wrapper.is_available:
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
        except RuntimeError:
            # Loop не запущен - используем полноценную проверку
            pass
        
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                wrapper_status = loop.run_until_complete(self.wrapper.get_status())
                
                if not wrapper_status or not wrapper_status.wrapper_available:
                    logger.info("Wrapper not available or not running")
                    return None

                sync = wrapper_status.sync_status
                
                # Маппинг статуса
                if sync.running:
                    status = "running"
                elif sync.stage == "error":
                    status = "error"
                elif sync.exit_code == 0:
                    status = "exited"
                else:
                    status = "exited"

                # Получение логов
                logs = ""
                try:
                    logs_list = loop.run_until_complete(self.wrapper.get_logs(tail=100))
                    logs = "\n".join(logs_list)
                except Exception as log_error:
                    logger.debug("Failed to fetch logs", error=str(log_error))

                return ContainerStatus(
                    container_id=wrapper_status.container.container_id if wrapper_status.container else "",
                    name=self.BANDERSNATCH_CONTAINER_NAME,
                    status=status,
                    image="pypa/bandersnatch:latest (with wrapper)",
                    created_at=wrapper_status.container.started_at if wrapper_status.container else "",
                    started_at=sync.started_at,
                    health="healthy" if not sync.error else "unhealthy",
                    ports={"8080/tcp": [{"HostPort": "8080"}]} if wrapper_status.wrapper_available else {},
                    volumes={
                        sync.stage: sync.stage,
                    },
                    environment={
                        "WRAPPER_HOST": os.environ.get("BANDERSNATCH_WRAPPER_HOST", "bandersnatch"),
                        "WRAPPER_PORT": os.environ.get("BANDERSNATCH_WRAPPER_PORT", "8080"),
                    },
                    logs=logs,
                    error=sync.error,
                )

            finally:
                loop.close()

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

    async def start_container(self, repo_path: Optional[str] = None) -> "ContainerStatus":
        """Запуск синхронизации через wrapper"""
        from app.services.docker_service import ContainerStatus
        
        result = await self.wrapper.start_sync()
        
        if result.get("success"):
            # Получение обновленного статуса
            status = self.get_status()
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

    async def stop_container(self, timeout: int = 10) -> "ContainerStatus":
        """Остановка синхронизации через wrapper"""
        from app.services.docker_service import ContainerStatus
        
        result = await self.wrapper.stop_sync(timeout=timeout)
        
        if result.get("success"):
            status = self.get_status()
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

    async def restart_container(self, timeout: int = 10) -> "ContainerStatus":
        """Перезапуск синхронизации через wrapper"""
        from app.services.docker_service import ContainerStatus
        
        result = await self.wrapper.restart_sync(timeout=timeout)
        
        if result.get("success"):
            status = self.get_status()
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

    async def remove_container(self) -> bool:
        """Удаление контейнера не поддерживается через wrapper"""
        logger.warning("remove_container not supported via wrapper")
        return False

    async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
        """Потоковая передача логов через wrapper SSE"""
        async for line in self.wrapper.stream_logs(follow=follow, tail=tail):
            yield line

    async def auto_start(self) -> Optional["ContainerStatus"]:
        """
        Автоматический запуск при инициализации.
        
        При использовании wrapper, контейнер уже должен быть запущен
        через docker compose. Этот метод просто проверяет доступность.
        """
        from app.services.docker_service import ContainerStatus
        
        logger.info("=== Auto-start check (wrapper mode) ===")
        
        if not self.is_available:
            logger.warning("Bandersnatch wrapper not available")
            return None

        await self.initialize()
        
        if self._initialized:
            logger.info("Bandersnatch wrapper is available and running")
            return self.get_status()
        
        return None


# Глобальная переменная для обратной совместимости
# При использовании wrapper, эта переменная инициализируется вместо DockerService
docker_service = DockerServiceWrapper()
