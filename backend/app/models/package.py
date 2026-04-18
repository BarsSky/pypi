"""
Модели пакетов Python.

Предоставляет модели для хранения информации о пакетах
и их версиях в локальном репозитории.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import String, BigInteger, DateTime, ForeignKey, Text, Boolean, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base
from app.models.mixins import (
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    SoftDeleteMixin,
    NameMixin,
    VersionMixin,
    FileSizeMixin,
    HashMixin,
)

if TYPE_CHECKING:
    from app.models.patch import PatchPackage


class Package(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, NameMixin):
    """
    Модель Python пакета.
    
    Представляет уникальный пакет по имени (например, 'requests', 'numpy').
    Может иметь несколько версий.
    
    Attributes:
        name: Имя пакета (уникальное)
        description: Описание пакета
        last_sync: Время последней синхронизации
        is_active: Флаг активности (мягкое удаление)
        versions: Список версий пакета
    """
    
    __tablename__ = "packages"
    
    # Поля из миксинов: id, created_at, updated_at, is_active, name
    
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    last_sync: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    
    # Relationships
    versions: Mapped[list["PackageVersion"]] = relationship(
        "PackageVersion",
        back_populates="package",
        cascade="all, delete-orphan",
    )
    # patch_packages relationship removed - access via package.versions[].patch_packages instead
    
    __table_args__ = (
        Index("ix_packages_name_active", "name", "is_active"),
    )
    
    def __repr__(self) -> str:
        return f"<Package(id={self.id}, name={self.name}, active={self.is_active})>"
    
    def __str__(self) -> str:
        return self.name
    
    @property
    def version_count(self) -> int:
        """Количество версий пакета"""
        return len(self.versions)
    
    def mark_synced(self) -> None:
        """Отметить пакет как синхронизированный"""
        self.last_sync = datetime.now(timezone.utc)


class PackageVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Модель версии пакета.
    
    Представляет конкретную версию пакета (например, 'requests==2.28.0').
    Содержит информацию о файлах для скачивания.
    
    Attributes:
        package_id: Ссылка на родительский пакет
        version: Строка версии (PEP 440)
        filename: Имя файла
        file_type: Тип файла (sdist, bdist_wheel)
        file_size: Размер файла в байтах
        sha256: SHA256 хеш файла
        uploaded_at: Дата загрузки версии
    """
    
    __tablename__ = "package_versions"
    
    # Поля из миксинов: id, created_at, updated_at
    
    package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("packages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    file_size: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
    )
    sha256: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
    )
    uploaded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    
    # Relationships
    package: Mapped["Package"] = relationship(
        "Package",
        back_populates="versions",
    )
    patch_packages: Mapped[list["PatchPackage"]] = relationship(
        "PatchPackage",
        back_populates="package_version",
        cascade="all, delete-orphan",
    )
    
    __table_args__ = (
        Index("ix_package_versions_pkg_ver", "package_id", "version"),
    )
    
    def __repr__(self) -> str:
        return f"<PackageVersion(id={self.id}, package={self.package.name}, version={self.version})>"
    
    def __str__(self) -> str:
        return f"{self.package.name}=={self.version}"
    
    @property
    def is_wheel(self) -> bool:
        """Проверка типа файла - колесо"""
        return self.file_type == "bdist_wheel"
    
    @property
    def is_sdist(self) -> bool:
        """Проверка типа файла - исходник"""
        return self.file_type == "sdist"
