"""
Тесты для middleware аутентификации.

Проверяют функции get_current_user, get_current_active_user, get_admin_user.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.middleware.auth import (
    get_current_user,
    get_current_active_user,
    get_admin_user,
    _mask_token,
)
from app.models.user import User


class TestMaskToken:
    """Тесты для функции маскирования токена"""
    
    def test_mask_token_long_token(self):
        """Маскирование длинного токена"""
        token = "abcdefghijklmnopqrstuvwxyz1234567890"
        masked = _mask_token(token)
        
        assert masked == "abcdefghijklmnopqrst..."
        assert len(masked) == 23
    
    def test_mask_token_short_token(self):
        """Короткий токен не маскируется"""
        token = "short"
        masked = _mask_token(token)
        
        assert masked == "short"
    
    def test_mask_token_exact_length(self):
        """Токен длиной ровно 20 символов не маскируется"""
        token = "12345678901234567890"
        masked = _mask_token(token)
        
        assert masked == token
    
    def test_mask_token_one_char_over(self):
        """Токен длиной 21 символ маскируется"""
        token = "123456789012345678901"
        masked = _mask_token(token)
        
        assert masked == "12345678901234567890..."


class TestGetCurrentUser:
    """Тесты для функции get_current_user"""
    
    @pytest.mark.asyncio
    async def test_missing_credentials(self, db_session):
        """Отсутствие заголовка авторизации"""
        credentials = None
        
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials, db_session)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Authorization header missing" in exc_info.value.detail
    
    @pytest.mark.asyncio
    async def test_invalid_token(self, db_session):
        """Невалидный токен"""
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="invalid_token",
        )
        
        with patch("app.middleware.auth.verify_token", return_value=None):
            with pytest.raises(HTTPException) as exc_info:
                await get_current_user(credentials, db_session)
            
            assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
            assert "Invalid or expired token" in exc_info.value.detail
    
    @pytest.mark.asyncio
    async def test_token_missing_sub(self, db_session):
        """Токен без claims 'sub'"""
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="valid_token",
        )
        
        with patch("app.middleware.auth.verify_token", return_value={"username": "test"}):
            with pytest.raises(HTTPException) as exc_info:
                await get_current_user(credentials, db_session)
            
            assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
            assert "Invalid token payload" in exc_info.value.detail
    
    @pytest.mark.asyncio
    async def test_user_not_found(self, db_session):
        """Пользователь не найден в БД"""
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="valid_token",
        )
        
        with patch("app.middleware.auth.verify_token", return_value={"sub": "non-existent-id"}):
            with pytest.raises(HTTPException) as exc_info:
                await get_current_user(credentials, db_session)
            
            assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
            assert "User not found" in exc_info.value.detail
    
    @pytest.mark.asyncio
    async def test_success(self, db_session, test_user):
        """Успешная аутентификация"""
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="valid_token",
        )
        
        with patch("app.middleware.auth.verify_token", return_value={
            "sub": str(test_user.id),
            "username": test_user.username,
            "role": test_user.role,
        }):
            user = await get_current_user(credentials, db_session)
            
            assert user.id == test_user.id
            assert user.username == test_user.username


class TestGetCurrentActiveUser:
    """Тесты для функции get_current_active_user"""
    
    @pytest.mark.asyncio
    async def test_active_user(self):
        """Активный пользователь проходит проверку"""
        mock_user = MagicMock(spec=User)
        mock_user.is_active = True
        mock_user.id = "test-id"
        mock_user.username = "testuser"
        
        result = await get_current_active_user(mock_user)
        
        assert result.is_active is True
    
    @pytest.mark.asyncio
    async def test_inactive_user(self):
        """Неактивный пользователь получает 403"""
        mock_user = MagicMock(spec=User)
        mock_user.is_active = False
        mock_user.id = "test-id"
        mock_user.username = "testuser"
        
        with pytest.raises(HTTPException) as exc_info:
            await get_current_active_user(mock_user)
        
        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert "Inactive user" in exc_info.value.detail


class TestGetAdminUser:
    """Тесты для функции get_admin_user"""
    
    @pytest.mark.asyncio
    async def test_admin_user(self):
        """Пользователь с ролью admin проходит проверку"""
        mock_user = MagicMock(spec=User)
        mock_user.role = "admin"
        mock_user.is_active = True
        mock_user.id = "admin-id"
        mock_user.username = "admin"
        
        result = await get_admin_user(mock_user)
        
        assert result.role == "admin"
    
    @pytest.mark.asyncio
    async def test_regular_user(self):
        """Пользователь с ролью user получает 403"""
        mock_user = MagicMock(spec=User)
        mock_user.role = "user"
        mock_user.is_active = True
        mock_user.id = "user-id"
        mock_user.username = "regularuser"
        
        with pytest.raises(HTTPException) as exc_info:
            await get_admin_user(mock_user)
        
        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert "Required role: admin" in exc_info.value.detail
    
    @pytest.mark.asyncio
    async def test_readonly_user(self):
        """Пользователь с ролью readonly получает 403"""
        mock_user = MagicMock(spec=User)
        mock_user.role = "readonly"
        mock_user.is_active = True
        mock_user.id = "readonly-id"
        mock_user.username = "readonlyuser"
        
        with pytest.raises(HTTPException) as exc_info:
            await get_admin_user(mock_user)
        
        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert "Required role: admin" in exc_info.value.detail
    
    @pytest.mark.asyncio
    async def test_unknown_role(self):
        """Пользователь с неизвестной ролью получает 403"""
        mock_user = MagicMock(spec=User)
        mock_user.role = "unknown_role"
        mock_user.is_active = True
        mock_user.id = "unknown-id"
        mock_user.username = "unknownuser"
        
        with pytest.raises(HTTPException) as exc_info:
            await get_admin_user(mock_user)
        
        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert "Required role: admin" in exc_info.value.detail
