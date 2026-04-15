"""
Роутер управления патчами
"""
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.patch import Patch, PatchStatus, PatchPackage
from app.models.package import PackageVersion
from app.models.user import User
from app.middleware.auth import ActiveUser, AdminUser
from app.schemas.patch import PatchCreate, PatchResponse, PatchStatusEnum
from app.services.patch_generator import PatchGenerator

router = APIRouter()


@router.get("", response_model=List[PatchResponse])
async def list_patches(
    skip: int = 0,
    limit: int = 50,
    status_filter: Optional[str] = None,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Список патчей"""
    query = select(Patch).order_by(Patch.created_at.desc()).offset(skip).limit(limit)
    
    if status_filter:
        try:
            status_enum = PatchStatus(status_filter)
            query = query.where(Patch.status == status_enum)
        except ValueError:
            pass
    
    result = await db.execute(query)
    patches = result.scalars().all()
    
    return [
        PatchResponse(
            id=p.id,
            name=p.name,
            status=PatchStatusEnum(p.status.value),
            time_window=p.time_window,
            include_dependencies=p.include_dependencies,
            created_at=p.created_at,
            completed_at=p.completed_at,
            metadata=p.metadata_,
            archive_path=p.archive_path,
            archive_size=p.archive_size,
            error_message=p.error_message,
            packages_count=len(p.packages),
        )
        for p in patches
    ]


@router.get("/{patch_id}", response_model=PatchResponse)
async def get_patch(
    patch_id: uuid.UUID,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Детали патча"""
    result = await db.execute(select(Patch).where(Patch.id == patch_id))
    patch = result.scalar_one_or_none()
    
    if patch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patch not found",
        )
    
    return PatchResponse(
        id=patch.id,
        name=patch.name,
        status=PatchStatusEnum(patch.status.value),
        time_window=patch.time_window,
        include_dependencies=patch.include_dependencies,
        created_at=patch.created_at,
        completed_at=patch.completed_at,
        metadata=patch.metadata_,
        archive_path=patch.archive_path,
        archive_size=patch.archive_size,
        error_message=patch.error_message,
        packages_count=len(patch.packages),
    )


@router.post("/create", response_model=PatchResponse, status_code=status.HTTP_201_CREATED)
async def create_patch(
    patch_data: PatchCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Создать новый патч (только admin)"""
    # Создание записи патча
    patch = Patch(
        name=patch_data.name,
        status=PatchStatus.PENDING,
        time_window=patch_data.time_window,
        include_dependencies=patch_data.include_dependencies,
    )
    db.add(patch)
    await db.commit()
    await db.refresh(patch)
    
    # Запуск генерации патча в фоне
    generator = PatchGenerator()
    background_tasks.add_task(
        generator.generate_patch,
        str(patch.id),
        patch_data.packages,
        patch_data.time_window,
        patch_data.include_dependencies,
    )
    
    return PatchResponse(
        id=patch.id,
        name=patch.name,
        status=PatchStatusEnum(patch.status.value),
        time_window=patch.time_window,
        include_dependencies=patch.include_dependencies,
        created_at=patch.created_at,
        completed_at=patch.completed_at,
        metadata=patch.metadata_,
        archive_path=patch.archive_path,
        archive_size=patch.archive_size,
        error_message=patch.error_message,
        packages_count=0,
    )


@router.get("/{patch_id}/download")
async def download_patch(
    patch_id: uuid.UUID,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Скачать архив патча"""
    result = await db.execute(select(Patch).where(Patch.id == patch_id))
    patch = result.scalar_one_or_none()
    
    if patch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patch not found",
        )
    
    if patch.status != PatchStatus.COMPLETED or not patch.archive_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patch is not ready for download",
        )
    
    return FileResponse(
        path=patch.archive_path,
        filename=f"{patch.name}.tar.gz",
        media_type="application/gzip",
    )


@router.get("/{patch_id}/manifest")
async def get_patch_manifest(
    patch_id: uuid.UUID,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Получить манифест патча"""
    result = await db.execute(select(Patch).where(Patch.id == patch_id))
    patch = result.scalar_one_or_none()
    
    if patch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patch not found",
        )
    
    return {
        "id": str(patch.id),
        "name": patch.name,
        "metadata": patch.metadata_,
        "packages": [
            {
                "package_name": pp.package_version.package.name if pp.package_version else "unknown",
                "version": pp.package_version.version if pp.package_version else "unknown",
                "source": pp.source,
            }
            for pp in patch.packages
        ],
    }


@router.post("/export")
async def export_data(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Экспорт данных в архив (только admin)"""
    # TODO: Реализовать экспорт всех данных
    return {
        "message": "Export functionality is under development",
        "status": "pending",
    }
