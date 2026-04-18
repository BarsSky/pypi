"""
Pydantic схемы приложения.

Экспорт всех схем для удобного импорта.
"""

from app.schemas.auth import LoginRequest, RefreshTokenRequest
from app.schemas.user import (
    UserBase,
    UserCreate,
    UserUpdate,
    UserResponse,
    Token,
    TokenRefresh,
)
from app.schemas.package import (
    PackageVersionResponse,
    PackageResponse,
    PackageSearchResponse,
    PackageCreate,
    SimpleAPIFile,
    SimpleAPIPackage,
    RepositoryPackage,
    RepositoryItem,
)
from app.schemas.sync_job import (
    SyncStatusEnum,
    SyncJobCreate,
    SyncJobUpdate,
    SyncJobStatusSchema,
    SyncJobResponse,
    SyncJobListResponse,
)
from app.schemas.patch import (
    PatchStatusEnum,
    PatchCreate,
    PatchPackageResponse,
    PatchUpdate,
    PatchResponse,
    PatchListResponse,
    PatchGenerateRequest,
)
from app.schemas.config import (
    BandersnatchConfig,
    PluginConfig,
    BlocklistPluginConfig,
    AllowlistPluginConfig,
    PluginConfigs,
    LoggingConfig,
    AllowlistItem,
    BlocklistItem,
    ConfigResponse,
    ConfigUpdate,
    PluginInfo,
    PluginListResponse,
    ValidationResponse,
)

__all__ = [
    # Auth
    "LoginRequest",
    "RefreshTokenRequest",
    # User
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "Token",
    "TokenRefresh",
    # Package
    "PackageVersionResponse",
    "PackageResponse",
    "PackageSearchResponse",
    "PackageCreate",
    "SimpleAPIFile",
    "SimpleAPIPackage",
    "RepositoryPackage",
    "RepositoryItem",
    # Sync
    "SyncStatusEnum",
    "SyncJobCreate",
    "SyncJobUpdate",
    "SyncJobStatusSchema",
    "SyncJobResponse",
    "SyncJobListResponse",
    # Patch
    "PatchStatusEnum",
    "PatchCreate",
    "PatchPackageResponse",
    "PatchUpdate",
    "PatchResponse",
    "PatchListResponse",
    "PatchGenerateRequest",
    # Config
    "BandersnatchConfig",
    "PluginConfig",
    "BlocklistPluginConfig",
    "AllowlistPluginConfig",
    "PluginConfigs",
    "LoggingConfig",
    "AllowlistItem",
    "BlocklistItem",
    "ConfigResponse",
    "ConfigUpdate",
    "PluginInfo",
    "PluginListResponse",
    "ValidationResponse",
]
