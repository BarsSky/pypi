"""
Тесты для утилит безопасности.

Проверяют функции хеширования паролей, создания и верификации JWT токенов.
"""
import pytest
from datetime import datetime, timezone, timedelta
from jose import jwt

from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token,
    generate_password,
    TOKEN_TYPE_ACCESS,
    TOKEN_TYPE_REFRESH,
)
from app.config import settings


class TestPasswordHashing:
    """Тесты для функций хеширования паролей"""
    
    def test_hash_password_returns_string(self):
        """hash_password возвращает строку"""
        result = hash_password("TestPassword123")
        assert isinstance(result, str)
    
    def test_hash_password_different_salts(self):
        """Каждый вызов hash_password создает уникальный хеш"""
        password = "SamePassword123"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2  # Разные соли
    
    def test_hash_password_bcrypt_format(self):
        """Хеш имеет формат bcrypt (начинается с $2b$)"""
        result = hash_password("TestPassword123")
        assert result.startswith("$2")  # $2a$, $2b$, или $2c$
    
    def test_hash_password_length(self):
        """Длина хеша соответствует bcrypt (60 символов)"""
        result = hash_password("TestPassword123")
        assert len(result) == 60


class TestPasswordVerification:
    """Тесты для проверки паролей"""
    
    def test_verify_password_correct(self):
        """verify_password возвращает True для правильного пароля"""
        password = "CorrectPassword123"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True
    
    def test_verify_password_incorrect(self):
        """verify_password возвращает False для неправильного пароля"""
        password = "Password123"
        wrong_password = "WrongPassword456"
        hashed = hash_password(password)
        assert verify_password(wrong_password, hashed) is False
    
    def test_verify_password_empty_string(self):
        """verify_password работает с пустой строкой"""
        password = "Password123"
        hashed = hash_password(password)
        assert verify_password("", hashed) is False
    
    def test_verify_password_unicode(self):
        """verify_password работает с Unicode символами"""
        password = "Пароль123!@#"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True
    
    def test_verify_password_special_characters(self):
        """verify_password работает со спецсимволами"""
        password = "P@$$w0rd!#$%^&*"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True
    
    def test_verify_password_invalid_hash(self):
        """verify_password возвращает False для невалидного хеша"""
        result = verify_password("password", "invalid_hash_format")
        assert result is False


