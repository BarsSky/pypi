"""
Тесты для конфигурации приложения.

Проверяют валидацию настроек и корректность конфигурации.
"""
import pytest
import warnings

from app.config import (
    Settings,
    ApplicationSettings,
    SecuritySettings,
    DatabaseSettings,
    RedisSettings,
    BandersnatchSettings,
    LoggingSettings,
    ServerSettings,
    get_settings,
)


class TestApplicationSettings:
    """Тесты для настроек приложения"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = ApplicationSettings()
        
        assert settings.APP_NAME == "Bandersnatch Web Service"
        assert settings.APP_VERSION == "1.0.0"
        assert settings.DEBUG is False
        assert settings.API_PREFIX == "/api"
    
    def test_api_prefix_validation(self):
        """API_PREFIX должен начинаться с '/'"""
        with pytest.raises(ValueError) as exc_info:
            ApplicationSettings(API_PREFIX="api")
        
        assert "должен начинаться с '/'" in str(exc_info.value)
    
    def test_api_prefix_trailing_slash_removed(self):
        """API_PREFIX удаляет завершающий слеш"""
        settings = ApplicationSettings(API_PREFIX="/api/")
        assert settings.API_PREFIX == "/api"


class TestSecuritySettings:
    """Тесты для настроек безопасности"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = SecuritySettings()
        
        assert settings.ALGORITHM == "HS256"
        assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 15
        assert settings.REFRESH_TOKEN_EXPIRE_DAYS == 7
    
    def test_secret_key_default_warning(self):
        """Предупреждение при использовании секретного ключа по умолчанию"""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            settings = SecuritySettings()
            
            assert len(w) >= 1
            assert "секретный ключ по умолчанию" in str(w[0].message).lower()
    
    def test_secret_key_short_warning(self):
        """Предупреждение при коротком секретном ключе"""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            settings = SecuritySettings(SECRET_KEY="short")
            
            assert len(w) >= 1
            "слишком короткий" in str(w[0].message).lower()
    
    def test_access_token_expire_validation(self):
        """Валидация ACCESS_TOKEN_EXPIRE_MINUTES"""
        # Слишком маленькое значение
        with pytest.raises(ValueError):
            SecuritySettings(ACCESS_TOKEN_EXPIRE_MINUTES=0)
        
        # Слишком большое значение
        with pytest.raises(ValueError):
            SecuritySettings(ACCESS_TOKEN_EXPIRE_MINUTES=1441)
        
        # Валидные значения
        settings1 = SecuritySettings(ACCESS_TOKEN_EXPIRE_MINUTES=1)
        assert settings1.ACCESS_TOKEN_EXPIRE_MINUTES == 1
        
        settings2 = SecuritySettings(ACCESS_TOKEN_EXPIRE_MINUTES=1440)
        assert settings2.ACCESS_TOKEN_EXPIRE_MINUTES == 1440
    
    def test_refresh_token_expire_validation(self):
        """Валидация REFRESH_TOKEN_EXPIRE_DAYS"""
        # Слишком маленькое значение
        with pytest.raises(ValueError):
            SecuritySettings(REFRESH_TOKEN_EXPIRE_DAYS=0)
        
        # Слишком большое значение
        with pytest.raises(ValueError):
            SecuritySettings(REFRESH_TOKEN_EXPIRE_DAYS=366)
        
        # Валидные значения
        settings1 = SecuritySettings(REFRESH_TOKEN_EXPIRE_DAYS=1)
        assert settings1.REFRESH_TOKEN_EXPIRE_DAYS == 1
        
        settings2 = SecuritySettings(REFRESH_TOKEN_EXPIRE_DAYS=365)
        assert settings2.REFRESH_TOKEN_EXPIRE_DAYS == 365


class TestDatabaseSettings:
    """Тесты для настроек базы данных"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = DatabaseSettings()
        
        assert settings.DATABASE_URL.startswith("postgresql://")
    
    def test_database_url_validation(self):
        """DATABASE_URL должен начинаться с 'postgresql://'"""
        with pytest.raises(ValueError) as exc_info:
            DatabaseSettings(DATABASE_URL="mysql://localhost:5432/test")
        
        assert "должен начинаться с 'postgresql://'" in str(exc_info.value)
    
    def test_database_url_valid(self):
        """Валидный DATABASE_URL"""
        settings = DatabaseSettings(
            DATABASE_URL="postgresql://user:pass@localhost:5432/dbname"
        )
        assert settings.DATABASE_URL == "postgresql://user:pass@localhost:5432/dbname"


class TestRedisSettings:
    """Тесты для настроек Redis"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = RedisSettings()
        
        assert settings.REDIS_URL.startswith("redis://")
        assert settings.CELERY_BROKER_URL.startswith("redis://")
        assert settings.CELERY_RESULT_BACKEND.startswith("redis://")
    
    def test_redis_url_validation(self):
        """Redis URL должен начинаться с 'redis://'"""
        with pytest.raises(ValueError):
            RedisSettings(REDIS_URL="amqp://localhost:5672")
        
        with pytest.raises(ValueError):
            RedisSettings(CELERY_BROKER_URL="amqp://localhost:5672")
        
        with pytest.raises(ValueError):
            RedisSettings(CELERY_RESULT_BACKEND="amqp://localhost:5672")
    
    def test_redis_url_valid(self):
        """Валидный Redis URL"""
        settings = RedisSettings(
            REDIS_URL="redis://localhost:6379/0",
            CELERY_BROKER_URL="redis://localhost:6379/0",
            CELERY_RESULT_BACKEND="redis://localhost:6379/1",
        )
        assert settings.REDIS_URL == "redis://localhost:6379/0"


