"""
Middleware приложения.

Предоставляет middleware для аутентификации, авторизации и логирования.
"""

from app.middleware.auth import (
    get_current_user,
    get_current_active_user,
    get_admin_user,
    CurrentUser,
    ActiveUser,
    AdminUser,
)
from app.middleware.logging import (
    setup_logging,
    get_logger,
    LoggingMiddleware,
)

__all__ = [
    # Auth
    "get_current_user",
    "get_current_active_user",
    "get_admin_user",
    "CurrentUser",
    "ActiveUser",
    "AdminUser",
    # Logging
    "setup_logging",
    "get_logger",
    "LoggingMiddleware",
]
