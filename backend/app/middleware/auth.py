"""
Middleware аутентификации и авторизации.

Предоставляет зависимости для проверки токенов и ролей пользователей.
Использует JWT токены для аутентификации.

Принципы:
- Single Responsibility: каждая функция проверяет один аспект
- Dependency Injection: зависимости через FastAPI Depends
- Security: безопасная обработка токенов с маскированием
"""
from typing import Annotated, Optional

import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.utils.security import verify_token

logger = structlog.get_logger(__name__)

# Схема безопасности для JWT токенов
security = HTTPBearer(
    description="JWT Bearer token",
    auto_error=False,  # Не выбрасывать ошибку автоматически
)


def _mask_token(token: str) -> str:
    """
    Маскирование токена для безопасного логирования.
    
    Args:
        token: Полный токен
        
    Returns:
        Замаскированная версия токена (первые 20 символов + "...")
    """
    if len(token) > 20:
        return token[:20] + "..."
    return token


async def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """
    Получение текущего пользователя из JWT токена.
    
    Извлекает и проверяет JWT токен из заголовка Authorization,
    затем находит соответствующего пользователя в базе данных.
    
    Args:
        credentials: JWT токен из заголовка Authorization
        db: Сессия базы данных
        
    Returns:
        Экземпляр User при успешной аутентификации
        
    Raises:
        HTTPException: При отсутствии токена, истечении срока или отсутствии пользователя
    """
    if credentials is None:
        logger.warning("Authorization header missing")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token_prefix = _mask_token(credentials.credentials)
    logger.debug(
        "Authenticating user",
        token_prefix=token_prefix,
    )
    
    # Проверка токена
    payload = verify_token(credentials.credentials)
    if payload is None:
        logger.warning(
            "Token verification failed",
            token_prefix=token_prefix,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id = payload.get("sub")
    if user_id is None:
        logger.warning(
            "Token payload missing sub",
            token_prefix=token_prefix,
            payload_keys=list(payload.keys()) if payload else None,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    logger.debug(
        "Token verified successfully",
        user_id=user_id,
        username=payload.get("username"),
    )
    
    # Поиск пользователя в БД
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        logger.warning(
            "User not found for token",
            user_id=user_id,
            token_prefix=token_prefix,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    logger.info(
        "User authenticated successfully",
        user_id=user.id,
        username=user.username,
        role=user.role,
    )
    
    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """
    Получение активного пользователя.
    
    Проверяет, что пользователь активен (не заблокирован).
    
    Args:
        current_user: Текущий аутентифицированный пользователь
        
    Returns:
        Экземпляр User если пользователь активен
        
    Raises:
        HTTPException: Если пользователь неактивен
    """
    logger.debug(
        "Checking user active status",
        user_id=current_user.id,
        is_active=current_user.is_active,
    )
    
    if not current_user.is_active:
        logger.warning(
            "Inactive user attempted access",
            user_id=current_user.id,
            username=current_user.username,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    
    logger.debug(
        "User is active",
        user_id=current_user.id,
        username=current_user.username,
    )
    
    return current_user


async def get_admin_user(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """
    Проверка прав администратора.
    
    Использует иерархию ролей для проверки доступа к административным
    функциям.
    
    Args:
        current_user: Текущий активный пользователь
        
    Returns:
        Экземпляр User если у пользователя роль admin
        
    Raises:
        HTTPException: Если у пользователя недостаточно прав
    """
    role_hierarchy = {"readonly": 0, "user": 1, "admin": 2}
    
    logger.debug(
        "Checking admin role",
        user_id=current_user.id,
        username=current_user.username,
        role=current_user.role,
    )
    
    user_role_level = role_hierarchy.get(current_user.role, 0)
    admin_role_level = role_hierarchy.get("admin", 0)
    
    if user_role_level < admin_role_level:
        logger.warning(
            "Non-admin user attempted admin operation",
            user_id=current_user.id,
            username=current_user.username,
            role=current_user.role,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Required role: admin",
        )
    
    logger.info(
        "Admin user verified",
        user_id=current_user.id,
        username=current_user.username,
    )
    
    return current_user


# Типовые алиасы для использования в роутерах
# Пример: def my_endpoint(current_user: CurrentUser): ...
CurrentUser = Annotated[User, Depends(get_current_user)]
ActiveUser = Annotated[User, Depends(get_current_active_user)]
AdminUser = Annotated[User, Depends(get_admin_user)]
