"""
Подключение к базе данных
"""
import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import select
from typing import AsyncGenerator

from app.config import settings
from app.utils.security import hash_password


# Создание асинхного движка
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Фабрика сессий
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Базовый класс для моделей"""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Зависимость для получения сессии БД"""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Инициализация базы данных с созданием пользователя по умолчанию"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Создание пользователя admin по умолчанию
    async with async_session_maker() as session:
        from app.models.user import User
        
        # Проверка существования пользователя admin
        result = await session.execute(select(User).where(User.username == 'admin'))
        admin_user = result.scalar_one_or_none()
        
        if admin_user is None:
            # Создание пользователя admin
            admin_user = User(
                id=uuid.UUID('00000000-0000-0000-0000-000000000001'),
                username='admin',
                password_hash=hash_password('admin123'),
                role='admin',
                is_active=True,
                created_at=datetime.utcnow(),
            )
            session.add(admin_user)
            try:
                await session.commit()
                print("✅ Пользователь admin создан по умолчанию (логин: admin, пароль: admin123)")
            except Exception as e:
                # Если пользователь уже был создан в другом процессе
                print(f"ℹ️ Пользователь admin уже существует: {e}")
        else:
            print("✅ Пользователь admin уже существует")
