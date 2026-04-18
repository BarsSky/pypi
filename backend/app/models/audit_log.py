"""
Модель аудита (audit log).

Предоставляет модель для логирования всех значимых действий
в системе для целей безопасности и отладки.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, TYPE_CHECKING

from sqlalchemy import String, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class AuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Запись аудита действий.
    
    Логирует все значимые операции в системе:
    - Аутентификация и авторизация
    - Изменение конфигурации
    - Управление пакетами
    - Административные действия
    
    Attributes:
        user_id: ID пользователя, выполнившего действие
        action: Тип действия (например, 'LOGIN', 'CONFIG_UPDATE')
        details: Детали действия в формате JSON
        ip_address: IP-адрес клиента
    """
    
    __tablename__ = "audit_logs"
    
    # Поля из миксинов: id, created_at, updated_at
    
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),  # IPv6 max length
        nullable=True,
    )
    
    # Relationships
    user: Mapped[Optional["User"]] = relationship(
        "User",
        back_populates="audit_logs",
        foreign_keys=[user_id],
    )
    
    __table_args__ = (
        Index("ix_audit_logs_user_created", "user_id", "created_at"),
        Index("ix_audit_logs_action_created", "action", "created_at"),
        Index("ix_audit_logs_created", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<AuditLog(id={self.id}, action={self.action}, user_id={self.user_id})>"
    
    def __str__(self) -> str:
        return f"AuditLog: {self.action} by {self.user_id or 'anonymous'}"
    
    @classmethod
    def create(
        cls,
        action: str,
        user_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> "AuditLog":
        """
        Фабричный метод для создания записи аудита.
        
        Args:
            action: Тип действия
            user_id: ID пользователя
            ip_address: IP-адрес
            details: Детали действия
            
        Returns:
            Новый экземпляр AuditLog
        """
        return cls(
            action=action,
            user_id=user_id,
            ip_address=ip_address,
            details=details,
        )
