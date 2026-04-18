"""
Модель allowlist.

Предоставляет модель для хранения списка разрешенных пакетов,
которые должны быть синхронизированы.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class AllowlistItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Элемент allowlist (белого списка).
    
    Пакеты из этого списка обязательно синхронизируются
    даже если они не соответствуют другим фильтрам.
    
    Attributes:
        package_name: Имя пакета
        version_constraint: Ограничение версии (например, '>=1.0.0')
    """
    
    __tablename__ = "allowlist"
    
    # Поля из миксинов: id, created_at, updated_at
    
    package_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    version_constraint: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    
    __table_args__ = (
        Index("ix_allowlist_package_constraint", "package_name", "version_constraint"),
    )
    
    def __repr__(self) -> str:
        return f"<AllowlistItem(id={self.id}, package={self.package_name})>"
    
    def __str__(self) -> str:
        if self.version_constraint:
            return f"{self.package_name}{self.version_constraint}"
        return self.package_name
