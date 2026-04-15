"""
Роутер управления конфигурацией
"""
import configparser
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import HttpUrl

from app.schemas.config import ConfigResponse, ConfigUpdate, BandersnatchConfig, PluginConfig, AllowlistItem, BlocklistItem
from app.middleware.auth import ActiveUser, AdminUser
from app.models.user import User
from app.models.allowlist import AllowlistItem as AllowlistItemModel
from app.models.blocklist import BlocklistItem as BlocklistItemModel
from app.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.config import settings

router = APIRouter()


def parse_bandersnatch_config(config_path: str = settings.BANDERSNATCH_CONFIG_PATH) -> configparser.ConfigParser:
    """Парсинг конфигурации bandersnatch"""
    config = configparser.ConfigParser()
    path = Path(config_path)
    
    if path.exists():
        config.read(path)
    
    return config


def save_bandersnatch_config(config: configparser.ConfigParser, config_path: str = settings.BANDERSNATCH_CONFIG_PATH):
    """Сохранение конфигурации bandersnatch"""
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w') as f:
        config.write(f)


@router.get("", response_model=ConfigResponse)
async def get_config(
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Получить текущую конфигурацию"""
    config = parse_bandersnatch_config()
    
    # Mirror config
    mirror_config = BandersnatchConfig(
        directory=config.get("mirror", "directory", fallback="/srv/pypi/packages"),
        master=HttpUrl(config.get("mirror", "master", fallback="https://pypi.org")),
        workers=config.getint("mirror", "workers", fallback=10),
        timeout=config.getint("mirror", "timeout", fallback=45),
        global_timeout=config.getint("mirror", "global-timeout", fallback=7200),
        stop_on_error=config.getboolean("mirror", "stop-on-error", fallback=False),
        hash_index=config.getboolean("mirror", "hash-index", fallback=False),
        json=config.getboolean("mirror", "json", fallback=False),
    )
    
    # Plugins
    plugins_section = config.get("plugins", "enabled", fallback="")
    enabled_plugins = [p.strip() for p in plugins_section.split() if p.strip()]
    plugin_config = PluginConfig(enabled=enabled_plugins)
    
    # Allowlist
    allowlist_result = await db.execute(select(AllowlistItemModel))
    allowlist = [
        AllowlistItem(
            id=str(item.id),
            package_name=item.package_name,
            version_constraint=item.version_constraint,
            created_at=item.created_at,
        )
        for item in allowlist_result.scalars().all()
    ]
    
    # Blocklist
    blocklist_result = await db.execute(select(BlocklistItemModel))
    blocklist = [
        BlocklistItem(
            id=str(item.id),
            package_name=item.package_name,
            reason=item.reason,
            created_at=item.created_at,
        )
        for item in blocklist_result.scalars().all()
    ]
    
    return ConfigResponse(
        mirror=mirror_config,
        plugins=plugin_config,
        allowlist=allowlist,
        blocklist=blocklist,
    )


@router.put("", response_model=ConfigResponse)
async def update_config(
    config_update: ConfigUpdate,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Обновить конфигурацию (только admin)"""
    config = parse_bandersnatch_config()
    
    if config_update.mirror:
        if not config.has_section("mirror"):
            config.add_section("mirror")
        
        config.set("mirror", "directory", config_update.mirror.directory)
        config.set("mirror", "master", str(config_update.mirror.master))
        config.set("mirror", "workers", str(config_update.mirror.workers))
        config.set("mirror", "timeout", str(config_update.mirror.timeout))
        config.set("mirror", "global-timeout", str(config_update.mirror.global_timeout))
        config.set("mirror", "stop-on-error", str(config_update.mirror.stop_on_error))
        config.set("mirror", "hash-index", str(config_update.mirror.hash_index))
        config.set("mirror", "json", str(config_update.mirror.json))
    
    if config_update.plugins:
        if not config.has_section("plugins"):
            config.add_section("plugins")
        
        plugins_str = "\n    ".join(config_update.plugins.enabled)
        config.set("plugins", "enabled", f"\n    {plugins_str}\n")
    
    save_bandersnatch_config(config)
    
    # Рекурсивный вызов для получения обновленной конфигурации
    return await get_config(current_user, db)


@router.post("/validate")
async def validate_config(
    config_update: ConfigUpdate,
    current_user: User = Depends(AdminUser),
):
    """Валидировать конфигурацию (только admin)"""
    errors = []
    
    if config_update.mirror:
        if config_update.mirror.workers < 1 or config_update.mirror.workers > 50:
            errors.append("workers must be between 1 and 50")
        if config_update.mirror.timeout < 10 or config_update.mirror.timeout > 300:
            errors.append("timeout must be between 10 and 300")
        if "pypi.org" not in str(config_update.mirror.master):
            errors.append("master must be a PyPI URL")
    
    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }


