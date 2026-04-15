"""
Схемы пользователя
"""
import uuid
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class UserBase(BaseModel):
    """Базовая схема пользователя"""
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    role: str = Field(default="user", pattern=r"^(admin|user|readonly)$")


class UserCreate(UserBase):
    """Схема создания пользователя"""
    password: str = Field(..., min_length=8, max_length=100)


class UserUpdate(BaseModel):
    """Схема обновления пользователя"""
    username: str | None = Field(None, min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    role: str | None = Field(None, pattern=r"^(admin|user|readonly)$")
    is_active: bool | None = None
    password: str | None = Field(None, min_length=8, max_length=100)


class UserResponse(BaseModel):
    """Схема ответа пользователя"""
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID
    username: str
    role: str
    is_active: bool
    created_at: datetime
    last_login: datetime | None


class UserInDB(UserResponse):
    """Схема пользователя в БД"""
    password_hash: str


class Token(BaseModel):
    """Схема токена доступа"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefresh(BaseModel):
    """Схема обновления токена"""
    access_token: str
    token_type: str = "bearer"
