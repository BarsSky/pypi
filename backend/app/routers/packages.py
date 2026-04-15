"""
Роутер управления пакетами
"""
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.package import Package, PackageVersion
from app.models.user import User
from app.middleware.auth import ActiveUser
from app.schemas.package import PackageResponse, PackageVersionResponse, PackageSearchResponse

router = APIRouter()


@router.get("", response_model=List[PackageSearchResponse])
async def list_packages(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: Optional[str] = None,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Список пакетов с пагинацией и поиском"""
    query = select(Package).where(Package.is_active == True)
    
    if search:
        query = query.where(Package.name.ilike(f"%{search}%"))
    
    query = query.order_by(Package.name).offset(skip).limit(limit)
    result = await db.execute(query)
    packages = result.scalars().all()
    
    # Получение количества версий для каждого пакета
    response = []
    for pkg in packages:
        version_count = await db.execute(
            select(func.count(PackageVersion.id)).where(PackageVersion.package_id == pkg.id)
        )
        count = version_count.scalar() or 0
        
        response.append(PackageSearchResponse(
            name=pkg.name,
            description=pkg.description,
            versions_count=count,
            last_sync=pkg.last_sync,
        ))
    
    return response


@router.get("/{package_name}", response_model=PackageResponse)
async def get_package(
    package_name: str,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Детали пакета"""
    result = await db.execute(
        select(Package).where(Package.name == package_name)
    )
    package = result.scalar_one_or_none()
    
    if package is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package not found",
        )
    
    # Получение версий
    versions_result = await db.execute(
        select(PackageVersion)
        .where(PackageVersion.package_id == package.id)
        .order_by(PackageVersion.created_at.desc())
        .limit(100)
    )
    versions = versions_result.scalars().all()
    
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
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(ActiveUser),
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
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(ActiveUser),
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
