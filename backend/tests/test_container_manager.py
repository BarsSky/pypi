"""
Тесты для container_manager.

Проверяют Protocol, фабричную функцию и реализации менеджеров контейнеров.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.container_manager import (
    ContainerManagerProtocol,
    BaseContainerManager,
    WrapperContainerManager,
    DockerContainerManager,
    create_container_manager,
    ContainerStatus,
    ValidationResult,
)
from app.config import settings


class TestContainerStatus:
    """Тесты для модели ContainerStatus"""
    
    def test_container_status_running(self):
        """Создание статуса running"""
        status = ContainerStatus(
            container_id="abc123",
            status="running",
            health="healthy",
            ports={"8080/tcp": "8080"},
        )
        
        assert status.status == "running"
        assert status.health == "healthy"
        assert status.is_running is True
        assert status.is_stopped is False
    
    def test_container_status_stopped(self):
        """Создание статуса stopped"""
        status = ContainerStatus(
            container_id="abc123",
            status="stopped",
            health=None,
        )
        
        assert status.status == "stopped"
        assert status.is_running is False
        assert status.is_stopped is True
    
    def test_container_status_repr(self):
        """Метод __repr__"""
        status = ContainerStatus(
            container_id="abc123",
            status="running",
            health="healthy",
        )
        
        expected = "<ContainerStatus(id=abc123, status=running, health=healthy)>"
        assert repr(status) == expected


class TestValidationResult:
    """Тесты для модели ValidationResult"""
    
    def test_validation_result_valid(self):
        """Валидный результат"""
        result = ValidationResult(
            valid=True,
            errors=[],
            warnings=[],
        )
        
        assert result.valid is True
        assert result.is_valid is True
    
    def test_validation_result_invalid(self):
        """Невалидный результат"""
        result = ValidationResult(
            valid=False,
            errors=["Error 1", "Error 2"],
            warnings=["Warning 1"],
        )
        
        assert result.valid is False
        assert result.is_valid is False
        assert len(result.errors) == 2
        assert len(result.warnings) == 1
    
    def test_validation_result_repr(self):
        """Метод __repr__"""
        result = ValidationResult(valid=True, errors=[], warnings=[])
        
        assert repr(result) == "<ValidationResult(valid=True, errors=0, warnings=0)>"


class TestBaseContainerManager:
    """Тесты для абстрактного базового класса"""
    
    def test_base_class_cannot_be_instantiated(self):
        """Базовый класс нельзя инстанцировать"""
        with pytest.raises(TypeError):
            BaseContainerManager()
    
    def test_base_class_has_required_methods(self):
        """Базовый класс имеет требуемые методы"""
        # Проверяем что методы объявлены
        assert hasattr(BaseContainerManager, 'start')
        assert hasattr(BaseContainerManager, 'stop')
        assert hasattr(BaseContainerManager, 'restart')
        assert hasattr(BaseContainerManager, 'remove')
        assert hasattr(BaseContainerManager, 'get_status')
        assert hasattr(BaseContainerManager, 'validate_config')
        assert hasattr(BaseContainerManager, 'stream_logs')


class TestWrapperContainerManager:
    """Тесты для WrapperContainerManager"""
    
    @pytest.fixture
    def wrapper_manager(self):
        """Создание менеджера для тестов"""
        return WrapperContainerManager(
            host="localhost",
            port=8080,
            timeout=30,
        )
    
    def test_wrapper_initialization(self, wrapper_manager):
        """Инициализация wrapper менеджера"""
        assert wrapper_manager.base_url == "http://localhost:8080"
        assert wrapper_manager.timeout == 30
    
    def test_wrapper_validate_config(self, wrapper_manager):
        """Валидация конфигурации wrapper"""
        result = wrapper_manager.validate_config()
        
        assert isinstance(result, ValidationResult)
        assert result.valid is True
    
    def test_wrapper_validate_config_with_repo_path(self, wrapper_manager):
        """Валидация с путем к репозиторию"""
        result = wrapper_manager.validate_config(repo_path="/opt/packages")
        
        assert isinstance(result, ValidationResult)


class TestDockerContainerManager:
    """Тесты для DockerContainerManager"""
    
    @pytest.fixture
    def docker_manager(self):
        """Создание менеджера для тестов"""
        return DockerContainerManager()
    
    def test_docker_initialization(self, docker_manager):
        """Инициализация docker менеджера"""
        assert docker_manager._client is None
    
    def test_docker_validate_config(self, docker_manager):
        """Валидация конфигурации docker"""
        result = docker_manager.validate_config()
        
        assert isinstance(result, ValidationResult)


class TestCreateContainerManager:
    """Тесты для фабричной функции"""
    
    def test_create_wrapper_manager(self):
        """Создание wrapper менеджера"""
        manager = create_container_manager(mode="wrapper")
        
        assert isinstance(manager, WrapperContainerManager)
    
    def test_create_docker_manager(self):
        """Создание docker менеджера"""
        manager = create_container_manager(mode="docker")
        
        assert isinstance(manager, DockerContainerManager)
    
    def test_create_default_manager(self):
        """Создание менеджера по умолчанию"""
        # По умолчанию используется settings.BANDERSNATCH_MODE
        manager = create_container_manager()
        
        if settings.BANDERSNATCH_MODE == "wrapper":
            assert isinstance(manager, WrapperContainerManager)
        else:
            assert isinstance(manager, DockerContainerManager)
    
    def test_create_invalid_mode(self):
        """Создание с невалидным режимом"""
        with pytest.raises(ValueError) as exc_info:
            create_container_manager(mode="invalid")
        
        assert "Invalid bandersnatch mode" in str(exc_info.value)


class TestContainerManagerProtocol:
    """Тесты для Protocol"""
    
    def test_protocol_definition(self):
        """Protocol определяет интерфейс"""
        # Protocol используется для type checking
        # Проверяем что он определен
        assert ContainerManagerProtocol is not None
    
    def test_protocol_methods(self):
        """Protocol определяет требуемые методы"""
        # Проверяем наличие методов в Protocol
        protocol_methods = [
            'start', 'stop', 'restart', 'remove',
            'get_status', 'validate_config', 'stream_logs',
        ]
        
        for method in protocol_methods:
            assert hasattr(ContainerManagerProtocol, method)


class TestIntegrationWithSettings:
    """Интеграционные тесты с настройками"""
    
    def test_wrapper_port_from_settings(self):
        """Использование порта из настроек"""
        manager = WrapperContainerManager(
            host=settings.BANDERSNATCH_WRAPPER_HOST,
            port=settings.BANDERSNATCH_WRAPPER_PORT,
        )
        
        expected_url = f"http://{settings.BANDERSNATCH_WRAPPER_HOST}:{settings.BANDERSNATCH_WRAPPER_PORT}"
        assert manager.base_url == expected_url
    
    def test_timeout_from_settings(self):
        """Использование таймаута из настроек"""
        manager = WrapperContainerManager(
            host="localhost",
            port=8080,
            timeout=settings.BANDERSNATCH_WRAPPER_TIMEOUT,
        )
        
        assert manager.timeout == settings.BANDERSNATCH_WRAPPER_TIMEOUT