class TestBandersnatchSettings:
    """Тесты для настроек Bandersnatch"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = BandersnatchSettings()
        
        assert settings.BANDERSNATCH_MODE == "wrapper"
        assert settings.BANDERSNATCH_WRAPPER_PORT == 8080
        assert settings.BANDERSNATCH_WRAPPER_TIMEOUT == 30
    
    def test_mode_validation(self):
        """BANDERSNATCH_MODE должен быть 'wrapper' или 'docker'"""
        # Невалидное значение
        with pytest.raises(ValueError):
            BandersnatchSettings(BANDERSNATCH_MODE="invalid")
        
        # Валидные значения
        settings1 = BandersnatchSettings(BANDERSNATCH_MODE="wrapper")
        assert settings1.BANDERSNATCH_MODE == "wrapper"
        
        settings2 = BandersnatchSettings(BANDERSNATCH_MODE="docker")
        assert settings2.BANDERSNATCH_MODE == "docker"
    
    def test_port_validation(self):
        """BANDERSNATCH_WRAPPER_PORT должен быть в диапазоне 1-65535"""
        with pytest.raises(ValueError):
            BandersnatchSettings(BANDERSNATCH_WRAPPER_PORT=0)
        
        with pytest.raises(ValueError):
            BandersnatchSettings(BANDERSNATCH_WRAPPER_PORT=65536)
        
        settings = BandersnatchSettings(BANDERSNATCH_WRAPPER_PORT=8080)
        assert settings.BANDERSNATCH_WRAPPER_PORT == 8080
    
    def test_timeout_validation(self):
        """BANDERSNATCH_WRAPPER_TIMEOUT должен быть в диапазоне 1-300"""
        with pytest.raises(ValueError):
            BandersnatchSettings(BANDERSNATCH_WRAPPER_TIMEOUT=0)
        
        with pytest.raises(ValueError):
            BandersnatchSettings(BANDERSNATCH_WRAPPER_TIMEOUT=301)
        
        settings = BandersnatchSettings(BANDERSNATCH_WRAPPER_TIMEOUT=30)
        assert settings.BANDERSNATCH_WRAPPER_TIMEOUT == 30


class TestLoggingSettings:
    """Тесты для настроек логирования"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = LoggingSettings()
        
        assert settings.LOG_LEVEL == "INFO"
        assert settings.LOG_FORMAT == "json"
    
    def test_log_level_validation(self):
        """LOG_LEVEL должен быть валидным уровнем"""
        # Невалидное значение
        with pytest.raises(ValueError):
            LoggingSettings(LOG_LEVEL="INVALID")
        
        # Валидные значения
        for level in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
            settings = LoggingSettings(LOG_LEVEL=level)
            assert settings.LOG_LEVEL == level
    
    def test_log_level_case_insensitive(self):
        """LOG_LEVEL не чувствителен к регистру"""
        settings = LoggingSettings(LOG_LEVEL="debug")
        assert settings.LOG_LEVEL == "DEBUG"
    
    def test_log_format_validation(self):
        """LOG_FORMAT должен быть 'json' или 'text'"""
        # Невалидное значение
        with pytest.raises(ValueError):
            LoggingSettings(LOG_FORMAT="xml")
        
        # Валидные значения
        settings1 = LoggingSettings(LOG_FORMAT="json")
        assert settings1.LOG_FORMAT == "json"
        
        settings2 = LoggingSettings(LOG_FORMAT="text")
        assert settings2.LOG_FORMAT == "text"


class TestServerSettings:
    """Тесты для настроек сервера"""
    
    def test_default_values(self):
        """Значения по умолчанию"""
        settings = ServerSettings()
        
        assert settings.RATE_LIMIT_PER_SECOND == 10
        assert isinstance(settings.CORS_ORIGINS, list)
    
    def test_rate_limit_validation(self):
        """RATE_LIMIT_PER_SECOND должен быть в диапазоне 1-1000"""
        with pytest.raises(ValueError):
            ServerSettings(RATE_LIMIT_PER_SECOND=0)
        
        with pytest.raises(ValueError):
            ServerSettings(RATE_LIMIT_PER_SECOND=1001)
        
        settings = ServerSettings(RATE_LIMIT_PER_SECOND=100)
        assert settings.RATE_LIMIT_PER_SECOND == 100


class TestSettings:
    """Тесты для основного класса Settings"""
    
    def test_settings_creation(self):
        """Settings успешно создается"""
        settings = Settings()
        
        assert settings.APP_NAME == "Bandersnatch Web Service"
        assert settings.DEBUG is False
        assert settings.ALGORITHM == "HS256"
        assert settings.DATABASE_URL.startswith("postgresql://")
    
    def test_settings_singleton(self):
        """get_settings() использует lru_cache"""
        settings1 = get_settings()
        settings2 = get_settings()
        
        assert settings1 is settings2
    
    def test_get_bandersnatch_wrapper_url(self):
        """get_bandersnatch_wrapper_url() возвращает правильный URL"""
        settings = Settings()
        url = settings.get_bandersnatch_wrapper_url()
        
        assert url == f"http://{settings.BANDERSNATCH_WRAPPER_HOST}:{settings.BANDERSNATCH_WRAPPER_PORT}"
