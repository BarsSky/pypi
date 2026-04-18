"""
Модель задания синхронизации.

Предоставляет модель для отслеживания задач синхронизации
с PyPI mirror.
"""
import enum
import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, Enum as SQLEnum, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class SyncStatus(str, enum.Enum):
    """
    Статусы задания синхронизации.
    
    Attributes:
        PENDING: Задание ожидает выполнения
        RUNNING: Задание выполняется
        COMPLETED: Задание завершено успешно
        FAILED: Задание завершилось ошибкой
        CANCELLED: Задание отменено пользователем
    """
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    
    @property
    def is_terminal(self) -> bool:
        """Проверка терминального статуса"""
        return self in (
            SyncStatus.COMPLETED,
            SyncStatus.FAILED,
            SyncStatus.CANCELLED,
        )
    
    @property
    def is_active(self) -> bool:
        """Проверка активного статуса"""
        return self in (SyncStatus.PENDING, SyncStatus.RUNNING)


class SyncJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Модель задания синхронизации.
    
    Отслеживает прогресс синхронизации пакетов из PyPI.
    
    Attributes:
        status: Текущий статус задания
        started_at: Время начала выполнения
        completed_at: Время завершения
        total_packages: Общее количество пакетов для синхронизации
        downloaded_packages: Количество загруженных пакетов
        current_package: Текущий синхронизируемый пакет
        error_message: Сообщение об ошибке (если failed)
        created_by: ID пользователя, создав��его задание
    """
    
    __tablename__ = "sync_jobs"
    
    # Поля из миксинов: id, created_at, updated_at
    
    status: Mapped[SyncStatus] = mapped_column(
        SQLEnum(SyncStatus),
        default=SyncStatus.PENDING,
        index=True,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    total_packages: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    downloaded_packages: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    current_package: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    # Relationships
    creator: Mapped[Optional["User"]] = relationship(
        "User",
        back_populates="sync_jobs",
        foreign_keys=[created_by],
    )
    
    __table_args__ = (
        Index("ix_sync_jobs_status_created", "status", "created_at"),
        Index("ix_sync_jobs_created_by", "created_by", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<SyncJob(id={self.id}, status={self.status.value})>"
    
    def __str__(self) -> str:
        return f"SyncJob #{self.id} - {self.status.value}"
    
    @property
    def progress(self) -> float:
        """Прогресс выполнения в процентах"""
        if self.total_packages == 0:
            return 0.0
        return (self.downloaded_packages / self.total_packages) * 100
    
    @property
    def is_running(self) -> bool:
        """Проверка выполнения задания"""
        return self.status == SyncStatus.RUNNING
    
    @property
    def is_completed(self) -> bool:
        """Проверка успешного завершения"""
        return self.status == SyncStatus.COMPLETED
    
    @property
    def is_failed(self) -> bool:
        """Проверка наличия ошибки"""
        return self.status == SyncStatus.FAILED
    
    def mark_started(self) -> None:
        """Отметить задание как начатое"""
        self.status = SyncStatus.RUNNING
        self.started_at = datetime.now(timezone.utc)
    
    def mark_completed(self, total: int = None) -> None:
        """Отметить задание как завершенное"""
        self.status = SyncStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        if total is not None:
            self.total_packages = total
    
    def mark_failed(self, error: str) -> None:
        """Отметить задание как неудачное"""
        self.status = SyncStatus.FAILED
        self.completed_at = datetime.now(timezone.utc)
        self.error_message = error
    
    def mark_cancelled(self) -> None:
        """Отметить задание как отмененное"""
        self.status = SyncStatus.CANCELLED
        self.completed_at = datetime.now(timezone.utc)
    
    def update_progress(self, current: str, downloaded: int, total: int = None) -> None:
        """
        Обновление прогресса выполнения.
        
        Args:
            current: Имя текущего пакета
            downloaded: Количество загруженных пакетов
            total: Общее количество пакетов (опционально)
        """
        self.current_package = current
        self.downloaded_packages = downloaded
        if total is not None:
            self.total_packages = total
