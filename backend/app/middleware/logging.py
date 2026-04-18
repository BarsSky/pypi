"""
Middleware логирования.

Настройка структурированного логирования через structlog с поддержкой
JSON формата для production и текстового для разработки.

Принципы:
- Централизованная конфигурация логирования
- Поддержка JSON и текстового формата
- Интеграция с pythonjsonlogger для стандартного logging
"""
import logging
import sys
from typing import Optional

import structlog
from pythonjsonlogger import jsonlogger

from app.config import settings


def get_json_formatter() -> jsonlogger.JsonFormatter:
    """
    Создание JSON форматтера для структурированных логов.
    
    Returns:
        JsonFormatter для вывода логов в JSON формате
    """
    return jsonlogger.JsonFormatter(
        fmt="%(timestamp)s %(level)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )


def get_console_handler(log_level: int) -> logging.StreamHandler:
    """
    Создание консольного обработчика логов.
    
    Args:
        log_level: Уровень логирования
        
    Returns:
        StreamHandler для вывода в stdout
    """
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(get_json_formatter())
    console_handler.setLevel(log_level)
    return console_handler


def setup_logging() -> None:
    """
    Настройка системы логирования.
    
    Конфигурирует:
    1. Стандартный logging через Python
    2. structlog для структурированного логирования
    
    Формат вывода зависит от settings.LOG_FORMAT:
    - "json": JSON формат для production
    - "text": Текстовый формат с цветами для разработки
    """
    # Получение уровня логирования
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    
    # Настройка root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.addHandler(get_console_handler(log_level))
    
    # Настройка structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            _get_output_processor(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def _get_output_processor():
    """
    Получение процессора вывода в зависимости от настроек.
    
    Returns:
        JSONRenderer или ConsoleRenderer
    """
    if settings.LOG_FORMAT == "json":
        return structlog.processors.JSONRenderer()
    return structlog.dev.ConsoleRenderer(colors=True)


def get_logger(name: Optional[str] = None) -> structlog.BoundLogger:
    """
    Получение экземпляра логгера.
    
    Args:
        name: Имя логгера (по умолчанию __name__)
        
    Returns:
        BoundLogger structlog
    """
    if name is None:
        name = __name__
    return structlog.get_logger(name)


class LoggingMiddleware:
    """
    Middleware для логирования HTTP запросов.
    
    Может быть использован для логирования всех входящих
    запросов с деталями (метод, путь, статус, время выполнения).
    """
    
    def __init__(self, app):
        """
        Инициализация middleware.
        
        Args:
            app: FastAPI приложение
        """
        self.app = app
        self.logger = get_logger("http")
    
    async def __call__(self, scope, receive, send):
        """
        Обработка запроса.
        
        Args:
            scope: ASGI scope
            receive: ASGI receive
            send: ASGI send
        """
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        method = scope["method"]
        path = scope["path"]
        
        self.logger.info(
            "HTTP request started",
            method=method,
            path=path,
        )
        
        # Вызов приложения
        await self.app(scope, receive, send)
        
        self.logger.info(
            "HTTP request completed",
            method=method,
            path=path,
        )
