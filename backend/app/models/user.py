"""
Модель пользователя.

Предоставляет модель для аутентификации и авторизации пользователей.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.sync_job import SyncJob
    from app.models.audit_log import AuditLog


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Модель пользователя для аутентификации и авторизации.
    
    Attributes:
        username: Уникальное имя пользователя (логин)
        password_hash: Хеш пароля
        role: Роль пользователя (user, admin)
        is_active: Флаг активности пользователя
        last_login: Время последнего входа
    """
    
    __tablename__ = "users"
    
    # Поля из UUIDPrimaryKeyMixin: id
    # Поля из TimestampMixin: created_at, updated_at
    
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20),
        default="user",
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
    )
    last_login: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    
    # Relationships
    sync_jobs: Mapped[Optional[list["SyncJob"]]] = relationship(
        "SyncJob",
        back_populates="creator",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    audit_logs: Mapped[Optional[list["AuditLog"]]] = relationship(
        "AuditLog",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, username={self.username}, role={self.role})>"
    
    def __str__(self) -> str:
        return self.username
    
    @property
    def is_admin(self) -> bool:
        """Проверка наличия прав администратора"""
        return self.role == "admin"
    
    def update_last_login(self) -> None:
        """Обновление времени последнего входа"""
        self.last_login = datetime.now(timezone.utc)
