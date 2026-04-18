"""
Модель blocklist.

Предоставляет модель для хранения списка заблокированных пакетов,
которые не должны синхронизироваться.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, DateTime, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class BlocklistItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Элемент blocklist (черного списка).
    
    Пакеты из этого списка никогда не синхронизируются,
    даже если присутствуют в других списках.
    
    Attributes:
        package_name: Имя пакета
        reason: Причина блокировки
    """
    
    __tablename__ = "blocklist"
    
    # Поля из миксинов: id, created_at, updated_at
    
    package_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    
    __table_args__ = (
        Index("ix_blocklist_package", "package_name", unique=True),
    )
    
    def __repr__(self) -> str:
        return f"<BlocklistItem(id={self.id}, package={self.package_name})>"
    
    def __str__(self) -> str:
        return self.package_name
