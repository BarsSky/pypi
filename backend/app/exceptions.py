"""
Модуль исключений приложения.

Содержит кастомные исключения для обработки ошибок бизнес-логики
и предоставления структурированных ответов API.
"""
import structlog
from typing import Optional, Dict, Any, List
from fastapi import HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.requests import Request

logger = structlog.get_logger(__name__)


class AppException(Exception):
    """
    Базовое исключение приложения.
    
    Все кастомные исключения должны наследоваться от этого класса.
    """
    
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "INTERNAL_ERROR",
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование исключения в словарь для API ответа"""
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
            }
        }


class ValidationException(AppException):
    """
    Исключение валидации данных.
    
    Используется при ошибках валидации входных данных.
    """
    
    def __init__(
        self,
        message: str = "Validation error",
        errors: Optional[List[str]] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="VALIDATION_ERROR",
            details={"errors": errors or [], **(details or {})},
        )


class NotFoundException(AppException):
    """
    Исключение "ресурс не найден".
    
    Используется когда запрашиваемый ресурс не существует.
    """
    
    def __init__(
        self,
        resource_type: str = "Resource",
        resource_id: Optional[str] = None,
        message: Optional[str] = None,
    ):
        msg = message or f"{resource_type} not found" + (f" (id: {resource_id})" if resource_id else "")
        super().__init__(
            message=msg,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="NOT_FOUND",
            details={"resource_type": resource_type, "resource_id": resource_id},
        )


class UnauthorizedException(AppException):
    """
    Исключение аутентификации.
    
    Используется когда пользователь не аутентифицирован.
    """
    
    def __init__(
        self,
        message: str = "Unauthorized",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
            details=details,
        )


class ForbiddenException(AppException):
    """
    Исключение авторизации.
    
    Используется когда у пользователя недостаточно прав.
    """
    
    def __init__(
        self,
        message: str = "Forbidden",
        required_role: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
            details={"required_role": required_role, **(details or {})},
        )


class ConflictException(AppException):
    """
    Исключение конфликта данных.
    
    Используется при попытке создать ресурс, который уже существует.
    """
    
    def __init__(
        self,
        message: str = "Resource conflict",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
            details=details,
        )


class ServiceUnavailableException(AppException):
    """
    Исключение недоступности сервиса.
    
    Используется когда внешний сервис недоступен.
    """
    
    def __init__(
        self,
        service_name: str = "Service",
        message: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        msg = message or f"{service_name} is unavailable"
        super().__init__(
            message=msg,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="SERVICE_UNAVAILABLE",
            details={"service_name": service_name, **(details or {})},
        )


class DockerException(AppException):
    """
    Исключение ошибок Docker.
    
    Используется при ошибках управления Docker контейнерами.
    """
    
    def __init__(
        self,
        message: str = "Docker operation failed",
        operation: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DOCKER_ERROR",
            details={"operation": operation, **(details or {})},
        )


class ConfigException(AppException):
    """
    Исключение конфигурации.
    
    Используется при ошибках конфигурации приложения.
    """
    
    def __init__(
        self,
        message: str = "Configuration error",
        config_key: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="CONFIG_ERROR",
            details={"config_key": config_key, **(details or {})},
        )


class SyncException(AppException):
    """
    Исключение синхронизации.
    
    Используется при ошибках синхронизации пакетов.
    """
    
    def __init__(
        self,
        message: str = "Sync operation failed",
        job_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="SYNC_ERROR",
            details={"job_id": job_id, **(details or {})},
        )


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    Обработчик кастомных исключений приложения.
    
    Регистрируется в FastAPI приложении для глобальной обработки исключений.
    """
    logger.warning(
        "Application exception",
        exception_type=type(exc).__name__,
        error_code=exc.error_code,
        message=exc.message,
        path=request.url.path,
        method=request.method,
        details=exc.details if exc.details else None,
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_dict(),
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    Обработчик стандартных HTTP исключений FastAPI.
    
    Преобразует стандартные HTTPException в структурированный JSON ответ.
    """
    logger.warning(
        "HTTP exception",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path,
        method=request.method,
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": str(exc.detail),
                "details": getattr(exc, "headers", None),
            }
        },
        headers=getattr(exc, "headers", None),
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Обработчик всех необработанных исключений.
    
    Перехватывает все исключения, которые не были обработаны другими обработчиками.
    """
    logger.exception(
        "Unhandled exception",
        exception_type=type(exc).__name__,
        path=request.url.path,
        method=request.method,
        exc_info=exc,
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred",
                "details": {},
            }
        },
    )


def register_exception_handlers(app) -> None:
    """
    Регистрация всех обработчиков исключений в FastAPI приложении.
    
    Args:
        app: Экземпляр FastAPI приложения
    """
    from fastapi import FastAPI
    
    if not isinstance(app, FastAPI):
        logger.error("Invalid app type for exception handler registration")
        return
    
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)
    
    logger.info("Exception handlers registered successfully")
