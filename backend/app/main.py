"""
Основное приложение FastAPI
"""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from app.config import settings
from app.middleware.logging import setup_logging
from app.database import init_db
from app.routers import auth, users, config, sync, packages, patches, system, docker
from app.services.docker_service import docker_service
from app.exceptions import register_exception_handlers

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    # Startup
    setup_logging()
    logger.info("=== Application startup initiated ===",
                app_name=settings.APP_NAME,
                version=settings.APP_VERSION,
                debug=settings.DEBUG)
    
    # Логирование конфигурации
    logger.debug("Application configuration",
                 api_prefix=settings.API_PREFIX,
                 database_url=settings.DATABASE_URL[:20] + "..." if settings.DATABASE_URL else None,
                 bandersnatch_mode=settings.BANDERSNATCH_MODE,
                 cors_origins=settings.CORS_ORIGINS)
    
    # Инициализация БД
    logger.info("Initializing database", url=settings.DATABASE_URL[:30] + "...")
    try:
        await init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error("Database initialization failed", error=str(e), exc_info=True)
        raise
    
    # Автозапуск контейнера bandersnatch
    logger.info("=== Initiating bandersnatch container auto-start ===")
    logger.info("Docker service status",
                initialized=docker_service._initialized,
                available=docker_service.is_available,
                mode=getattr(docker_service, '_mode', 'unknown'))
    
    # Обработка asyncio.create_task с proper exception handling
    async def auto_start_with_error_handling():
        """Wrapper для автозапуска с обработкой исключений"""
        task_id = id(asyncio.current_task())
        logger.info("Auto-start task started", task_id=task_id)
        try:
            result = await docker_service.auto_start()
            logger.info("Auto-start completed", task_id=task_id, result=result)
        except Exception as e:
            logger.error("Auto-start task failed", task_id=task_id, error=str(e), exc_info=True)
            raise  # Re-raise to prevent silent failures
    
    try:
        # Неблокирующий автозапуск - задача будет выполнена асинхронно
        logger.info("Creating auto-start background task")
        auto_start_task = asyncio.create_task(auto_start_with_error_handling(), name="bandersnatch-auto-start")
        logger.info("Auto-start task created successfully", task_id=id(auto_start_task), task_name=auto_start_task.get_name())
    except Exception as e:
        logger.error("Auto-start task creation failed", error=str(e), exc_info=True)
    
    yield
    
    # Shutdown
    logger.info("=== Application shutdown initiated ===")
    # Cancel background tasks if any
    try:
        if 'auto_start_task' in locals():
                    logger.info("Cancelling auto-start task if still running")
                    auto_start_task.cancel()
    except Exception as e:
        logger.warning("Error during shutdown cleanup", error=str(e))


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

# Регистрация обработчиков исключений
register_exception_handlers(app)

# Регистрация роутеров
app.include_router(auth.router, prefix=f"{settings.API_PREFIX}/auth", tags=["Authentication"])
app.include_router(users.router, prefix=f"{settings.API_PREFIX}/users", tags=["Users"])
app.include_router(config.router, prefix=f"{settings.API_PREFIX}/config", tags=["Configuration"])
app.include_router(sync.router, prefix=f"{settings.API_PREFIX}/sync", tags=["Synchronization"])
app.include_router(packages.router, prefix=f"{settings.API_PREFIX}/packages", tags=["Packages"])
app.include_router(patches.router, prefix=f"{settings.API_PREFIX}/patches", tags=["Patches"])
app.include_router(system.router, prefix=f"{settings.API_PREFIX}/system", tags=["System"])
app.include_router(docker.router, prefix=f"{settings.API_PREFIX}/docker", tags=["Docker Management"])


@app.get("/")
async def root():
    """Корневой endpoint"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "docker_available": docker_service.is_available,
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    from app.services.container_manager import container_manager
    
    # Получаем статус через async метод в wrapper режиме
    container_status = None
    if settings.BANDERSNATCH_MODE == "wrapper":
        container_status = await container_manager.get_status_async()
    else:
        container_status = docker_service.get_status()
    
    return {
        "status": "healthy",
        "docker": {
            "available": docker_service.is_available,
            "container_status": container_status.status if container_status else None,
        },
    }
