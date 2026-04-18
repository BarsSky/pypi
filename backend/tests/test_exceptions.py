"""
Тесты для системы обработки исключений.

Проверяют иерархию исключений и обработчики FastAPI.
"""
import pytest
from fastapi import FastAPI, Request, HTTPException
from httpx import AsyncClient, ASGITransport

from app.exceptions import (
    AppException,
    ValidationException,
    NotFoundException,
    UnauthorizedException,
    ForbiddenException,
    ConflictException,
    ServiceUnavailableException,
    DockerException,
    ConfigException,
    SyncException,
    register_exception_handlers,
)


class TestExceptionHierarchy:
    """Тесты для иерархии исключений"""
    
    def test_app_exception_base(self):
        """Базовое исключение AppException"""
        exc = AppException(message="Test error")
        
        assert exc.message == "Test error"
        assert exc.status_code == 500
        assert exc.error_code == "INTERNAL_ERROR"
        assert exc.details is None
    
    def test_app_exception_custom_params(self):
        """AppException с кастомными парамет��ами"""
        exc = AppException(
            message="Custom error",
            status_code=400,
            error_code="CUSTOM_ERROR",
            details={"field": "value"},
        )
        
        assert exc.message == "Custom error"
        assert exc.status_code == 400
        assert exc.error_code == "CUSTOM_ERROR"
        assert exc.details == {"field": "value"}
    
    def test_validation_exception(self):
        """ValidationException"""
        exc = ValidationException(message="Validation failed")
        
        assert exc.status_code == 400
        assert exc.error_code == "VALIDATION_ERROR"
    
    def test_not_found_exception(self):
        """NotFoundException"""
        exc = NotFoundException(message="Resource not found")
        
        assert exc.status_code == 404
        assert exc.error_code == "NOT_FOUND"
    
    def test_unauthorized_exception(self):
        """UnauthorizedException"""
        exc = UnauthorizedException(message="Unauthorized")
        
        assert exc.status_code == 401
        assert exc.error_code == "UNAUTHORIZED"
    
    def test_forbidden_exception(self):
        """ForbiddenException"""
        exc = ForbiddenException(message="Forbidden")
        
        assert exc.status_code == 403
        assert exc.error_code == "FORBIDDEN"
    
    def test_conflict_exception(self):
        """ConflictException"""
        exc = ConflictException(message="Conflict")
        
        assert exc.status_code == 409
        assert exc.error_code == "CONFLICT"
    
    def test_service_unavailable_exception(self):
        """ServiceUnavailableException"""
        exc = ServiceUnavailableException(message="Service unavailable")
        
        assert exc.status_code == 503
        assert exc.error_code == "SERVICE_UNAVAILABLE"
    
    def test_docker_exception(self):
        """DockerException"""
        exc = DockerException(message="Docker error")
        
        assert exc.status_code == 500
        assert exc.error_code == "DOCKER_ERROR"
    
    def test_config_exception(self):
        """ConfigException"""
        exc = ConfigException(message="Config error")
        
        assert exc.status_code == 400
        assert exc.error_code == "CONFIG_ERROR"
    
    def test_sync_exception(self):
        """SyncException"""
        exc = SyncException(message="Sync error")
        
        assert exc.status_code == 500
        assert exc.error_code == "SYNC_ERROR"


class TestExceptionHandlers:
    """Тесты для обработчиков исключений"""
    
    @pytest.fixture
    def test_app(self):
        """Создание тестового приложения с обработчиками"""
        app = FastAPI()
        register_exception_handlers(app)
        
        @app.get("/app-exception")
        async def raise_app_exception():
            raise AppException(message="App error", status_code=500)
        
        @app.get("/validation-exception")
        async def raise_validation_exception():
            raise ValidationException(message="Validation error")
        
        @app.get("/not-found-exception")
        async def raise_not_found_exception():
            raise NotFoundException(message="Not found")
        
        @app.get("/http-exception")
        async def raise_http_exception():
            raise HTTPException(status_code=400, detail="HTTP error")
        
        @app.get("/general-exception")
        async def raise_general_exception():
            raise ValueError("General error")
        
        return app
    
    @pytest.mark.asyncio
    async def test_app_exception_handler(self, test_app):
        """Обработчик AppException"""
        async with AsyncClient(
            transport=ASGITransport(app=test_app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/app-exception")
            
            assert response.status_code == 500
            data = response.json()
            
            assert data["error_code"] == "INTERNAL_ERROR"
            assert data["message"] == "App error"
    
    @pytest.mark.asyncio
    async def test_validation_exception_handler(self, test_app):
        """Обработчик ValidationException"""
        async with AsyncClient(
            transport=ASGITransport(app=test_app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/validation-exception")
            
            assert response.status_code == 400
            data = response.json()
            
            assert data["error_code"] == "VALIDATION_ERROR"
            assert data["message"] == "Validation error"
    
    @pytest.mark.asyncio
    async def test_not_found_exception_handler(self, test_app):
        """Обработчик NotFoundException"""
        async with AsyncClient(
            transport=ASGITransport(app=test_app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/not-found-exception")
            
            assert response.status_code == 404
            data = response.json()
            
            assert data["error_code"] == "NOT_FOUND"
            assert data["message"] == "Not found"
    
    @pytest.mark.asyncio
    async def test_http_exception_handler(self, test_app):
        """Обработчик HTTPException"""
        async with AsyncClient(
            transport=ASGITransport(app=test_app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/http-exception")
            
            assert response.status_code == 400
            data = response.json()
            
            assert data["message"] == "HTTP error"
    
    @pytest.mark.asyncio
    async def test_general_exception_handler(self, test_app):
        """Обработчик общего исключения"""
        async with AsyncClient(
            transport=ASGITransport(app=test_app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/general-exception")
            
            assert response.status_code == 500
            data = response.json()
            
            assert data["error_code"] == "INTERNAL_ERROR"
            assert "General error" in data["message"]
    
    @pytest.mark.asyncio
    async def test_exception_with_details(self, test_app):
        """Исключение с деталями"""
        app = FastAPI()
        register_exception_handlers(app)
        
        @app.get("/exception-with-details")
        async def raise_exception_with_details():
            raise ValidationException(
                message="Validation failed",
                details={"field": "email", "reason": "invalid format"},
            )
        
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/exception-with-details")
            
            assert response.status_code == 400
            data = response.json()
            
            assert data["details"] == {"field": "email", "reason": "invalid format"}


class TestExceptionInheritance:
    """Тесты для проверки наследования исключений"""
    
    def test_all_exceptions_inherit_from_app_exception(self):
        """Все исключения наследуются от AppException"""
        exceptions = [
            ValidationException("test"),
            NotFoundException("test"),
            UnauthorizedException("test"),
            ForbiddenException("test"),
            ConflictException("test"),
            ServiceUnavailableException("test"),
            DockerException("test"),
            ConfigException("test"),
            SyncException("test"),
        ]
        
        for exc in exceptions:
            assert isinstance(exc, AppException)
    
    def test_exception_can_be_caught_as_app_exception(self):
        """Исключения можно ловить как AppException"""
        def raise_and_catch():
            raise ValidationException("test")
        
        try:
            raise_and_catch()
        except AppException as e:
            assert isinstance(e, ValidationException)
            assert e.message == "test"
    
    def test_exception_string_representation(self):
        """Строковое представление исключений"""
        exc = ValidationException(message="Test error")
        
        assert str(exc) == "Test error"
