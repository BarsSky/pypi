"""
Схемы аутентификации и авторизации.

Предоставляет Pydantic модели для валидации запросов
и ответов, связанных с аутентификацией.
"""
from pydantic import BaseModel, Field, ConfigDict


class LoginRequest(BaseModel):
    """
    Запрос на вход пользователя.
    
    Attributes:
        username: Имя пользователя (1-50 символов)
        password: Пароль (8-100 символов)
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "username": "admin",
                "password": "SecureP@ssw0rd123"
            }
        }
    )
    
    username: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Имя пользователя",
        examples=["admin"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=100,
        description="Пароль (минимум 8 символов)",
        examples=["SecureP@ssw0rd123"],
    )


class RefreshTokenRequest(BaseModel):
    """
    Запрос на обновление access токена.
    
    Attributes:
        refresh_token: Refresh token для получения нового access токена
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
            }
        }
    )
    
    refresh_token: str = Field(
        ...,
        description="Refresh token",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )
