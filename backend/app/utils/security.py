"""
Утилиты безопасности.

Предоставляет функции для:
- Хеширования и проверки паролей (bcrypt)
- Создания и верификации JWT токенов (python-jose)

Принципы:
- Secure by default: безопасные настройки по умолчанию
- Defense in depth: многоуровневая проверка
- Logging: логирование событий безопасности
"""
from datetime import datetime, timezone, timedelta
from typing import Optional

import bcrypt
from jose import JWTError, jwt
import structlog

from app.config import settings

logger = structlog.get_logger(__name__)

# Константы для токенов
TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"


def _mask_sensitive(value: str, visible_chars: int = 20) -> str:
    """
    Маскирование чувствительных данных для логирования.
    
    Args:
        value: Значение для маскирования
        visible_chars: Количество видимых символов
        
    Returns:
        Замаскированная строка
    """
    if len(value) > visible_chars:
        return value[:visible_chars] + "..."
    return value


def hash_password(password: str) -> str:
    """
    Хеширование пароля с помощью bcrypt.
    
    Использует bcrypt с автоматической генерацией соли.
    Каждый хеш содержит уникальную соль.
    
    Args:
        password: Пароль в открытом виде
        
    Returns:
        Хешированный пароль
        
    Example:
        >>> hashed = hash_password("SecureP@ssw0rd")
        >>> hashed.startswith("$2b$")
        True
    """
    logger.debug(
        "Hashing password",
        password_length=len(password),
    )
    
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()  # Генерация уникальной соли
    hashed = bcrypt.hashpw(password_bytes, salt)
    result = hashed.decode("utf-8")
    
    logger.debug("Password hashed successfully")
    return result


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Проверка пароля путем сравнения с хешем.
    
    Использует bcrypt.checkpw для безопасного сравнения,
    защищенного от атак по времени выполнения.
    
    Args:
        plain_password: Пароль в открытом виде
        hashed_password: Хешированный пароль для сравнения
        
    Returns:
        True если пароли совпадают, False иначе
        
    Example:
        >>> hashed = hash_password("password")
        >>> verify_password("password", hashed)
        True
        >>> verify_password("wrong", hashed)
        False
    """
    try:
        logger.debug(
            "Verifying password",
            password_length=len(plain_password),
            hash_prefix=_mask_sensitive(hashed_password),
        )
        
        password_bytes = plain_password.encode("utf-8")
        hashed_bytes = hashed_password.encode("utf-8")
        result = bcrypt.checkpw(password_bytes, hashed_bytes)
        
        logger.debug(
            "Password verification result",
            valid=result,
        )
        return result
        
    except Exception as e:
        logger.warning(
            "Password verification failed",
            error=str(e),
        )
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Создание JWT access токена.
    
    Access токен используется для аутентификации запросов.
    Время жизни по умолчанию: ACCESS_TOKEN_EXPIRE_MINUTES (15 минут).
    
    Args:
        data: Данные для кодирования (обычно {"sub": user_id, "username": ..., "role": ...})
        expires_delta: Время жизни токена (по умолчанию 15 минут)
        
    Returns:
        JWT токен в формате base64
        
    Example:
        >>> token = create_access_token({"sub": "user-id", "role": "admin"})
        >>> token.startswith("eyJ")
        True
    """
    logger.debug(
        "Creating access token",
        data_keys=list(data.keys()),
        expires_delta=str(expires_delta) if expires_delta else f"{settings.ACCESS_TOKEN_EXPIRE_MINUTES} minutes",
    )
    
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": TOKEN_TYPE_ACCESS,
    })
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    
    logger.info(
        "Access token created",
        token_prefix=_mask_sensitive(encoded_jwt),
        expires_at=expire.isoformat(),
    )
    
    return encoded_jwt


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Создание JWT refresh токена.
    
    Refresh токен используется для получения нового access токена
    без повторной аутентификации. Время жизни по умолчанию:
    REFRESH_TOKEN_EXPIRE_DAYS (7 дней).
    
    Args:
        data: Данные для кодирования (обычно {"sub": user_id})
        expires_delta: Время жизни токена (по умолчанию 7 дней)
        
    Returns:
        JWT токен в формате base64
        
    Example:
        >>> token = create_refresh_token({"sub": "user-id"})
        >>> token.startswith("eyJ")
        True
    """
    logger.debug(
        "Creating refresh token",
        data_keys=list(data.keys()),
        expires_delta=str(expires_delta) if expires_delta else f"{settings.REFRESH_TOKEN_EXPIRE_DAYS} days",
    )
    
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": TOKEN_TYPE_REFRESH,
    })
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    
    logger.info(
        "Refresh token created",
        token_prefix=_mask_sensitive(encoded_jwt),
        expires_at=expire.isoformat(),
    )
    
    return encoded_jwt


def verify_token(token: str, token_type: str = TOKEN_TYPE_ACCESS) -> Optional[dict]:
    """
    Проверка и декодирование JWT токена.
    
    Проверяет:
    1. Корректность подписи токена
    2. Время действия (exp)
    3. Тип токена (access/refresh)
    
    Args:
        token: JWT токен для проверки
        token_type: Ожидаемый тип токена (access или refresh)
        
    Returns:
        Декодированные данные токена или None при ошибке
        
    Example:
        >>> payload = verify_token(token, "access")
        >>> if payload:
        ...     user_id = payload.get("sub")
    """
    token_prefix = _mask_sensitive(token)
    
    logger.debug(
        "Verifying token",
        token_prefix=token_prefix,
        expected_type=token_type,
    )
    
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        
        logger.debug(
            "Token decoded successfully",
            payload_keys=list(payload.keys()) if payload else None,
        )
        
        # Проверка типа токена
        if payload.get("type") != token_type:
            logger.warning(
                "Token type mismatch",
                expected=token_type,
                actual=payload.get("type"),
            )
            return None
        
        logger.debug(
            "Token type verified",
            type=payload.get("type"),
        )
        
        return payload
        
    except JWTError as e:
        logger.warning(
            "Token verification failed",
            error=str(e),
            token_type=token_type,
        )
        return None


def generate_password(length: int = 16) -> str:
    """
    Генерация случайного пароля.
    
    Создает криптографически стойкий пароль заданной длины,
    содержащий буквы верхнего/нижнего регистра, цифры и спецсимволы.
    
    Args:
        length: Длина пароля (по умолчанию 16)
        
    Returns:
        Случайный пароль
        
    Example:
        >>> password = generate_password(16)
        >>> len(password)
        16
    """
    import secrets
    import string
    
    if length < 8:
        raise ValueError("Минимальная длина пароля - 8 символов")
    
    # Алфавит: буквы, цифры, спецсимволы
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    
    # Генерация пароля с обязательным наличием каждого типа символов
    password = [
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%^&*"),
    ]
    
    # Оставшиеся символы
    password += [secrets.choice(alphabet) for _ in range(length - 4)]
    
    # Перемешивание
    password_list = list(password)
    secrets.SystemRandom().shuffle(password_list)
    
    return "".join(password_list)
