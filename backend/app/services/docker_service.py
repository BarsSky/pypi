"""
Сервис управления Docker контейнерами.

Этот модуль предоставляет единый интерфейс для управления контейнерами,
используя новый модуль container_manager с разделением ответственности.

DEPRECATED: Этот класс сохранен для обратной совместимости.
Новый код должен использовать container_manager из app.services.container_manager.
"""
import os
from typing import Optional, List, AsyncGenerator
import structlog

from app.services.container_manager import (
    ContainerStatus,
    ValidationResult,
    create_container_manager,
)

logger = structlog.get_logger(__name__)

# Определяем режим работы для обратной совместимости
BANDERSNATCH_MODE = os.environ.get("BANDERSNATCH_MODE", "wrapper")


class DockerService:
    """
    Обертка для обратной совместимости.
    
    DEPRECATED: Используйте напрямую container_manager из app.services.container_manager
    """
    
    BANDERSNATCH_CONTAINER_NAME = "bandersnatch-mirror"
    
    def __init__(self):
        """Инициализация через фабрику"""
        self._manager = create_container_manager(BANDERSNATCH_MODE)
        logger.info("DockerService initialized via factory", mode=BANDERSNATCH_MODE)
    
    @property
    def is_available(self) -> bool:
        """Проверка доступности сервиса"""
        return self._manager.is_available
    
    @property
    def _mode(self) -> str:
        """Получение текущего режима"""
        return BANDERSNATCH_MODE
    
    @property
    def _initialized(self) -> bool:
        """Проверка инициализации"""
        return self._manager.is_available
    
    def validate_config(self, repo_path: Optional[str] = None) -> ValidationResult:
        """Валидация конфигурации"""
        return self._manager.validate_config(repo_path)
    
    def get_status(self) -> Optional[ContainerStatus]:
        """Получение статуса контейнера"""
        return self._manager.get_status()
    
    async def start_container(self, repo_path: Optional[str] = None) -> ContainerStatus:
        """Запуск контейнера"""
        return await self._manager.start(repo_path)
    
    async def stop_container(self, timeout: int = 10) -> ContainerStatus:
        """Остановка контейнера"""
        return await self._manager.stop(timeout)
    
    async def restart_container(self, timeout: int = 10) -> ContainerStatus:
        """Перезапуск контейнера"""
        return await self._manager.restart(timeout)
    
    async def remove_container(self) -> bool:
        """Удаление контейнера"""
        return await self._manager.remove()
    
    async def stream_logs(self, follow: bool = True, tail: int = 100) -> AsyncGenerator[str, None]:
        """Потоковая передача логов"""
        async for line in self._manager.stream_logs(follow=follow, tail=tail):
            yield line
    
    async def auto_start(self) -> Optional[ContainerStatus]:
        """Автоматический запуск"""
        return await self._manager.auto_start()


# Глобальный экземпляр сервиса (для обратной совместимости)
docker_service = DockerService()

# Экспорт для нового кода
from app.services.container_manager import (
    container_manager,
    create_container_manager,
    WrapperContainerManager,
    DockerContainerManager,
)

__all__ = [
    'docker_service',
    'container_manager',
    'create_container_manager',
    'WrapperContainerManager',
    'DockerContainerManager',
    'ContainerStatus',
    'ValidationResult',
    'BANDERSNATCH_MODE',
]
