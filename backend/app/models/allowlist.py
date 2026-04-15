"""
Модель allowlist
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AllowlistItem(Base):
    """Элемент allowlist"""
    
    __tablename__ = "allowlist"
    
    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    package_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    version_constraint: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<AllowlistItem {self.package_name}>"
