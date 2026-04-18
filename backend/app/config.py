"""
Конфигурация приложения

Модуль предоставляет централизованное управление настройками через pydantic-settings.
Настройки сгруппированы по категориям для лучшей организации и читаемости.
"""
from functools import lru_cache
from typing import List, Optional
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApplicationSettings(BaseSettings):
    """Настройки приложения"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    # Basic
    APP_NAME: str = Field(default="Bandersnatch Web Service", description="Имя приложения")
    APP_VERSION: str = Field(default="1.0.0", description="Версия приложения")
    DEBUG: bool = Field(default=False, description="Режим отладки")
    API_PREFIX: str = Field(default="/api", description="Префикс API")
    
    @field_validator("API_PREFIX")
    @classmethod
    def validate_api_prefix(cls, v: str) -> str:
        """Валидация префикса API"""
        if not v.startswith("/"):
            raise ValueError("API_PREFIX должен начинаться с '/'")
        return v.rstrip("/")


class SecuritySettings(BaseSettings):
    """Настройки безопасности"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    SECRET_KEY: str = Field(
        default="your-secret-key-change-in-production",
        description="Секретный ключ для JWT"
    )
    ALGORITHM: str = Field(default="HS256", description="Алгоритм JWT")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, description="Время жизни access token (мин)")
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, description="Время жизни refresh token (дней)")
    
    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        """Проверка секретного ключа"""
        if v == "your-secret-key-change-in-production":
            import warnings
            warnings.warn(
                "Используется секретный ключ по умолчанию! "
                "Установите SECRET_KEY в production окружении.",
                UserWarning
            )
        if len(v) < 32:
            import warnings
            warnings.warn(
                f"SECRET_KEY слишком короткий ({len(v)} символов). "
                "Рекомендуется минимум 32 символа.",
                UserWarning
            )
        return v
    
    @field_validator("ACCESS_TOKEN_EXPIRE_MINUTES")
    @classmethod
    def validate_access_token_expire(cls, v: int) -> int:
        """Валидация времени жизни access token"""
        if v < 1 or v > 1440:  # от 1 минуты до 24 часов
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES должен быть от 1 до 1440")
        return v
    
    @field_validator("REFRESH_TOKEN_EXPIRE_DAYS")
    @classmethod
    def validate_refresh_token_expire(cls, v: int) -> int:
        """Валидация времени жизни refresh token"""
        if v < 1 or v > 365:
            raise ValueError("REFRESH_TOKEN_EXPIRE_DAYS должен быть от 1 до 365")
        return v


class DatabaseSettings(BaseSettings):
    """Настройки базы данных"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    DATABASE_URL: str = Field(
        default="postgresql://bandersnatch:password@localhost:5432/bandersnatch",
        description="URL подключения к PostgreSQL"
    )
    
    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Валидация URL базы данных"""
        # Поддерживаем как postgres:// так и postgresql+asyncpg://
        if not v.startswith("postgresql://") and not v.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL должен начинаться с 'postgresql://' или 'postgresql+asyncpg://'")
        return v


class RedisSettings(BaseSettings):
    """Настройки Redis"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    REDIS_URL: str = Field(default="redis://localhost:6379", description="URL подключения к Redis")
    CELERY_BROKER_URL: str = Field(
        default="redis://localhost:6379/0",
        description="URL брокера Celery"
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://localhost:6379/1",
        description="URL бэкенда результатов Celery"
    )
    
    @field_validator("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND")
    @classmethod
    def validate_redis_url(cls, v: str) -> str:
        """Валидация URL Redis"""
        if not v.startswith("redis://"):
            raise ValueError("Redis URL должен начинаться с 'redis://'")
        return v


class BandersnatchSettings(BaseSettings):
    """Настройки Bandersnatch"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    # Paths
    BANDERSNATCH_CONFIG_PATH: str = Field(
        default="/opt/bandersnatch/bandersnatch.conf",
        description="Путь к конфигурации bandersnatch"
    )
    MIRROR_PATH: str = Field(default="/opt/packages", description="Путь к зеркалу пакетов")
    LOG_PATH: str = Field(default="/opt/logs", description="Путь к логам")
    PATCH_OUTPUT_PATH: str = Field(default="/opt/patches", description="Путь для выходных патчей")
    PYPI_MIRROR_PATH: str = Field(
        default="./packages",
        description="Глобальный путь к локальному репозиторию"
    )
    
    # Wrapper configuration
    BANDERSNATCH_WRAPPER_HOST: str = Field(
        default="bandersnatch",
        description="Хост wrapper HTTP API"
    )
    BANDERSNATCH_WRAPPER_PORT: int = Field(
        default=8080,
        ge=1,
        le=65535,
        description="Порт wrapper HTTP API"
    )
    BANDERSNATCH_WRAPPER_TIMEOUT: int = Field(
        default=30,
        ge=1,
        le=300,
        description="Таймаут wrapper запросов (сек)"
    )
    
    # Mode
    BANDERSNATCH_MODE: str = Field(
        default="wrapper",
        description="Режим управления: 'wrapper' (HTTP API) или 'docker' (прямое Docker API)"
    )
    
    @field_validator("BANDERSNATCH_MODE")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        """Валидация режима bandersnatch"""
        if v not in ("wrapper", "docker"):
            raise ValueError("BANDERSNATCH_MODE должен быть 'wrapper' или 'docker'")
        return v


