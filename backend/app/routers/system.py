"""
Системный роутер
"""
import psutil
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.user import User
from app.models.sync_job import SyncJob
from app.models.package import Package
from app.middleware.auth import ActiveUser, AdminUser
from app.config import settings

router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION,
    }


@router.get("/metrics")
async def get_metrics(
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Метрики системы (только admin)"""
    # Получение статистики из БД
    total_packages = await db.execute(select(func.count(Package.id)))
    total_syncs = await db.execute(select(func.count(SyncJob.id)))
    
    # Системные метрики
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(settings.MIRROR_PATH if hasattr(settings, 'MIRROR_PATH') else '/')
    
    return {
        "application": {
            "version": settings.APP_VERSION,
            "uptime": "N/A",  # TODO: добавить
        },
        "database": {
            "total_packages": total_packages.scalar(),
            "total_sync_jobs": total_syncs.scalar(),
        },
        "system": {
            "cpu_percent": cpu_percent,
            "memory_percent": memory.percent,
            "memory_available_mb": memory.available / (1024 * 1024),
            "disk_percent": disk.percent,
            "disk_free_gb": disk.free / (1024 * 1024 * 1024),
        },
    }


@router.get("/logs")
async def get_logs(
    lines: int = 100,
    current_user: User = Depends(AdminUser),
):
    """Получить логи приложения (только admin)"""
    # TODO: Реализовать чтение логов из файла
    return {
        "message": "Log retrieval is under development",
        "lines_requested": lines,
    }


@router.get("/info")
async def system_info(
    current_user: User = Depends(ActiveUser),
):
    """Информация о системе"""
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
        "bandersnatch_config_path": settings.BANDERSNATCH_CONFIG_PATH,
        "mirror_path": settings.MIRROR_PATH,
        "patch_output_path": settings.PATCH_OUTPUT_PATH,
    }