@router.get("/allowlist", response_model=List[AllowlistItem])
async def get_allowlist(
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Получить allowlist"""
    result = await db.execute(select(AllowlistItemModel))
    items = result.scalars().all()
    
    return [
        AllowlistItem(
            id=str(item.id),
            package_name=item.package_name,
            version_constraint=item.version_constraint,
            created_at=item.created_at,
        )
        for item in items
    ]


@router.post("/allowlist", response_model=AllowlistItem, status_code=status.HTTP_201_CREATED)
async def add_to_allowlist(
    package_name: str,
    version_constraint: str | None = None,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Добавить в allowlist (только admin)"""
    # Проверка на дубликат
    result = await db.execute(
        select(AllowlistItemModel).where(AllowlistItemModel.package_name == package_name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Package already in allowlist",
        )
    
    item = AllowlistItemModel(
        package_name=package_name,
        version_constraint=version_constraint,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    
    return AllowlistItem(
        id=str(item.id),
        package_name=item.package_name,
        version_constraint=item.version_constraint,
        created_at=item.created_at,
    )


@router.delete("/allowlist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_allowlist(
    item_id: str,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Удалить из allowlist (только admin)"""
    result = await db.execute(select(AllowlistItemModel).where(AllowlistItemModel.id == item_id))
    item = result.scalar_one_or_none()
    
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allowlist item not found",
        )
    
    await db.delete(item)
    await db.commit()
    
    return None


@router.get("/blocklist", response_model=List[BlocklistItem])
async def get_blocklist(
    current_user: User = Depends(ActiveUser),
    db: AsyncSession = Depends(get_db),
):
    """Получить blocklist"""
    result = await db.execute(select(BlocklistItemModel))
    items = result.scalars().all()
    
    return [
        BlocklistItem(
            id=str(item.id),
            package_name=item.package_name,
            reason=item.reason,
            created_at=item.created_at,
        )
        for item in items
    ]


@router.post("/blocklist", response_model=BlocklistItem, status_code=status.HTTP_201_CREATED)
async def add_to_blocklist(
    package_name: str,
    reason: str | None = None,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Добавить в blocklist (только admin)"""
    # Проверка на дубликат
    result = await db.execute(
        select(BlocklistItemModel).where(BlocklistItemModel.package_name == package_name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Package already in blocklist",
        )
    
    item = BlocklistItemModel(
        package_name=package_name,
        reason=reason,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    
    return BlocklistItem(
        id=str(item.id),
        package_name=item.package_name,
        reason=item.reason,
        created_at=item.created_at,
    )


@router.delete("/blocklist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_blocklist(
    item_id: str,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Удалить из blocklist (только admin)"""
    result = await db.execute(select(BlocklistItemModel).where(BlocklistItemModel.id == item_id))
    item = result.scalar_one_or_none()
    
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blocklist item not found",
        )
    
    await db.delete(item)
    await db.commit()
    
    return None
