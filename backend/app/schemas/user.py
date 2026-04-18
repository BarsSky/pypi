"""
Схемы пользователей.

Предоставляет Pydantic модели для валидации данных пользователей.
"""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator


class UserBase(BaseModel):
    """Базовая схема пользователя"""
    
    username: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Имя пользователя",
        examples=["admin"],
    )
    role: str = Field(
        default="user",
        min_length=1,
        max_length=20,
        description="Роль пользователя",
        examples=["user", "admin"],
    )
    is_active: bool = Field(
        default=True,
        description="Активен ли пользователь",
    )
    
    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        """Валидация имени пользователя"""
        if not v.strip():
            raise ValueError("Имя пользователя не может быть пустым")
        return v.strip()


class UserCreate(UserBase):
    """Схема для создания пользователя"""
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "username": "newuser",
                "password": "SecureP@ssw0rd123",
                "role": "user",
                "is_active": True,
            }
        }
    )
    
    password: str = Field(
        ...,
        min_length=8,
        max_length=100,
        description="Пароль (минимум 8 символов)",
        examples=["SecureP@ssw0rd123"],
    )


class UserUpdate(BaseModel):
    """Схема для обновления пользователя"""
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "username": "updateduser",
                "role": "admin",
                "is_active": True,
            }
        }
    )
    
    username: Optional[str] = Field(
        None,
        min_length=1,
        max_length=50,
        description="Новое имя пользователя",
    )
    password: Optional[str] = Field(
        None,
        min_length=8,
        max_length=100,
        description="Новый пароль",
    )
    role: Optional[str] = Field(
        None,
        min_length=1,
        max_length=20,
        description="Новая роль",
    )
    is_active: Optional[bool] = Field(
        None,
        description="Статус активности",
    )
    
    @field_validator("username")
    @classmethod
    def validate_username(cls, v: Optional[str]) -> Optional[str]:
        """Валидация имени пользователя"""
        if v is not None and not v.strip():
            raise ValueError("Имя пользователя не может быть пустым")
        return v.strip() if v else v


class UserResponse(UserBase):
    """Схема ответа с данными пользователя"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="ID пользователя",
    )
    created_at: datetime = Field(
        ...,
        description="Дата создания",
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Дата последнего обновления",
    )
    last_login: Optional[datetime] = Field(
        None,
        description="Дата последнего входа",
    )


class Token(BaseModel):
    """Схема токенов аутентификации"""
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c",
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c",
            }
        }
    )
    
    access_token: str = Field(
        ...,
        description="Access token для авторизации запросов",
    )
    refresh_token: str = Field(
        ...,
        description="Refresh token для получения нового access токена",
    )
    token_type: str = Field(
        default="bearer",
        description="Тип токена",
    )


class TokenRefresh(BaseModel):
    """Схема ответа при обновлении токена"""
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
            }
        }
    )
    
    access_token: str = Field(
        ...,
        description="Новый access token",
    )
    token_type: str = Field(
        default="bearer",
        description="Тип токена",
    )
