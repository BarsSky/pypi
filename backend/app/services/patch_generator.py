"""
Сервис генерации патчей
"""
import asyncio
import json
import subprocess
import tarfile
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
import structlog

from app.config import settings
from app.database import async_session_maker
from app.models.patch import Patch, PatchStatus, PatchPackage
from app.models.package import Package, PackageVersion
from app.services.package_resolver import PackageResolver
from sqlalchemy import select

logger = structlog.get_logger(__name__)


class PatchGenerator:
    """Сервис для генерации патчей"""
    
    def __init__(
        self,
        mirror_path: Optional[str] = None,
        output_path: Optional[str] = None,
    ):
        self.mirror_path = Path(mirror_path or settings.MIRROR_PATH)
        self.output_path = Path(output_path or settings.PATCH_OUTPUT_PATH)
        self.resolver = PackageResolver()
    
    async def generate_patch(
        self,
        patch_id: str,
        packages: List[str],
        time_window: int = 24,
        include_dependencies: bool = True,
    ) -> None:
        """
        Генерация патча.
        
        Args:
            patch_id: UUID патча в БД
            packages: Список имен пакетов
            time_window: Временное окно в часах
            include_dependencies: Включать ли зависимости
        """
        import uuid
        from sqlalchemy import select
        
        patch_uuid = uuid.UUID(patch_id)
        
        async with async_session_maker() as db:
            # Обновление статуса
            result = await db.execute(select(Patch).where(Patch.id == patch_uuid))
            patch = result.scalar_one_or_none()
            
            if not patch:
                logger.error("Patch not found", patch_id=patch_id)
                return
            
            patch.status = PatchStatus.GENERATING
            await db.commit()
        
        try:
            logger.info("Starting patch generation", patch_id=patch_id, packages=packages)
            
            # 1. Разрешение зависимостей
            all_packages: Set[str] = set(packages)
            
            if include_dependencies and packages:
                resolved = await self.resolver.resolve_all(packages)
                all_packages.update(resolved)
            
            logger.info("Resolved packages", total=len(all_packages))
            
            # 2. Поиск файлов пакетов в зеркале
            found_files = await self._find_package_files(all_packages, time_window)
            
            logger.info("Found package files", count=len(found_files))
            
            # 3. Создание архива
            archive_path = await self._create_archive(found_files, patch.name)
            
            # 4. Генерация манифеста
            manifest = await self._generate_manifest(found_files, patch)
            
            # 5. Обновление БД
            async with async_session_maker() as db:
                result = await db.execute(select(Patch).where(Patch.id == patch_uuid))
                patch = result.scalar_one_or_none()
                
                if patch:
                    patch.status = PatchStatus.COMPLETED
                    patch.completed_at = datetime.utcnow()
                    patch.archive_path = str(archive_path)
                    patch.archive_size = archive_path.stat().st_size if archive_path.exists() else 0
                    patch.metadata_ = manifest
                    
                    # Сохранение связей с пакетами
                    for file_info in found_files:
                        # Поиск версии пакета в БД
                        pkg_result = await db.execute(
                            select(Package).where(Package.name == file_info["name"])
                        )
                        pkg = pkg_result.scalar_one_or_none()
                        
                        if pkg:
                            version_result = await db.execute(
                                select(PackageVersion)
                                .where(PackageVersion.package_id == pkg.id)
                                .where(PackageVersion.version == file_info.get("version", ""))
                            )
                            pkg_version = version_result.scalar_one_or_none()
                            
                            if pkg_version:
                                patch_package = PatchPackage(
                                    patch_id=patch.id,
                                    package_version_id=pkg_version.id,
                                    source=file_info.get("source", "direct"),
                                )
                                db.add(patch_package)
                    
                    await db.commit()
            
            logger.info("Patch generation completed", patch_id=patch_id, archive=str(archive_path))
            
        except Exception as e:
            logger.exception("Patch generation failed", patch_id=patch_id, error=str(e))
            
            async with async_session_maker() as db:
                result = await db.execute(select(Patch).where(Patch.id == patch_uuid))
                patch = result.scalar_one_or_none()
                
                if patch:
                    patch.status = PatchStatus.FAILED
                    patch.error_message = str(e)
                    await db.commit()
    
    async def _find_package_files(
        self,
        package_names: Set[str],
        time_window: int,
    ) -> List[Dict[str, Any]]:
        """Поиск файлов пакетов в зеркале"""
        found_files = []
        cutoff_time = datetime.now() - timedelta(hours=time_window)
        
        # Поиск в директории packages
        packages_dir = self.mirror_path / "web" / "packages"
        
        if not packages_dir.exists():
            # Попытка найти в корневой директории
            packages_dir = self.mirror_path / "packages"
        
        if not packages_dir.exists():
            logger.warning("Packages directory not found", path=str(self.mirror_path))
            return found_files
        
        for root, dirs, files in asyncio.get_event_loop().run_in_executor(None, lambda: list(__import__('os').walk(packages_dir))):
            for file in files:
                if file.endswith(('.whl', '.tar.gz', '.zip')):
                    pkg_name = file.split('-')[0].lower()
                    
                    if pkg_name in package_names:
                        file_path = Path(root) / file
                        
                        try:
                            mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                            
                            # Проверка временного окна
                            if mtime >= cutoff_time or not package_names:
                                # Извлечение версии
                                version = self._extract_version(file)
                                
                                found_files.append({
                                    "path": str(file_path),
                                    "filename": file,
                                    "name": pkg_name,
                                    "version": version,
                                    "size": file_path.stat().st_size,
                                    "sha256": self._compute_sha256(file_path),
                                    "source": "mirror",
                                    "mtime": mtime.isoformat(),
                                })
                        except Exception as e:
                            logger.warning("Failed to process file", file=file, error=str(e))
        
        return found_files
    
    async def _create_archive(
        self,
        files: List[Dict[str, Any]],
        patch_name: str,
    ) -> Path:
        """Создание tar.gz архива"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        archive_name = f"{patch_name}_{timestamp}.tar.gz"
        archive_path = self.output_path / archive_name
        
        self.output_path.mkdir(parents=True, exist_ok=True)
        
        with tarfile.open(archive_path, "w:gz") as tar:
            for file_info in files:
                file_path = Path(file_info["path"])
                if file_path.exists():
                    try:
                        arcname = file_path.relative_to(self.mirror_path)
                        tar.add(file_path, arcname=arcname)
                    except Exception as e:
                        logger.warning("Failed to add file to archive", file=file_info["filename"], error=str(e))
        
        logger.info("Archive created", path=str(archive_path))
        
        return archive_path
    
    async def _generate_manifest(
        self,
        files: List[Dict[str, Any]],
        patch: "Patch",
    ) -> Dict[str, Any]:
        """Генерация JSON манифеста"""
        manifest_path = self.output_path / f"{patch.name}_manifest.json"
        
        manifest = {
            "created": datetime.utcnow().isoformat(),
            "patch_name": patch.name,
            "time_window": patch.time_window,
            "include_dependencies": patch.include_dependencies,
            "total_packages": len(files),
            "total_size": sum(f.get("size", 0) for f in files),
            "packages": files,
        }
        
        try:
            with open(manifest_path, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
            
            logger.info("Manifest generated", path=str(manifest_path))
        except Exception as e:
            logger.warning("Failed to write manifest", error=str(e))
        
        return manifest
    
    def _extract_version(self, filename: str) -> str:
        """Извлечение версии из имени файла"""
        # Удаляем расширение
        if filename.endswith('.tar.gz'):
            name = filename[:-7]
        else:
            name = filename.rsplit('.', 1)[0]
        
        # Для wheel: package_name-version-...
        parts = name.split('-')
        if len(parts) >= 2:
            return '-'.join(parts[1:])
        return ''
    
    def _compute_sha256(self, file_path: Path) -> str:
        """Вычисление SHA-256 хэша файла"""
        sha256 = hashlib.sha256()
        
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    sha256.update(chunk)
            return sha256.hexdigest()
        except Exception:
            return ""
