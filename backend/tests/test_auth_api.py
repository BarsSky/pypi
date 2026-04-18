"""
Интеграционные тесты для auth API.

Проверяют endpoints аутентификации: login, refresh, logout, me.
"""
import pytest
from httpx import AsyncClient

from app.config import settings
from app.utils.security import create_access_token, create_refresh_token


class TestLoginEndpoint:
    """Тесты для POST /api/auth/login"""
    
    @pytest.mark.asyncio
    async def test_login_success(self, client, test_user, test_user_data):
        """Успешный вход"""
        response = await client.post(
            "/api/auth/login",
            json={
                "username": test_user_data["username"],
                "password": test_user_data["password"],
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
    
    @pytest.mark.asyncio
    async def test_login_invalid_username(self, client):
        """Вход с несуществующим username"""
        response = await client.post(
            "/api/auth/login",
            json={
                "username": "nonexistent",
                "password": "SomePassword123",
            },
        )
        
        assert response.status_code == 401
        assert "Incorrect username or password" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_login_invalid_password(self, client, test_user_data):
        """Вход с неправильным паролем"""
        response = await client.post(
            "/api/auth/login",
            json={
                "username": test_user_data["username"],
                "password": "WrongPassword",
            },
        )
        
        assert response.status_code == 401
        assert "Incorrect username or password" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_login_inactive_user(self, client, db_session, test_user_data):
        """Вход неактивного пользователя"""
        # Деактивируем пользователя
        test_user_data["is_active"] = False
        from app.models.user import User
        from sqlalchemy import update
        
        await db_session.execute(
            update(User)
            .where(User.username == test_user_data["username"])
            .values(is_active=False)
        )
        await db_session.commit()
        
        response = await client.post(
            "/api/auth/login",
            json={
                "username": test_user_data["username"],
                "password": test_user_data["password"],
            },
        )
        
        assert response.status_code == 403
        assert "Inactive user" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_login_empty_username(self, client, test_user_data):
        """Вход с пустым username"""
        response = await client.post(
            "/api/auth/login",
            json={
                "username": "",
                "password": test_user_data["password"],
            },
        )
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_login_short_password(self, client, test_user_data):
        """Вход с коротким паролем (меньше 8 символов)"""
        response = await client.post(
            "/api/auth/login",
            json={
                "username": test_user_data["username"],
                "password": "short",
            },
        )
        
        assert response.status_code == 422  # Validation error


class TestRefreshTokenEndpoint:
    """Тесты для POST /api/auth/refresh"""
    
    @pytest.mark.asyncio
    async def test_refresh_success(self, client, test_user):
        """Успешное обновление токена"""
        refresh_token = create_refresh_token({"sub": str(test_user.id)})
        
        response = await client.post(
            "/api/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    @pytest.mark.asyncio
    async def test_refresh_invalid_token(self, client):
        """Обновление с невалидным токеном"""
        response = await client.post(
            "/api/auth/refresh",
            json={"refresh_token": "invalid_token"},
        )
        
        assert response.status_code == 401
        assert "Invalid or expired refresh token" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_refresh_expired_token(self, client):
        """Обновление с истекшим токеном"""
        from datetime import timedelta
        expired_token = create_refresh_token(
            {"sub": "test-id"},
            expires_delta=timedelta(minutes=-1),
        )
        
        response = await client.post(
            "/api/auth/refresh",
            json={"refresh_token": expired_token},
        )
        
        assert response.status_code == 401
        assert "Invalid or expired refresh token" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_refresh_wrong_token_type(self, client, test_user):
        """Использование access токена вместо refresh"""
        access_token = create_access_token({"sub": str(test_user.id)})
        
        response = await client.post(
            "/api/auth/refresh",
            json={"refresh_token": access_token},
        )
        
        assert response.status_code == 401
        assert "Invalid or expired refresh token" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_refresh_user_not_found(self, client):
        """Обновление токена для несуществующего пользователя"""
        import uuid
        refresh_token = create_refresh_token({"sub": str(uuid.uuid4())})
        
        response = await client.post(
            "/api/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        
        assert response.status_code == 401
        assert "User not found or inactive" in response.json()["detail"]


class TestMeEndpoint:
    """Тесты для GET /api/auth/me"""
    
    @pytest.mark.asyncio
    async def test_me_success(self, client, test_user):
        """Успешное получение информации о пользователе"""
        access_token = create_access_token({
            "sub": str(test_user.id),
            "username": test_user.username,
            "role": test_user.role,
        })
        
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["username"] == test_user.username
        assert data["role"] == test_user.role
        assert "password_hash" not in data  # Пароль не возвращается
    
    @pytest.mark.asyncio
    async def test_me_no_auth(self, client):
        """Запрос без токена"""
        response = await client.get("/api/auth/me")
        
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_me_invalid_token(self, client):
        """Запрос с невалидн��м токеном"""
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        
        assert response.status_code == 401


class TestLogoutEndpoint:
    """Тесты для POST /api/auth/logout"""
    
    @pytest.mark.asyncio
    async def test_logout_success(self, client, test_user):
        """Успешный выход"""
        access_token = create_access_token({
            "sub": str(test_user.id),
            "username": test_user.username,
            "role": test_user.role,
        })
        
        response = await client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        
        assert response.status_code == 200
        assert "message" in response.json()
        assert "Logged out successfully" in response.json()["message"]
    
    @pytest.mark.asyncio
    async def test_logout_no_auth(self, client):
        """Выход без токена"""
        response = await client.post("/api/auth/logout")
        
        assert response.status_code == 401


class TestAuthHeaders:
    """Тесты для проверки заголовков авторизации"""
    
    @pytest.mark.asyncio
    async def test_bearer_scheme_required(self, client, test_user):
        """Требуется схема Bearer"""
        access_token = create_access_token({"sub": str(test_user.id)})
        
        # Попытка использовать другую схему
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Basic {access_token}"},
        )
        
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_www_authenticate_header(self, client):
        """Ответ 401 содержит WWW-Authenticate заголовок"""
        response = await client.post(
            "/api/auth/login",
            json={"username": "nonexistent", "password": "pass"},
        )
        
        assert response.status_code == 401
        assert "WWW-Authenticate" in response.headers
        assert response.headers["WWW-Authenticate"] == "Bearer"
