"""
Конфигурация и фикстуры для тестов.
"""
import asyncio
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.user import User
from app.utils.security import hash_password


# Тестовая конфигурация
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"
TEST_SECRET_KEY = "test-secret-key-for-testing-only-12345678"


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Создание event loop для асинхронных тестов"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """Создание тестового движка SQLAlchemy"""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session_maker(test_engine) -> AsyncGenerator[async_sessionmaker, None]:
    """Создание фабрики сессий для тестов"""
    session_maker = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    yield session_maker


@pytest_asyncio.fixture(scope="function")
async def db_session(test_session_maker) -> AsyncGenerator[AsyncSession, None]:
    """Создание тестовой сессии БД"""
    async with test_session_maker() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture(scope="function")
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    """Создание тестового HTTP клиента"""
    async def override_get_db():
        yield db_session
    
    app.dependency_overrides[get_db] = override_get_db
    
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    
    app.dependency_overrides.clear()


@pytest.fixture
def test_user_data() -> dict:
    """Данные тестового пользователя"""
    return {
        "id": uuid.UUID("00000000-0000-0000-0000-000000000001"),
        "username": "testuser",
        "password": "TestP@ssw0rd123",
        "password_hash": None,  # Будет установлено в fixture
        "role": "user",
        "is_active": True,
    }


@pytest_asyncio.fixture
async def test_user(db_session, test_user_data) -> User:
    """Создание тестового пользователя в БД"""
    test_user_data["password_hash"] = hash_password(test_user_data["password"])
    
    user = User(
        id=test_user_data["id"],
        username=test_user_data["username"],
        password_hash=test_user_data["password_hash"],
        role=test_user_data["role"],
        is_active=test_user_data["is_active"],
        created_at=datetime.now(timezone.utc),
    )
    
    db_session.add(user)
    await db_session.commit()
    
    return user


@pytest_asyncio.fixture
async def admin_user(db_session) -> User:
    """Создание тестового администратора"""
    user = User(
        id=uuid.UUID("00000000-0000-0000-0000-000000000002"),
        username="admin",
        password_hash=hash_password("AdminP@ssw0rd123"),
        role="admin",
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    
    db_session.add(user)
    await db_session.commit()
    
    return user


@pytest.fixture
def auth_headers(test_user_data) -> dict:
    """Заголовки авторизации (требуют valid token)"""
    # Будет переопределено в тестах с реальными токенами
    return {"Authorization": "Bearer test-token"}
