"""
Модуль подключения к базе данных.

Предоставляет:
- Асинхронный движок SQLAlchemy
- Фабрику сессий
- Зависимость для получения сессии БД
- Функцию инициализации БД

Принципы:
- Single Responsibility: каждая функция отвечает за одну задачу
- Dependency Injection: get_db() как зависимость для FastAPI
- Error Handling: логирование и откат транзакций при ошибках
"""
import asyncio
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

import structlog

from app.config import settings
from app.utils.security import hash_password

logger = structlog.get_logger(__name__)


class DatabaseConnection:
    """
    Класс для управления подключением к базе данных.
    
    Инкапсулирует создание движка и фабрики сессий,
    предоставляя чистый интерфейс для работы с БД.
    """
    
    def __init__(self, database_url: str, echo: bool = False):
        """
        Инициализация подключения к БД.
        
        Args:
            database_url: URL подключения к базе данных
            echo: Логировать ли SQL-запросы (для отладки)
        """
        self.database_url = database_url
        self.echo = echo
        self._engine = None
        self._session_maker = None
        
        self._create_engine()
    
    def _create_engine(self) -> None:
        """Создание асинхронного движка SQLAlchemy"""
        logger.info(
            "Creating database engine",
            database_url=self._mask_url(self.database_url),
            echo=self.echo,
            pool_size=10,
            max_overflow=20,
        )
        
        try:
            self._engine = create_async_engine(
                self.database_url,
                echo=self.echo,
                pool_pre_ping=True,  # Проверка соединения перед использованием
                pool_size=10,
                max_overflow=20,
            )
            logger.info("Database engine created successfully")
        except Exception as e:
            logger.error("Failed to create database engine", error=str(e), exc_info=True)
            raise
    
    @staticmethod
    def _mask_url(url: str) -> str:
        """Маскировка чувствительных данных в URL"""
        if not url:
            return None
        # Показываем первые 30 символов для идентификации
        return url[:30] + "..." if len(url) > 30 else url
    
    @property
    def engine(self):
        """Получение движка"""
        return self._engine
    
    @property
    def session_maker(self):
        """Получение фабрики сессий"""
        if self._session_maker is None:
            self._session_maker = async_sessionmaker(
                self._engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autocommit=False,
                autoflush=False,
            )
        return self._session_maker
    
    async def close(self) -> None:
        """Закрытие подключения к БД"""
        if self._engine:
            await self._engine.dispose()
            logger.info("Database engine disposed")


# Глобальный экземпляр подключения
db_connection = DatabaseConnection(
    database_url=settings.DATABASE_URL,
    echo=settings.DEBUG,
)

engine = db_connection.engine
async_session_maker = db_connection.session_maker


class Base(DeclarativeBase):
    """
    Базовый класс для моделей SQLAlchemy.
    
    Пример использования:
        class User(Base):
            __tablename__ = "users"
            id = Column(Integer, primary_key=True)
    """
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Зависимость FastAPI для получения сессии БД.
    
    Используется в роутерах через Depends(get_db).
    Автоматически commit'ит транзакцию при успехе,
    делает rollback при ошибке и закрывает сессию.
    
    Yields:
        AsyncSession: Асинхронная сессия SQLAlchemy
    
    Example:
        @router.get("/users")
        async def get_users(db: AsyncSession = Depends(get_db)):
            ...
    """
    session_id = id(asyncio.current_task()) if asyncio.current_task() else "unknown"
    logger.debug("Database session requested", session_id=session_id)
    
    async with async_session_maker() as session:
        try:
            logger.debug("Database session opened", session_id=session_id)
            yield session
            logger.debug("Committing database transaction", session_id=session_id)
            await session.commit()
            logger.debug("Database transaction committed", session_id=session_id)
        except Exception as e:
            logger.error(
                "Database transaction failed, rolling back",
                session_id=session_id,
                error=str(e),
                exc_info=True,
            )
            await session.rollback()
            raise
        finally:
            logger.debug("Closing database session", session_id=session_id)
            await session.close()


async def init_db() -> None:
    """
    Инициализация базы данных.
    
    Создает все таблицы и пользователя admin по умолчанию,
    если он еще не существует.
    
    Warning:
        Создает пользователя admin/admin123 по умолчанию.
        Необходимо сменить пароль в production!
    """
    logger.info("Database initialization started")
    
    # Создание таблиц
    try:
        async with engine.begin() as conn:
            logger.debug("Creating database tables")
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables created successfully")
    except Exception as e:
        logger.error("Failed to create database tables", error=str(e), exc_info=True)
        raise
    
    # Создание пользователя admin по умолчанию
    logger.info("Checking for default admin user")
    async with async_session_maker() as session:
        from app.models.user import User
        
        try:
            result = await session.execute(
                select(User).where(User.username == "admin")
            )
            admin_user = result.scalar_one_or_none()
            
            if admin_user is None:
                logger.info("Admin user not found, creating default admin user")
                
                admin_user = User(
                    id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
                    username="admin",
                    password_hash=hash_password("admin123"),
                    role="admin",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                )
                session.add(admin_user)
                
                try:
                    await session.commit()
                    logger.warning(
                        "DEFAULT_ADMIN_USER_CREATED",
                        username="admin",
                        password="admin123",
                        message="Please change the default password immediately!",
                    )
                except Exception:
                    # Если пользователь уже был создан в другом процессе
                    logger.info("Admin user already exists (concurrent creation)")
            else:
                logger.info("Admin user already exists", user_id=admin_user.id)
                
        except Exception as e:
            logger.error("Failed to check/create admin user", error=str(e), exc_info=True)
            raise
    
    logger.info("Database initialization completed")