class LoggingSettings(BaseSettings):
    """Настройки логирования"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    LOG_LEVEL: str = Field(default="INFO", description="Уровень логирования")
    LOG_FORMAT: str = Field(default="json", description="Формат логов")
    
    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Валидация уровня логирования"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"LOG_LEVEL должен быть одним из: {valid_levels}")
        return v.upper()
    
    @field_validator("LOG_FORMAT")
    @classmethod
    def validate_log_format(cls, v: str) -> str:
        """Валидация формата логов"""
        valid_formats = ["json", "text"]
        if v.lower() not in valid_formats:
            raise ValueError(f"LOG_FORMAT должен быть одним из: {valid_formats}")
        return v.lower()


class ServerSettings(BaseSettings):
    """Настройки сервера"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Игнорировать неизвестные переменные окружения
    )
    
    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"],
        description="Разрешенные CORS origin"
    )
    
    # Rate limiting
    RATE_LIMIT_PER_SECOND: int = Field(default=10, description="Лимит запросов в секунду")
    
    @field_validator("RATE_LIMIT_PER_SECOND")
    @classmethod
    def validate_rate_limit(cls, v: int) -> int:
        """Валидация rate limit"""
        if v < 1 or v > 1000:
            raise ValueError("RATE_LIMIT_PER_SECOND должен быть от 1 до 1000")
        return v


class Settings:
    """
    Единый класс настроек приложения.
    
    Агрегирует все категории настроек в одном месте для удобного доступа.
    """
    
    def __init__(self):
        """Инициализация всех категорий настроек"""
        self._app = ApplicationSettings()
        self._security = SecuritySettings()
        self._database = DatabaseSettings()
        self._redis = RedisSettings()
        self._bandersnatch = BandersnatchSettings()
        self._logging = LoggingSettings()
        self._server = ServerSettings()
    
    # Application settings
    @property
    def APP_NAME(self) -> str:
        return self._app.APP_NAME
    
    @property
    def APP_VERSION(self) -> str:
        return self._app.APP_VERSION
    
    @property
    def DEBUG(self) -> bool:
        return self._app.DEBUG
    
    @property
    def API_PREFIX(self) -> str:
        return self._app.API_PREFIX
    
    # Security settings
    @property
    def SECRET_KEY(self) -> str:
        return self._security.SECRET_KEY
    
    @property
    def ALGORITHM(self) -> str:
        return self._security.ALGORITHM
    
    @property
    def ACCESS_TOKEN_EXPIRE_MINUTES(self) -> int:
        return self._security.ACCESS_TOKEN_EXPIRE_MINUTES
    
    @property
    def REFRESH_TOKEN_EXPIRE_DAYS(self) -> int:
        return self._security.REFRESH_TOKEN_EXPIRE_DAYS
    
    # Database settings
    @property
    def DATABASE_URL(self) -> str:
        return self._database.DATABASE_URL
    
    # Redis settings
    @property
    def REDIS_URL(self) -> str:
        return self._redis.REDIS_URL
    
    @property
    def CELERY_BROKER_URL(self) -> str:
        return self._redis.CELERY_BROKER_URL
    
    @property
    def CELERY_RESULT_BACKEND(self) -> str:
        return self._redis.CELERY_RESULT_BACKEND
    
    # Bandersnatch settings
    @property
    def BANDERSNATCH_CONFIG_PATH(self) -> str:
        return self._bandersnatch.BANDERSNATCH_CONFIG_PATH
    
    @property
    def MIRROR_PATH(self) -> str:
        return self._bandersnatch.MIRROR_PATH
    
    @property
    def LOG_PATH(self) -> str:
        return self._bandersnatch.LOG_PATH
    
    @property
    def PATCH_OUTPUT_PATH(self) -> str:
        return self._bandersnatch.PATCH_OUTPUT_PATH
    
    @property
    def PYPI_MIRROR_PATH(self) -> str:
        return self._bandersnatch.PYPI_MIRROR_PATH
    
    @property
    def BANDERSNATCH_WRAPPER_HOST(self) -> str:
        return self._bandersnatch.BANDERSNATCH_WRAPPER_HOST
    
    @property
    def BANDERSNATCH_WRAPPER_PORT(self) -> int:
        return self._bandersnatch.BANDERSNATCH_WRAPPER_PORT
    
    @property
    def BANDERSNATCH_WRAPPER_TIMEOUT(self) -> int:
        return self._bandersnatch.BANDERSNATCH_WRAPPER_TIMEOUT
    
    @property
    def BANDERSNATCH_MODE(self) -> str:
        return self._bandersnatch.BANDERSNATCH_MODE
    
    # Logging settings
    @property
    def LOG_LEVEL(self) -> str:
        return self._logging.LOG_LEVEL
    
    @property
    def LOG_FORMAT(self) -> str:
        return self._logging.LOG_FORMAT
    
    # Server settings
    @property
    def CORS_ORIGINS(self) -> List[str]:
        return self._server.CORS_ORIGINS
    
    @property
    def RATE_LIMIT_PER_SECOND(self) -> int:
        return self._server.RATE_LIMIT_PER_SECOND
    
    def get_bandersnatch_wrapper_url(self) -> str:
        """Получить полный URL wrapper HTTP API"""
        return f"http://{self.BANDERSNATCH_WRAPPER_HOST}:{self.BANDERSNATCH_WRAPPER_PORT}"


@lru_cache()
def get_settings() -> Settings:
    """
    Получить настройки приложения (singleton через lru_cache).
    
    Returns:
        Settings: Экземпляр настроек приложения
    """
    return Settings()


settings = get_settings()