class TestAccessToken:
    """Тесты для access токенов"""
    
    def test_create_access_token_returns_string(self):
        """create_access_token возвращает строку"""
        token = create_access_token({"sub": "test-user-id"})
        assert isinstance(token, str)
    
    def test_create_access_token_jwt_format(self):
        """Токен имеет формат JWT (три части base64)"""
        token = create_access_token({"sub": "test-user-id"})
        parts = token.split(".")
        assert len(parts) == 3
    
    def test_create_access_token_contains_type(self):
        """Токен содержит claim type=access"""
        token = create_access_token({"sub": "test-user-id"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert payload["type"] == TOKEN_TYPE_ACCESS
    
    def test_create_access_token_contains_expiration(self):
        """Токен содержит claim exp"""
        token = create_access_token({"sub": "test-user-id"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert "exp" in payload
    
    def test_create_access_token_contains_iat(self):
        """Токен содержит claim iat (issued at)"""
        token = create_access_token({"sub": "test-user-id"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert "iat" in payload
    
    def test_create_access_token_custom_expires_delta(self):
        """Токен с custom expires_delta имеет правильное время истечения"""
        custom_delta = timedelta(hours=2)
        token = create_access_token({"sub": "test-user-id"}, expires_delta=custom_delta)
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        
        expected_exp = int((datetime.now(timezone.utc) + custom_delta).timestamp())
        assert abs(payload["exp"] - expected_exp) < 5  # 5 секунд погрешность
    
    def test_create_access_token_contains_data(self):
        """Токен содержит переданные данные"""
        data = {"sub": "user-123", "username": "testuser", "role": "admin"}
        token = create_access_token(data)
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        
        assert payload["sub"] == data["sub"]
        assert payload["username"] == data["username"]
        assert payload["role"] == data["role"]
    
    def test_verify_access_token_success(self):
        """verify_token успешно проверяет валидный access токен"""
        token = create_access_token({"sub": "test-user-id"})
        payload = verify_token(token, token_type=TOKEN_TYPE_ACCESS)
        
        assert payload is not None
        assert payload["sub"] == "test-user-id"
    
    def test_verify_access_token_wrong_type(self):
        """verify_token возвращает None при неправильном типе"""
        token = create_access_token({"sub": "test-user-id"})
        payload = verify_token(token, token_type=TOKEN_TYPE_REFRESH)
        
        assert payload is None
    
    def test_verify_access_token_expired(self):
        """verify_token возвращает None для истекшего токена"""
        expired_delta = timedelta(minutes=-1)
        token = create_access_token({"sub": "test-user-id"}, expires_delta=expired_delta)
        payload = verify_token(token, token_type=TOKEN_TYPE_ACCESS)
        
        assert payload is None
    
    def test_verify_access_token_invalid(self):
        """verify_token возвращает None для невалидного токена"""
        payload = verify_token("invalid.token.here", token_type=TOKEN_TYPE_ACCESS)
        assert payload is None


class TestRefreshToken:
    """Тесты для refresh токенов"""
    
    def test_create_refresh_token_returns_string(self):
        """create_refresh_token возвращает строку"""
        token = create_refresh_token({"sub": "test-user-id"})
        assert isinstance(token, str)
    
    def test_create_refresh_token_contains_type(self):
        """Токен содержит claim type=refresh"""
        token = create_refresh_token({"sub": "test-user-id"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert payload["type"] == TOKEN_TYPE_REFRESH
    
    def test_create_refresh_token_longer_expiration(self):
        """Refresh токен имеет большее время жизни чем access"""
        access_token = create_access_token({"sub": "test-user-id"})
        refresh_token = create_refresh_token({"sub": "test-user-id"})
        
        access_payload = jwt.decode(access_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        refresh_payload = jwt.decode(refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        
        assert refresh_payload["exp"] > access_payload["exp"]
    
    def test_verify_refresh_token_success(self):
        """verify_token успешно проверяет валидный refresh токен"""
        token = create_refresh_token({"sub": "test-user-id"})
        payload = verify_token(token, token_type=TOKEN_TYPE_REFRESH)
        
        assert payload is not None
        assert payload["sub"] == "test-user-id"
    
    def test_verify_refresh_token_wrong_type(self):
        """verify_token возвращает None при неправильном типе"""
        token = create_refresh_token({"sub": "test-user-id"})
        payload = verify_token(token, token_type=TOKEN_TYPE_ACCESS)
        
        assert payload is None


class TestGeneratePassword:
    """Тесты для генерации паролей"""
    
    def test_generate_password_returns_string(self):
        """generate_password возвращает строку"""
        password = generate_password()
        assert isinstance(password, str)
    
    def test_generate_password_default_length(self):
        """Пароль по умолчанию имеет длину 16"""
        password = generate_password()
        assert len(password) == 16
    
    def test_generate_password_custom_length(self):
        """Пароль с custom длиной имеет правильную длину"""
        password = generate_password(32)
        assert len(password) == 32
    
    def test_generate_password_minimum_length(self):
        """Минимальная длина пароля - 8 символов"""
        with pytest.raises(ValueError, match="Минимальная длина пароля"):
            generate_password(length=4)
    
    def test_generate_password_contains_lowercase(self):
        """Пароль содержит буквы в нижнем регистре"""
        password = generate_password(16)
        assert any(c.islower() for c in password)
    
    def test_generate_password_contains_uppercase(self):
        """Пароль содержит буквы в верхнем регистре"""
        password = generate_password(16)
        assert any(c.isupper() for c in password)
    
    def test_generate_password_contains_digits(self):
        """Пароль содержит цифры"""
        password = generate_password(16)
        assert any(c.isdigit() for c in password)
    
    def test_generate_password_contains_special(self):
        """Пароль содержит спецсимволы"""
        password = generate_password(16)
        special_chars = "!@#$%^&*"
        assert any(c in special_chars for c in password)
    
    def test_generate_password_unique(self):
        """Каждый вызов генерирует уникальный пароль"""
        passwords = [generate_password() for _ in range(10)]
        assert len(set(passwords)) == 10  # Все уникальны
