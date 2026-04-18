"""
Общие миксины для моделей SQLAlchemy.

Предоставляет стандартные поля и методы для всех моделей,
устраняя дублирование кода и обеспечивая единообразие.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, DateTime, BigInteger, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID


class UUIDPrimaryKeyMixin:
    """
    Миксин для первичного ключа типа UUID.
    
    Добавляет поле id с типом UUID и автогенерацией значения.
    """
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


class TimestampMixin:
    """
    Миксин для полей временных меток.
    
    Добавляет поля created_at и updated_at для отслеживания
    времени создания и последнего изменения записи.
    """
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )


class SoftDeleteMixin:
    """
    Миксин для мягкого удаления записей.
    
    Добавляет поле is_active для логического удаления
    без физического удаления записи из БД.
    """
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        index=True,
    )
    
    def soft_delete(self) -> None:
        """Мягкое удаление записи"""
        self.is_active = False
    
    def restore(self) -> None:
        """Восстановление записи после мягкого удаления"""
        self.is_active = True


class AuditMixin:
    """
    Миксин для аудита изменений.
    
    Добавляет поля для отслеживания создателя записи
    и времени последнего изменения.
    """
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )


class NameMixin:
    """
    Миксин для поля имени/названия.
    
    Добавляет поле name с стандартными ограничениями.
    """
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )


class DescriptionMixin:
    """
    Миксин для поля описания.
    
    Добавляет поле description с поддержкой длинного текста.
    """
    description: Mapped[Optional[str]] = mapped_column(
        String(1024),
        nullable=True,
    )


class StatusMixin:
    """
    Миксин для поля статуса.
    
    Добавляет поле status с индексом для фильтрации.
    """
    status: Mapped[str] = mapped_column(
        String(50),
        default="pending",
        index=True,
    )


class FileSizeMixin:
    """
    Миксин для поля размера файла.
    
    Добавляет поле file_size с типом BigInteger для больших файлов.
    """
    file_size: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
    )


class HashMixin:
    """
    Миксин для поля хеша (SHA256).
    
    Добавляет поле sha256 для хранения хеша файла.
    """
    sha256: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )


class PathMixin:
    """
    Миксин для поля пути к файлу.
    
    Добавляет поле file_path для хранения пути к файлу.
    """
    file_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )


class VersionMixin:
    """
    Миксин для поля версии.
    
    Добавляет поле version с стандартными ограничениями.
    """
    version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )


class ErrorMessageMixin:
    """
    Миксин для поля сообщения об ошибке.
    
    Добавляет поле error_message для хранения информации об ошибках.
    """
    error_message: Mapped[Optional[str]] = mapped_column(
        String(1024),
        nullable=True,
    )


class MetadataMixin:
    """
    Миксин для хранения метаданных в JSONB.
    
    Добавляет поле metadata_ для хранения произвольных метаданных.
    """
    from sqlalchemy.dialects.postgresql import JSONB
    from typing import Dict, Any
    
    metadata_: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        "metadata",
        JSONB,
        nullable=True,
    )
