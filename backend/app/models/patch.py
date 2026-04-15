"""
Модели патчей
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import String, DateTime, ForeignKey, Text, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import enum

from app.database import Base


class PatchStatus(enum.Enum):
    """Статусы патча"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class Patch(Base):
    """Модель патча"""
    
    __tablename__ = "patches"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[PatchStatus] = mapped_column(
        SQLEnum(PatchStatus),
        default=PatchStatus.PENDING,
    )
    time_window: Mapped[int] = mapped_column(default=24)  # hours
    include_dependencies: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    metadata_: Mapped[Dict[str, Any] | None] = mapped_column(
        "metadata",
        JSONB,
        nullable=True,
    )
    archive_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    archive_size: Mapped[int | None] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # Relationships
    packages: Mapped[list["PatchPackage"]] = relationship(
        back_populates="patch",
        cascade="all, delete-orphan",
    )
    
    def __repr__(self) -> str:
        return f"<Patch {self.name} status={self.status}>"


class PatchPackage(Base):
    """Связь патча с пакетами"""
    
    __tablename__ = "patch_packages"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    patch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patches.id", ondelete="CASCADE"),
        nullable=False,
    )
    package_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("package_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    source: Mapped[str] = mapped_column(String(50), default="direct")  # direct, dependency
    
    # Relationships
    patch: Mapped["Patch"] = relationship(back_populates="packages")
    package_version: Mapped["PackageVersion"] = relationship()
    
    def __repr__(self) -> str:
        return f"<PatchPackage patch={self.patch_id} version={self.package_version_id}>"


# Import for relationship resolution
from app.models.package import PackageVersion
