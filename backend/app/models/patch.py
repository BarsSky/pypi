"""
Модели патчей.

Предоставляет модели для создания и отслеживания патчей
обновлений пакетов.
"""
import enum
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, TYPE_CHECKING

from sqlalchemy import String, DateTime, ForeignKey, Text, Enum as SQLEnum, Boolean, Integer, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.package import PackageVersion


class PatchStatus(str, enum.Enum):
    """
    Статусы патча.
    
    Attributes:
        PENDING: Патч ожидает генерации
        GENERATING: Патч генерируется
        COMPLETED: Патч сгенерирован успешно
        FAILED: Генерация патча завершилась ошибкой
    """
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
    
    @property
    def is_terminal(self) -> bool:
        """Проверка терминального статуса"""
        return self in (PatchStatus.COMPLETED, PatchStatus.FAILED)


class Patch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Модель патча обновлений.
    
    Представляет набор изменений между двумя состояниями репозитория.
    
    Attributes:
        name: Имя патча
        status: Текущий статус генерации
        time_window: Временное окно в часах
        include_dependencies: Включать ли зависимости
        metadata: Дополнительные метаданные
        archive_path: Путь к архиву патча
        archive_size: Размер архива в байтах
        error_message: Сообщение об ошибке
    """
    
    __tablename__ = "patches"
    
    # Поля из миксинов: id, created_at, updated_at
    
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    status: Mapped[PatchStatus] = mapped_column(
        SQLEnum(PatchStatus),
        default=PatchStatus.PENDING,
    )
    time_window: Mapped[int] = mapped_column(
        Integer,
        default=24,
    )
    include_dependencies: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    metadata_: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        "metadata",
        JSONB,
        nullable=True,
    )
    archive_path: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    archive_size: Mapped[Optional[int]] = mapped_column(
        default=0,
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    
    # Relationships
    packages: Mapped[list["PatchPackage"]] = relationship(
        "PatchPackage",
        back_populates="patch",
        cascade="all, delete-orphan",
    )
    
    __table_args__ = (
        Index("ix_patches_status_created", "status", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<Patch(id={self.id}, name={self.name}, status={self.status.value})>"
    
    def __str__(self) -> str:
        return f"Patch #{self.id} - {self.name}"
    
    @property
    def is_completed(self) -> bool:
        """Проверка успешного завершения"""
        return self.status == PatchStatus.COMPLETED
    
    @property
    def is_failed(self) -> bool:
        """Проверка наличия ошибки"""
        return self.status == PatchStatus.FAILED
    
    @property
    def package_count(self) -> int:
        """Количество пакетов в патче"""
        return len(self.packages)
    
    def mark_generating(self) -> None:
        """Отметить патч как генерируемый"""
        self.status = PatchStatus.GENERATING
    
    def mark_completed(self, archive_path: str, archive_size: int) -> None:
        """Отметить патч как завершенный"""
        self.status = PatchStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        self.archive_path = archive_path
        self.archive_size = archive_size
    
    def mark_failed(self, error: str) -> None:
        """Отметить патч как неудачный"""
        self.status = PatchStatus.FAILED
        self.completed_at = datetime.now(timezone.utc)
        self.error_message = error


class PatchPackage(Base, UUIDPrimaryKeyMixin):
    """
    Модель связи патча с пакетами.
    
    Представляет связь между патчем и конкретными версиями пакетов,
    включенными в этот патч.
    
    Attributes:
        patch_id: Ссылка на патч
        package_version_id: Ссылка на версию пакета
        source: Источник добавления (direct, dependency)
    """
    
    __tablename__ = "patch_packages"
    
    # Поля из миксинов: id
    
    patch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    package_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("package_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    source: Mapped[str] = mapped_column(
        String(50),
        default="direct",
    )
    
    # Relationships
    patch: Mapped["Patch"] = relationship(
        "Patch",
        back_populates="packages",
    )
    package_version: Mapped["PackageVersion"] = relationship(
        "PackageVersion",
        back_populates="patch_packages",
    )
    
    __table_args__ = (
        Index("ix_patch_packages_patch_version", "patch_id", "package_version_id", unique=True),
    )
    
    def __repr__(self) -> str:
        return f"<PatchPackage(patch_id={self.patch_id}, version_id={self.package_version_id})>"
    
    def __str__(self) -> str:
        return f"PatchPackage: {self.patch.name} -> {self.package_version}"
