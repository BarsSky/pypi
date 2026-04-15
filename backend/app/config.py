"""
Конфигурация приложения
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения"""
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)
    
    # Application
    APP_NAME: str = "Bandersnatch Web Service"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api"
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Database
    DATABASE_URL: str = "postgresql://bandersnatch:password@localhost:5432/bandersnatch"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # Bandersnatch
    BANDERSNATCH_CONFIG_PATH: str = "/opt/bandersnatch/bandersnatch.conf"
    MIRROR_PATH: str = "/opt/packages"
    LOG_PATH: str = "/opt/logs"
    PATCH_OUTPUT_PATH: str = "/opt/patches"
    
    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # Rate limiting
    RATE_LIMIT_PER_SECOND: int = 10
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"


@lru_cache()
def get_settings() -> Settings:
    """Получить настройки приложения"""
    return Settings()


settings = get_settings()
