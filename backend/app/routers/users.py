"""
Роутер управления пользователями
"""
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.models.audit_log import AuditLog
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.utils.security import hash_password
from app.middleware.auth import AdminUser, ActiveUser

router = APIRouter()


@router.get("", response_model=List[UserResponse])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Список пользователей (только admin)"""
    result = await db.execute(select(User).offset(skip).limit(limit))
    users = result.scalars().all()
    return users


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_data: UserCreate,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Создание пользователя (только admin)"""
    # Проверка уникальности username
    result = await db.execute(select(User).where(User.username == user_data.username))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        )
    
    user = User(
        username=user_data.username,
        password_hash=hash_password(user_data.password),
        role=user_data.role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    
    # Audit log
    audit_entry = AuditLog(
        user_id=current_user.id,
        action="user_create",
        details={"created_user": user.username, "role": user.role},
    )
    db.add(audit_entry)
    await db.commit()
    
    return user


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: uuid.UUID,
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Получение пользователя"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    return user


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    user_data: UserUpdate,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Обновление пользователя (только admin)"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    # Обновление полей
    if user_data.username is not None:
        # Проверка уникальности
        existing = await db.execute(select(User).where(User.username == user_data.username))
        if existing.scalar_one_or_none() and existing.scalar_one_or_none().id != user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )
        user.username = user_data.username
    
    if user_data.role is not None:
        user.role = user_data.role
    
    if user_data.is_active is not None:
        user.is_active = user_data.is_active
    
    if user_data.password is not None:
        user.password_hash = hash_password(user_data.password)
    
    await db.commit()
    await db.refresh(user)
    
    # Audit log
    audit_entry = AuditLog(
        user_id=current_user.id,
        action="user_update",
        details={"updated_user": user.username},
    )
    db.add(audit_entry)
    await db.commit()
    
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Удаление пользователя (только admin)"""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete yourself",
        )
    
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    await db.delete(user)
    
    # Audit log
    audit_entry = AuditLog(
        user_id=current_user.id,
        action="user_delete",
        details={"deleted_user": user.username},
    )
    db.add(audit_entry)
    await db.commit()
    
    return None
