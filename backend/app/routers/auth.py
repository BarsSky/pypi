"""
Роутер аутентификации и авторизации.

Предоставляет endpoints для:
- Входа/выхода пользователей
- Обновления токенов
- Получения информации о текущем пользователе

Принципы:
- Single Responsibility: каждый endpoint отвечает за одну операцию
- Security: безопасная обработка токенов и паролей
- Audit Logging: логирование всех действий
"""
from datetime import datetime, timezone, timedelta
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.auth import get_current_user
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshTokenRequest
from app.schemas.user import Token, TokenRefresh, UserResponse
from app.utils.security import (
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token,
)

logger = structlog.get_logger(__name__)

router = APIRouter()


def _create_audit_entry(
    user_id: str,
    action: str,
    details: dict,
    ip_address: str | None = None,
) -> AuditLog:
    """
    Создание записи аудита.
    
    Args:
        user_id: ID пользователя
        action: Тип действия
        details: Детали действия
        ip_address: IP-адрес клиента
        
    Returns:
        Экземпляр AuditLog
    """
    return AuditLog(
        user_id=user_id,
        action=action,
        details=details,
        ip_address=ip_address,
    )


async def _authenticate_user(
    db: AsyncSession,
    username: str,
    password: str,
    client_ip: str,
) -> User:
    """
    Аутентификация пользователя.
    
    Args:
        db: Сессия базы данных
        username: Имя пользователя
        password: Пароль
        client_ip: IP-адрес клиента
        
    Returns:
        Экземпляр User при успешной аутентификации
        
    Raises:
        HTTPException: При неудачной аутентификации
    """
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    
    if user is None:
        logger.warning(
            "Login failed: user not found",
            username=username,
            ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not verify_password(password, user.password_hash):
        logger.warning(
            "Login failed: invalid password",
            username=username,
            user_id=user.id,
            ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        logger.warning(
            "Login failed: inactive user",
            username=username,
            user_id=user.id,
            ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    
    return user


@router.post("/login", response_model=Token)
async def login(
    request: LoginRequest,
    request_obj: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Token:
    """
    Вход пользователя в систему.
    
    Создает access и refresh токены для аутентифицированного пользователя.
    
    Args:
        request: Данные для входа (username, password)
        request_obj: Объект запроса для получения IP
        db: Сессия базы данных
        
    Returns:
        Token с access и refresh токенами
        
    Raises:
        HTTPException: При неверных учетных данных
    """
    client_ip = request_obj.client.host if request_obj.client else "unknown"
    
    logger.info(
        "Login attempt",
        username=request.username,
        ip=client_ip,
    )
    
    # Аутентификация
    user = await _authenticate_user(
        db=db,
        username=request.username,
        password=request.password,
        client_ip=client_ip,
    )
    
    # Обновление времени последнего входа
    user.last_login = datetime.now(timezone.utc)
    
    # Создание токенов
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "username": user.username,
            "role": user.role,
        }
    )
    refresh_token = create_refresh_token(
        data={"sub": str(user.id)},
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    
    # Audit log
    audit_entry = _create_audit_entry(
        user_id=user.id,
        action="login",
        details={
            "username": user.username,
            "ip": client_ip,
        },
        ip_address=client_ip,
    )
    db.add(audit_entry)
    
    await db.commit()
    
    logger.info(
        "Login successful",
        user_id=str(user.id),
        username=user.username,
        role=user.role,
        ip=client_ip,
    )
    
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post("/refresh", response_model=TokenRefresh)
async def refresh_token(
    request: RefreshTokenRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenRefresh:
    """
    Обновление access токена по refresh токену.
    
    Args:
        request: Refresh token
        db: Сессия базы данных
        
    Returns:
        TokenRefresh с новым access токеном
        
    Raises:
        HTTPException: При невалидном или истекшем refresh токене
    """
    token_prefix = (
        request.refresh_token[:20] + "..."
        if len(request.refresh_token) > 20
        else request.refresh_token
    )
    
    logger.debug(
        "Token refresh requested",
        token_prefix=token_prefix,
    )
    
    # Проверка refresh токена
    payload = verify_token(request.refresh_token, token_type="refresh")
    if payload is None:
        logger.warning(
            "Token refresh failed: invalid or expired token",
            token_prefix=token_prefix,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    
    user_id = payload.get("sub")
    logger.debug(
        "Refresh token payload decoded",
        user_id=user_id,
    )
    
    # Проверка существования пользователя
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        logger.warning(
            "Token refresh failed: user not found",
            user_id=user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    
    if not user.is_active:
        logger.warning(
            "Token refresh failed: user inactive",
            user_id=user_id,
            username=user.username,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    
    # Создание нового access токена
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "username": user.username,
            "role": user.role,
        }
    )
    
    logger.info(
        "Token refresh successful",
        user_id=str(user.id),
        username=user.username,
    )
    
    return TokenRefresh(access_token=access_token)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    """
    Получение информации о текущем пользователе.
    
    Args:
        current_user: Текущий аутентифицированный пользователь
        
    Returns:
        Информация о пользователе
    """
    logger.debug(
        "User info requested",
        user_id=str(current_user.id),
        username=current_user.username,
    )
    return current_user


@router.post("/logout")
async def logout(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """
    Выход пользователя из системы.
    
    Логирует действие выхода в audit log.
    
    Args:
        current_user: Текущий аутентифицированный пользователь
        db: Сессия базы данных
        
    Returns:
        Сообщение об успешном выходе
    """
    logger.info(
        "Logout requested",
        user_id=str(current_user.id),
        username=current_user.username,
    )
    
    # Audit log
    audit_entry = _create_audit_entry(
        user_id=current_user.id,
        action="logout",
        details={"username": current_user.username},
    )
    db.add(audit_entry)
    await db.commit()
    
    logger.info(
        "Logout successful",
        user_id=str(current_user.id),
        username=current_user.username,
    )
    
    return {"message": "Logged out successfully"}
