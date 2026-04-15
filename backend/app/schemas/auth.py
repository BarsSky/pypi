"""
Схемы аутентификации
"""
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Запрос на вход"""
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=100)


class RefreshTokenRequest(BaseModel):
    """Запрос на обновление токена"""
    refresh_token: str
