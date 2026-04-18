"""
Роутер управления пакетами.

Оптимизированная версия с устранением N+1 проблемы запросов.
"""
import uuid
import structlog
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.package import Package, PackageVersion
from app.models.user import User
from app.middleware.auth import ActiveUser
from app.schemas.package import PackageResponse, PackageVersionResponse, PackageSearchResponse

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("", response_model=List[PackageSearchResponse])
async def list_packages(
    current_user: ActiveUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Список пакетов с пагинацией и поиском.
    
    OPTIMIZATION: Использует subquery для получения количества версий
    вместо N+1 запроса.
    """
    logger.debug("Listing packages", skip=skip, limit=limit, search=search, user=current_user.username)
    
    # OPTIMIZATION: Subquery для подсчета количества версий
    version_count_subquery = (
        select(PackageVersion.package_id, func.count(PackageVersion.id).label("version_count"))
        .group_by(PackageVersion.package_id)
        .subquery()
    )
    
    # Основной запрос с subquery
    query = (
        select(Package, func.coalesce(version_count_subquery.c.version_count, 0).label("version_count"))
        .where(Package.is_active == True)
        .outerjoin(version_count_subquery, Package.id == version_count_subquery.c.package_id)
    )
    
    if search:
        query = query.where(Package.name.ilike(f"%{search}%"))
        logger.debug("Search filter applied", search=search)
    
    query = query.order_by(Package.name).offset(skip).limit(limit)
    
    logger.debug("Executing optimized package query with version count subquery")
    result = await db.execute(query)
    rows = result.all()
    
    logger.debug("Packages fetched", count=len(rows))
    
    response = [
        PackageSearchResponse(
            name=pkg.name,
            description=pkg.description,
            versions_count=version_count,
            last_sync=pkg.last_sync,
        )
        for pkg, version_count in rows
    ]
    
    logger.info("Packages list returned", total=len(response), skip=skip, limit=limit)
    return response


@router.get("/{package_name}", response_model=PackageResponse)
async def get_package(
    package_name: str,
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
):
    """Детали пакета.
    
    OPTIMIZATION: Использует selectinload для eager loading версий.
    """
    logger.debug("Getting package details", package_name=package_name, user=current_user.username)
    
    # OPTIMIZATION: Eager loading версий через selectinload
    result = await db.execute(
        select(Package)
        .options(selectinload(Package.versions))
        .where(Package.name == package_name)
    )
    package = result.unique().scalar_one_or_none()
    
    if package is None:
        logger.warning("Package not found", package_name=package_name)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package not found",
        )
    
    logger.debug("Package found", package_id=str(package.id), name=package.name)
    
    # Сортировка версий по дате создания (descending)
    versions = sorted(package.versions, key=lambda v: v.created_at or datetime.min, reverse=True)[:100]
    logger.debug("Package versions loaded", count=len(versions))
    
    logger.info("Package details returned", package_name=package_name, versions_count=len(versions))
    return PackageResponse(
        id=package.id,
        name=package.name,
        description=package.description,
        last_sync=package.last_sync,
        is_active=package.is_active,
        versions_count=len(versions),
        versions=[
            PackageVersionResponse(
                id=v.id,
                version=v.version,
                filename=v.filename,
                file_type=v.file_type,
                file_size=v.file_size,
                sha256=v.sha256,
                uploaded_at=v.uploaded_at,
            )
            for v in versions
        ],
    )


@router.get("/{package_name}/versions", response_model=List[PackageVersionResponse])
async def list_package_versions(
    package_name: str,
    current_user: ActiveUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Список версий пакета"""
    result = await db.execute(
        select(Package).where(Package.name == package_name)
    )
    package = result.scalar_one_or_none()
    
    if package is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package not found",
        )
    
    versions_result = await db.execute(
        select(PackageVersion)
        .where(PackageVersion.package_id == package.id)
        .order_by(PackageVersion.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    versions = versions_result.scalars().all()
    
    return [
        PackageVersionResponse(
            id=v.id,
            version=v.version,
            filename=v.filename,
            file_type=v.file_type,
            file_size=v.file_size,
            sha256=v.sha256,
            uploaded_at=v.uploaded_at,
        )
        for v in versions
    ]


@router.get("/search")
async def search_packages(
    current_user: ActiveUser,
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Поиск пакетов"""
    result = await db.execute(
        select(Package)
        .where(Package.name.ilike(f"%{q}%"))
        .where(Package.is_active == True)
        .limit(limit)
    )
    packages = result.scalars().all()
    
    return [
        PackageSearchResponse(
            name=pkg.name,
            description=pkg.description,
            versions_count=0,
            last_sync=pkg.last_sync,
        )
        for pkg in packages
    ]
