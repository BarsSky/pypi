"""
Celery задачи для синхронизации
"""
from datetime import datetime
import structlog
from sqlalchemy import select

from app.tasks.celery_app import celery_app
from app.database import async_session_maker
from app.models.sync_job import SyncJob, SyncStatus
from app.services.bandersnatch import BandersnatchService

logger = structlog.get_logger(__name__)


@celery_app.task(bind=True, max_retries=0)
def run_bandersnatch_sync(self, job_id: str) -> dict:
    """
    Задача Celery для запуска синхронизации bandersnatch.
    
    Args:
        job_id: UUID задания синхронизации
    
    Returns:
        Результат выполнения
    """
    import asyncio
    from app.database import async_session_maker
    from sqlalchemy import select
    
    logger.info("Starting bandersnatch sync task", job_id=job_id)
    
    async def _run():
        service = BandersnatchService()
        
        async with async_session_maker() as db:
            # Обновление статуса
            result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
            job = result.scalar_one_or_none()
            
            if not job:
                logger.error("Sync job not found", job_id=job_id)
                return {"error": "Job not found"}
            
            job.status = SyncStatus.RUNNING
            job.started_at = datetime.utcnow()
            await db.commit()
        
        try:
            # Запуск bandersnatch
            await service.run_sync(job_id)
            
            async with async_session_maker() as db:
                result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
                job = result.scalar_one_or_none()
                
                if job:
                    return {
                        "job_id": job_id,
                        "status": job.status.value,
                        "downloaded_packages": job.downloaded_packages,
                        "total_packages": job.total_packages,
                    }
            
            return {"job_id": job_id, "status": "completed"}
            
        except Exception as e:
            logger.exception("Sync task failed", job_id=job_id, error=str(e))
            
            async with async_session_maker() as db:
                result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
                job = result.scalar_one_or_none()
                
                if job:
                    job.status = SyncStatus.FAILED
                    job.error_message = str(e)
                    job.completed_at = datetime.utcnow()
                    await db.commit()
            
            return {"job_id": job_id, "status": "failed", "error": str(e)}
    
    return asyncio.run(_run())


@celery_app.task
def update_sync_status(job_id: str, status: str, downloaded: int, total: int) -> dict:
    """
    Задача для обновления статуса синхронизации.
    
    Args:
        job_id: UUID задания
        status: Статус
        downloaded: Количество загруженных пакетов
        total: Общее количество пакетов
    """
    import asyncio
    
    async def _update():
        async with async_session_maker() as db:
            result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
            job = result.scalar_one_or_none()
            
            if job:
                job.status = SyncStatus(status)
                job.downloaded_packages = downloaded
                job.total_packages = total
                await db.commit()
                
                return {"success": True, "job_id": job_id}
            
            return {"success": False, "error": "Job not found"}
    
    return asyncio.run(_update())
