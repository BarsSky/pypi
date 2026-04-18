"""
Роутер синхронизации
"""
import uuid
import structlog
from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.sync_job import SyncJob, SyncStatus
from app.models.user import User
from app.middleware.auth import ActiveUser, AdminUser
from app.schemas.sync_job import SyncJobResponse, SyncJobStatusSchema, SyncStatusEnum
from app.services.bandersnatch import BandersnatchService

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("/status", response_model=SyncJobStatusSchema)
async def get_sync_status(
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
):
    """Получить статус текущей синхронизации"""
    logger.debug("Getting sync status", user=current_user.username)
    
    # Поиск активной задачи
    logger.debug("Querying for running sync job")
    result = await db.execute(
        select(SyncJob)
        .where(SyncJob.status == SyncStatus.RUNNING)
        .order_by(SyncJob.created_at.desc())
    )
    job = result.scalar_one_or_none()
    
    if job is None:
        logger.debug("No running job found, looking for last completed job")
        # Поиск последней завершенной задачи
        result = await db.execute(
            select(SyncJob)
            .order_by(SyncJob.created_at.desc())
        )
        job = result.scalar_one_or_none()
        
        if job is None:
            logger.debug("No sync jobs found")
            return SyncJobStatusSchema(
                status=SyncStatusEnum.PENDING,
                progress=0.0,
                total_packages=0,
                downloaded_packages=0,
            )
    
    logger.debug("Sync job found", job_id=str(job.id), status=job.status.value)
    
    progress = 0.0
    if job.total_packages > 0:
        progress = (job.downloaded_packages / job.total_packages) * 100
    
    logger.info("Sync status returned",
                job_id=str(job.id),
                status=job.status.value,
                progress=progress,
                downloaded=job.downloaded_packages,
                total=job.total_packages)
    
    return SyncJobStatusSchema(
        status=SyncStatusEnum(job.status.value),
        started_at=job.started_at,
        completed_at=job.completed_at,
        total_packages=job.total_packages,
        downloaded_packages=job.downloaded_packages,
        current_package=job.current_package,
        error_message=job.error_message,
        progress=progress,
    )


@router.post("/start", response_model=SyncJobResponse, status_code=status.HTTP_201_CREATED)
async def start_sync(
    background_tasks: BackgroundTasks,
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
):
    """Запустить синхронизацию (только admin)"""
    logger.info("Sync start requested", user=current_user.username, user_id=str(current_user.id))
    
    # Проверка, что нет активной синхронизации
    logger.debug("Checking for running sync jobs")
    result = await db.execute(
        select(SyncJob).where(SyncJob.status == SyncStatus.RUNNING)
    )
    running_job = result.scalar_one_or_none()
    if running_job:
        logger.warning("Sync already running", job_id=str(running_job.id))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Synchronization already running",
        )
    
    # Создание записи задания
    logger.info("Creating new sync job")
    job = SyncJob(
        status=SyncStatus.PENDING,
        created_by=current_user.id,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    logger.info("Sync job created", job_id=str(job.id))
    
    # Запуск задачи в фоне
    logger.info("Starting bandersnatch sync in background", job_id=str(job.id))
    bandersnatch_service = BandersnatchService()
    background_tasks.add_task(bandersnatch_service.run_sync, str(job.id))
    logger.info("Sync background task started", job_id=str(job.id))
    
    return SyncJobResponse(
        id=job.id,
        status=SyncStatusEnum(job.status.value),
        started_at=job.started_at,
        completed_at=job.completed_at,
        total_packages=job.total_packages,
        downloaded_packages=job.downloaded_packages,
        current_package=job.current_package,
        error_message=job.error_message,
        created_by=job.created_by,
        created_at=job.created_at,
    )


@router.post("/stop")
async def stop_sync(
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
):
    """Остановить синхронизацию (только admin)"""
    logger.info("Sync stop requested", user=current_user.username, user_id=str(current_user.id))
    
    result = await db.execute(
        select(SyncJob)
        .where(SyncJob.status == SyncStatus.RUNNING)
        .order_by(SyncJob.created_at.desc())
    )
    job = result.scalar_one_or_none()
    
    if job is None:
        logger.warning("Stop requested but no sync running")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No synchronization running",
        )
    
    logger.info("Cancelling sync job", job_id=str(job.id))
    job.status = SyncStatus.CANCELLED
    job.completed_at = datetime.utcnow()
    job.error_message = "Cancelled by user"
    await db.commit()
    
    # Остановка процесса bandersnatch
    logger.info("Stopping bandersnatch process")
    bandersnatch_service = BandersnatchService()
    await bandersnatch_service.stop_sync()
    logger.info("Sync stopped successfully", job_id=str(job.id))
    
    return {"message": "Synchronization stopped"}


@router.get("/jobs", response_model=List[SyncJobResponse])
async def list_sync_jobs(
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
    status_filter: str | None = None,
):
    """Список заданий синхронизации"""
    query = select(SyncJob).order_by(SyncJob.created_at.desc()).offset(skip).limit(limit)
    
    if status_filter:
        try:
            status_enum = SyncStatus(status_filter)
            query = query.where(SyncJob.status == status_enum)
        except ValueError:
            pass
    
    result = await db.execute(query)
    jobs = result.scalars().all()
    
    return [
        SyncJobResponse(
            id=job.id,
            status=SyncStatusEnum(job.status.value),
            started_at=job.started_at,
            completed_at=job.completed_at,
            total_packages=job.total_packages,
            downloaded_packages=job.downloaded_packages,
            current_package=job.current_package,
            error_message=job.error_message,
            created_by=job.created_by,
            created_at=job.created_at,
        )
        for job in jobs
    ]


@router.get("/jobs/{job_id}", response_model=SyncJobResponse)
async def get_sync_job(
    job_id: uuid.UUID,
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
):
    """Детали задания синхронизации"""
    result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
    job = result.scalar_one_or_none()
    
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sync job not found",
        )
    
    return SyncJobResponse(
        id=job.id,
        status=SyncStatusEnum(job.status.value),
        started_at=job.started_at,
        completed_at=job.completed_at,
        total_packages=job.total_packages,
        downloaded_packages=job.downloaded_packages,
        current_package=job.current_package,
        error_message=job.error_message,
        created_by=job.created_by,
        created_at=job.created_at,
    )
