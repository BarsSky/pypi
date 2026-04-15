"""
Основное приложение FastAPI
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.middleware.logging import setup_logging
from app.database import init_db
from app.routers import auth, users, config, sync, packages, patches, system


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    # Startup
    setup_logging()
    
    # Инициализация БД
    await init_db()
    
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Веб-сервис для управления зеркалом Python-пакетов на базе bandersnatch",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Регистрация роутеров
app.include_router(auth.router, prefix=f"{settings.API_PREFIX}/auth", tags=["Authentication"])
app.include_router(users.router, prefix=f"{settings.API_PREFIX}/users", tags=["Users"])
app.include_router(config.router, prefix=f"{settings.API_PREFIX}/config", tags=["Configuration"])
app.include_router(sync.router, prefix=f"{settings.API_PREFIX}/sync", tags=["Synchronization"])
app.include_router(packages.router, prefix=f"{settings.API_PREFIX}/packages", tags=["Packages"])
app.include_router(patches.router, prefix=f"{settings.API_PREFIX}/patches", tags=["Patches"])
app.include_router(system.router, prefix=f"{settings.API_PREFIX}/system", tags=["System"])


@app.get("/")
async def root():
    """Корневой endpoint"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}
