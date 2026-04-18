"""
API endpoints для управления Docker контейнером bandersnatch.

Поддерживает два режима работы:
1. 'wrapper' (по умолчанию) - опосредованное управление через HTTP API wrapper внутри контейнера
2. 'docker' - прямое управление через Docker API (legacy)

Режим определяется переменной окружения BANDERSNATCH_MODE.
"""
import asyncio
import os
import shutil
import mimetypes
import json
import re
from typing import Optional, Dict, Any, List
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect, Query, Response
import structlog
from bs4 import BeautifulSoup

from app.middleware.auth import ActiveUser, AdminUser
from app.config import settings
from app.services.docker_service import docker_service, ContainerStatus, ValidationResult, BANDERSNATCH_MODE
from app.schemas.package import RepositoryPackage, RepositoryItem, SimpleAPIPackage, SimpleAPIFile

logger = structlog.get_logger(__name__)

router = APIRouter()

# =============================================================================
# Mode Information Endpoint
# =============================================================================

@router.get("/mode")
async def get_mode(current_user: ActiveUser):
    """
    Получение текущего режима управления bandersnatch.
    
    Returns:
        Режим работы: 'wrapper' или 'docker'
    """
    return {
        "mode": BANDERSNATCH_MODE,
        "description": "wrapper (HTTP API)" if BANDERSNATCH_MODE == "wrapper" else "docker (Docker SDK)",
    }


# =============================================================================
# Container Management Endpoints
# =============================================================================

@router.get("/status", response_model=Optional[ContainerStatus])
async def get_container_status(current_user: ActiveUser):
    """
    Получение статуса контейнера bandersnatch
    
    Требует аутентификации пользователя.
    """
    logger.debug("Getting container status via async method")
    
    # Используем async метод для получения статуса в wrapper режиме
    if BANDERSNATCH_MODE == "wrapper":
        from app.services.container_manager import container_manager
        container_status = await container_manager.get_status_async()
        logger.debug("Container status received from async method",
                    status=container_status.status if container_status else None,
                    health=container_status.health if container_status else None,
                    error=container_status.error if container_status else None)
    else:
        container_status = docker_service.get_status()
        logger.debug("Container status received from sync method (docker mode)",
                    status=container_status.status if container_status else None)
    
    if container_status is None:
        logger.info("Container status is None")
        return None
    
    return container_status


@router.post("/start", response_model=ContainerStatus)
async def start_container(
    current_user: AdminUser,
    repo_path: Optional[str] = Query(None, description="Путь к репозиторию"),
):
    """
    Запуск контейнера bandersnatch
    
    Требует прав администратора.
    
    Args:
        repo_path: Опциональный путь к репозиторию (переопределяет REPO_PATH и настройки по умолчанию)
    """
    result = await docker_service.start_container(repo_path)
    
    if result.error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.error,
        )
    
    return result


@router.post("/stop", response_model=ContainerStatus)
async def stop_container(
    current_user: AdminUser,
    timeout: int = Query(10, description="Таймаут остановки в секундах"),
):
    """
    Остановка контейнера bandersnatch
    
    Требует прав администратора.
    
    Args:
        timeout: Таймаут остановки в секундах
    """
    result = await docker_service.stop_container(timeout)
    
    if result.error and result.status != "stopped":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.error,
        )
    
    return result


@router.post("/restart", response_model=ContainerStatus)
async def restart_container(
    current_user: AdminUser,
    timeout: int = Query(10, description="Таймаут перезапуска в секундах"),
):
    """
    Перезапуск контейнера bandersnatch
    
    Требует прав администратора.
    
    Args:
        timeout: Таймаут перезапуска в секундах
    """
    result = await docker_service.restart_container(timeout)
    
    if result.error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.error,
        )
    
    return result


@router.delete("/remove")
async def remove_container(current_user: AdminUser):
    """
    Удаление контейнера bandersnatch
    
    Требует прав администратора.
    Контейнер будет остановлен перед удалением.
    """
    success = await docker_service.remove_container()
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не удалось удалить контейнер. Возможно, он не существует.",
        )
    
    return {"message": "Контейнер успешно удален"}


# =============================================================================
# Validation Endpoints
# =============================================================================

@router.get("/validate", response_model=ValidationResult)
async def validate_config(
    current_user: ActiveUser,
    repo_path: Optional[str] = Query(None, description="Путь к репозиторию для проверки"),
):
    """
    Валидация конфигурации для запуска bandersnatch
    
    Проверяет:
    - Доступность Docker daemon
    - Существование директории репозитория
    - Права на запись в директорию
    - Наличие конфигурации bandersnatch
    
    Args:
        repo_path: Опциональный путь к репозиторию для проверки
    """
    return docker_service.validate_config(repo_path)


@router.get("/check")
async def check_docker_availability(current_user: ActiveUser):
    """
    Проверка доступности Docker daemon
    
    Возвращает информацию о Docker хосте и статус подключения.
    """
    return {
        "available": docker_service.is_available,
        "initialized": docker_service._initialized,
    }


# =============================================================================
# Repository Management Endpoints (Simple API Style)
# =============================================================================

def _parse_simple_api_index(index_path: Path) -> tuple[list[str], list[SimpleAPIFile], int | None]:
    """
    Парсинг индексного файла Simple API (HTML или JSON)
    
    Returns:
        (versions, files, last_serial)
    """
    versions = []
    files = []
    last_serial = None
    
    if not index_path.exists():
        return versions, files, last_serial
    
    # Пробуем JSON формат (PEP 691)
    json_path = index_path / "index.v1_json" if index_path.is_dir() else Path(str(index_path).replace(".html", ".v1_json"))
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            versions = data.get("versions", [])
            meta = data.get("meta", {})
            last_serial = meta.get("_last-serial")
            
            for file_data in data.get("files", []):
                files.append(SimpleAPIFile(
                    filename=file_data.get("filename", ""),
                    url=file_data.get("url", ""),
                    hashes=file_data.get("hashes", {}),
                    requires_python=file_data.get("requires-python"),
                    size=file_data.get("size"),
                    upload_time=file_data.get("upload-time"),
                    yanked=file_data.get("yanked", False),
                ))
            return versions, files, last_serial
        except Exception as e:
            logger.warning("Failed to parse JSON index", path=str(json_path), error=str(e))
    
    # Пробуем HTML формат (PEP 503)
    html_path = index_path / "index.html" if index_path.is_dir() else index_path
    if html_path.exists():
        try:
            with open(html_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            soup = BeautifulSoup(content, "html.parser")
            
            # Извлечение ссылок на файлы
            for link in soup.find_all("a", href=True):
                filename = link.get_text(strip=True)
                if filename:
                    # Извлечение версии из имени файла
                    # Формат: package-name-version-...
                    match = re.search(r'-([\d][\w\.\-]*?)(?:\.tar\.gz|\.whl|\.zip)', filename)
                    if match and match.group(1) not in versions:
                        versions.append(match.group(1))
                    
                    # Извлечение атрибутов
                    requires_python = link.get("data-requires-python")
                    
                    files.append(SimpleAPIFile(
                        filename=filename,
                        url=link.get("href", ""),
                        hashes={},
                        requires_python=requires_python,
                    ))
            
            # Извлечение serial из комментария
            serial_match = re.search(r'<!--SERIAL\s+(\d+)-->', content)
            if serial_match:
                last_serial = int(serial_match.group(1))
                
        except Exception as e:
            logger.warning("Failed to parse HTML index", path=str(html_path), error=str(e))
    
    return versions, files, last_serial


def _list_simple_packages(simple_path: Path) -> list[RepositoryPackage]:
    """
    Получение списка пакетов из Simple API директории
    
    Args:
        simple_path: Путь к директории web/simple
    
    Returns:
        Список RepositoryPackage
    """
    packages = []
    
    logger.info(f"=== _list_simple_packages CALLED ===")
    logger.info(f"simple_path: {simple_path}")
    logger.info(f"simple_path.exists(): {simple_path.exists()}")
    
    if not simple_path.exists():
        logger.warning(f"simple_path does not exist: {simple_path}")
        return packages
    
    try:
        dir_list = list(simple_path.iterdir())
        logger.info(f"simple_path contains {len(dir_list)} items")
        logger.info(f"First 20 items: {[item.name for item in dir_list[:20]]}")
        
        for item in simple_path.iterdir():
            if item.is_dir() and not item.name.startswith("."):
                # Пропускаем служебные директории
                if item.name in ("index", "local-stats"):
                    logger.debug(f"Skipping service directory: {item.name}")
                    continue
                
                logger.info(f"Processing package directory: {item.name}")
                index_path = item / "index.html"
                logger.info(f"  index_path: {index_path}")
                logger.info(f"  index_path.exists(): {index_path.exists()}")
                
                versions, files, last_serial = _parse_simple_api_index(index_path)
                logger.info(f"  Found {len(versions)} versions, {len(files)} files")
                
                # Вычисление общего размера файлов
                total_size = sum(f.size or 0 for f in files)
                
                packages.append(RepositoryPackage(
                    name=item.name,
                    path=f"web/simple/{item.name}",
                    type="package",
                    versions=versions,
                    files_count=len(files),
                    total_size=total_size,
                    last_serial=last_serial,
                ))
            elif item.is_file() and item.suffix == ".html":
                # Корневой индекс
                logger.debug(f"Skipping root index file: {item.name}")
                continue
                
    except Exception as e:
        logger.error("Error listing simple packages", path=str(simple_path), error=str(e), exc_info=True)
    
    logger.info(f"=== _list_simple_packages RETURNING {len(packages)} packages ===")
    return packages


@router.get("/repository/list")
async def list_repository(
    current_user: ActiveUser,
    path: Optional[str] = Query(None, description="Путь относительно корня репозитория"),
    recursive: bool = Query(False, description="Рекурсивный список"),
    simple_api: bool = Query(True, description="Использовать Simple API стиль отображения"),
):
    """
    Список пакетов и файлов в репозитории
    
    При simple_api=True отображает пакеты в стиле PyPI Simple API:
    - Группировка по пакетам
    - Отображение версий и файлов для каждого пакета
    
    Args:
        path: Путь относительно корня репозитория
        recursive: Рекурсивный список
        simple_api: Использовать Simple API стиль
    """
    # Приоритет путей: MIRROR_PATH > PYPI_MIRROR_PATH > settings.PYPI_MIRROR_PATH
    import os
    mirror_path_env = os.environ.get("MIRROR_PATH")
    pypi_mirror_path_env = os.environ.get("PYPI_MIRROR_PATH")
    
    logger.info("=== REPOSITORY PATH DEBUG ===")
    logger.info(f"MIRROR_PATH env: {mirror_path_env}")
    logger.info(f"PYPI_MIRROR_PATH env: {pypi_mirror_path_env}")
    logger.info(f"settings.PYPI_MIRROR_PATH: {settings.PYPI_MIRROR_PATH}")
    
    repo_path_env = mirror_path_env or pypi_mirror_path_env
    repo_path = Path(repo_path_env) if repo_path_env else Path(settings.PYPI_MIRROR_PATH or "./packages")
    
    # Для относительных путей используем рабочую директорию
    if not repo_path.is_absolute():
        repo_path = Path.cwd() / repo_path
    
    logger.info(f"Final repo_path: {repo_path}")
    logger.info(f"repo_path.exists(): {repo_path.exists()}")
    if repo_path.exists():
        try:
            children = list(repo_path.iterdir())[:10]
            logger.info(f"First 10 children: {[c.name for c in children]}")
        except Exception as e:
            logger.error(f"Error listing repo_path: {e}")
    
    logger.debug("Repository list requested", repo_path=str(repo_path), path=path, recursive=recursive, simple_api=simple_api)
    
    if path:
        target_path = repo_path / path
        # Проверка на выход за пределы корня
        try:
            target_path.relative_to(repo_path)
        except ValueError:
            logger.warning("Path traversal attempt detected", path=path)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Путь выходит за пределы репозитория",
            )
    else:
        target_path = repo_path
    
    logger.debug("Target path resolved", target_path=str(target_path), exists=target_path.exists())
    
    if not target_path.exists():
        logger.warning("Repository path does not exist", path=str(target_path))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Путь не существует: {target_path}",
        )
    
    # Если включен Simple API режим и путь указывает на web/simple или корень
    if simple_api:
        simple_path = target_path / "web" / "simple"
        logger.info(f"=== SIMPLE API PATH CHECK ===")
        logger.info(f"target_path: {target_path}")
        logger.info(f"simple_path (target/web/simple): {simple_path}")
        logger.info(f"simple_path.exists(): {simple_path.exists()}")
        
        if not simple_path.exists():
            # Пробуем использовать target_path если это уже simple директория
            has_index_html = (target_path / "index.html").exists()
            has_index_v1_json = (target_path / "index.v1_json").exists()
            logger.info(f"target_path/index.html exists: {has_index_html}")
            logger.info(f"target_path/index.v1_json exists: {has_index_v1_json}")
            
            if has_index_html or has_index_v1_json:
                logger.info("Using target_path as simple directory")
                simple_path = target_path
            else:
                # Если web/simple не существует, все равно пытаемся найти simple
                alt_simple = repo_path / "web" / "simple"
                logger.info(f"alt_simple (repo_path/web/simple): {alt_simple}")
                logger.info(f"alt_simple.exists(): {alt_simple.exists()}")
                
                if alt_simple.exists():
                    logger.info("Using alternative simple path", alt_simple=str(alt_simple))
                    simple_path = alt_simple
                else:
                    logger.warning("Simple API directory not found", target_path=str(target_path))
                    # Возвращаем пустой список пакетов
                    return {
                        "path": str(target_path.relative_to(repo_path)) if target_path != repo_path else "",
                        "items": [],
                        "total": 0,
                        "simple_api": True,
                        "message": "Simple API директория не найдена. Убедитесь, что bandersnatch выполнил синхронизацию.",
                    }
        
        if simple_path.exists():
            packages = _list_simple_packages(simple_path)
            
            items = [
                RepositoryItem(
                    name=p.name,
                    path=p.path,
                    type=p.type,
                    versions=p.versions,
                    files_count=p.files_count,
                    total_size=p.total_size,
                    last_serial=p.last_serial,
                )
                for p in packages
            ]
            
            # Сортировка по имени пакета
            items.sort(key=lambda x: x.name.lower())
            
            return {
                "path": str(target_path.relative_to(repo_path)) if target_path != repo_path else "",
                "items": [i.model_dump() for i in items],
                "total": len(items),
                "simple_api": True,
            }
    
    # Старый режим для совместимости
    items = []
    
    if recursive:
        logger.debug("Walking repository tree recursively", root=str(target_path))
        for root, dirs, files in os.walk(target_path):
            rel_root = Path(root).relative_to(repo_path)
            for d in dirs:
                dir_path = rel_root / d
                items.append({
                    "name": d,
                    "path": str(dir_path),
                    "type": "directory",
                })
            for f in files:
                file_path = rel_root / f
                full_path = repo_path / file_path
                items.append({
                    "name": f,
                    "path": str(file_path),
                    "type": "file",
                    "size": full_path.stat().st_size if full_path.exists() else 0,
                })
    else:
        try:
            logger.debug("Listing directory contents", path=str(target_path))
            for item in target_path.iterdir():
                if item.is_dir():
                    items.append({
                        "name": item.name,
                        "path": str(item.relative_to(repo_path)),
                        "type": "directory",
                    })
                else:
                    items.append({
                        "name": item.name,
                        "path": str(item.relative_to(repo_path)),
                        "type": "file",
                        "size": item.stat().st_size,
                    })
            logger.debug("Directory listing complete", item_count=len(items))
        except PermissionError:
            logger.error("Permission denied reading directory", path=str(target_path))
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нет прав на чтение директории",
            )
        except Exception as e:
            logger.error("Error listing directory", path=str(target_path), error=str(e))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Ошибка чтения директории: {str(e)}",
            )
    
    return {
        "path": str(target_path.relative_to(repo_path)),
        "items": items,
        "total": len(items),
        "simple_api": False,
    }


@router.get("/repository/info")
async def get_repository_info(
    current_user: ActiveUser,
    path: str = Query(..., description="Путь к файлу или директории"),
):
    """
    Информация о файле или директории в репозитории
    
    Args:
        path: Путь относительно корня репозитория
    """
    # Используем MIRROR_PATH внутри Docker контейнера, PYPI_MIRROR_PATH для локальной разработки
    import os
    repo_path = Path(os.environ.get("MIRROR_PATH") or settings.MIRROR_PATH or "/opt/packages")
    
    logger.debug("Repository info requested", path=path, repo_path=str(repo_path))
    target_path = repo_path / path
    
    # Проверка на выход за пределы корня
    try:
        target_path.relative_to(repo_path)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Путь выходит за пределы репозитория",
        )
    
    if not target_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Файл или директория не найдены",
        )
    
    if target_path.is_dir():
        stat = target_path.stat()
        return {
            "name": target_path.name,
            "path": str(target_path.relative_to(repo_path)),
            "type": "directory",
            "created": stat.st_ctime,
            "modified": stat.st_mtime,
        }
    else:
        stat = target_path.stat()
        return {
            "name": target_path.name,
            "path": str(target_path.relative_to(repo_path)),
            "type": "file",
            "size": stat.st_size,
            "created": stat.st_ctime,
            "modified": stat.st_mtime,
        }


@router.get("/repository/download")
async def download_file(
    current_user: ActiveUser,
    path: str = Query(..., description="Путь к файлу"),
):
    """
    Скачивание файла из репозитория
    
    Args:
        path: Путь к файлу относительно корня репозитория
    """
    # Используем MIRROR_PATH внутри Docker контейнера, PYPI_MIRROR_PATH для локальной разработки
    import os
    repo_path = Path(os.environ.get("MIRROR_PATH") or settings.MIRROR_PATH or "/opt/packages")
    
    logger.debug("File download requested", path=path, repo_path=str(repo_path))
    target_path = repo_path / path
    
    # Проверка на выход за пределы корня
    try:
        target_path.relative_to(repo_path)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Путь выходит за пределы репозитория",
        )
    
    if not target_path.exists() or not target_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Файл не найден",
        )
    
    # Определение MIME типа
    mime_type, _ = mimetypes.guess_type(str(target_path))
    mime_type = mime_type or "application/octet-stream"
    
    logger.debug("File found, preparing for download", target_path=str(target_path), size=target_path.stat().st_size if target_path.exists() else 0)
    
    with open(target_path, "rb") as f:
        content = f.read()
    
    logger.info("File downloaded successfully", path=path, size=len(content))
    
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{target_path.name}"',
        },
    )


@router.delete("/repository/delete")
async def delete_file(
    current_user: AdminUser,
    path: str = Query(..., description="Путь к файлу или директории"),
):
    """
    Удаление файла или директории из репозитория
    
    Требует прав администратора.
    
    Args:
        path: Путь к файлу или директории относительно корня репозитория
    """
    # Используем MIRROR_PATH внутри Docker контейнера, PYPI_MIRROR_PATH для локальной разработки
    import os
    repo_path = Path(os.environ.get("MIRROR_PATH") or settings.MIRROR_PATH or "/opt/packages")
    
    logger.info("Repository delete requested", path=path, repo_path=str(repo_path))
    target_path = repo_path / path
    
    # Проверка на выход за пределы корня
    try:
        target_path.relative_to(repo_path)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Путь выходит за пределы репозитория",
        )
    
    if not target_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Файл или директория не найдены",
        )
    
    try:
        if target_path.is_dir():
            logger.info("Removing directory", path=str(target_path))
            shutil.rmtree(target_path)
        else:
            logger.info("Removing file", path=str(target_path))
            target_path.unlink()
        logger.info("Repository item deleted successfully", path=path)
    except Exception as e:
        logger.error("Error deleting repository item", path=path, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ошибка удаления: {str(e)}",
        )
    
    return {"message": "Успешно удалено"}


# =============================================================================
# Simple API Package Endpoints
# =============================================================================

@router.get("/repository/package/{package_name}")
async def get_package_info(
    current_user: ActiveUser,
    package_name: str,
):
    """
    Получение информации о пакете в стиле Simple API
    
    Args:
        package_name: Имя пакета
    """
    import os
    repo_path = Path(os.environ.get("MIRROR_PATH") or settings.MIRROR_PATH or "/opt/packages")
    simple_path = repo_path / "web" / "simple" / package_name
    
    logger.debug("Package info requested", package=package_name, simple_path=str(simple_path))
    
    if not simple_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Пакет '{package_name}' не найден",
        )
    
    versions, files, last_serial = _parse_simple_api_index(simple_path)
    
    # Вычисление статистики
    total_size = sum(f.size or 0 for f in files)
    file_types = {}
    for f in files:
        if f.filename.endswith(".whl"):
            file_types["wheel"] = file_types.get("wheel", 0) + 1
        elif f.filename.endswith(".tar.gz"):
            file_types["sdist"] = file_types.get("sdist", 0) + 1
        elif f.filename.endswith(".zip"):
            file_types["zip"] = file_types.get("zip", 0) + 1
        else:
            file_types["other"] = file_types.get("other", 0) + 1
    
    return {
        "name": package_name,
        "path": f"web/simple/{package_name}",
        "type": "package",
        "versions": versions,
        "versions_count": len(versions),
        "files": [f.model_dump() for f in files],
        "files_count": len(files),
        "total_size": total_size,
        "file_types": file_types,
        "last_serial": last_serial,
    }


@router.get("/repository/package/{package_name}/files")
async def get_package_files(
    current_user: ActiveUser,
    package_name: str,
    version: Optional[str] = Query(None, description="Фильтр по версии"),
):
    """
    Получение списка файлов пакета
    
    Args:
        package_name: Имя пакета
        version: Опциональный фильтр по версии
    """
    import os
    repo_path = Path(os.environ.get("MIRROR_PATH") or settings.MIRROR_PATH or "/opt/packages")
    simple_path = repo_path / "web" / "simple" / package_name
    
    if not simple_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Пакет '{package_name}' не найден",
        )
    
    versions, files, last_serial = _parse_simple_api_index(simple_path)
    
    # Фильтрация по версии если указана
    if version:
        files = [f for f in files if version in f.filename]
    
    return {
        "package": package_name,
        "version": version,
        "files": [f.model_dump() for f in files],
        "total": len(files),
    }


# =============================================================================
# WebSocket Endpoints
# =============================================================================

@router.websocket("/ws/logs")
async def websocket_logs(
    websocket: WebSocket,
    follow: bool = Query(True, description="Следовать за новыми записями"),
    tail: int = Query(100, description="Количество строк для начальной загрузки"),
):
    """
    WebSocket для потоковой передачи логов контейнера
    
    Args:
        follow: Следовать за новыми записями
        tail: Количество строк для начальной загрузки
    """
    await websocket.accept()
    
    try:
        async for line in docker_service.stream_logs(follow=follow, tail=tail):
            try:
                await websocket.send_json({
                    "type": "log",
                    "data": line,
                })
            except WebSocketDisconnect:
                break
            except Exception as e:
                logger.error("WebSocket send error", error=str(e))
                break
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error("WebSocket error", error=str(e))
        try:
            await websocket.send_json({
                "type": "error",
                "data": str(e),
            })
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


@router.websocket("/ws/status")
async def websocket_status(
    websocket: WebSocket,
    interval: int = Query(5, description="Интервал обновления в секундах"),
):
    """
    WebSocket для потоковой передачи статуса контейнера
    
    Args:
        interval: Интервал обновления в секундах (1-60)
    """
    await websocket.accept()
    
    # Ограничение интервала
    interval = max(1, min(60, interval))
    
    try:
        while True:
            status_data = docker_service.get_status()
            
            if status_data:
                await websocket.send_json({
                    "type": "status",
                    "data": {
                        "container_id": status_data.container_id,
                        "name": status_data.name,
                        "status": status_data.status,
                        "image": status_data.image,
                        "health": status_data.health,
                        "error": status_data.error,
                    },
                })
            else:
                await websocket.send_json({
                    "type": "status",
                    "data": None,
                })
            
            await asyncio.sleep(interval)
            
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error("WebSocket status error", error=str(e))
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


# =============================================================================
# Auto-start Endpoint
# =============================================================================

@router.post("/auto-start")
async def auto_start_container(current_user: AdminUser):
    """
    Автоматический запуск контейнера при инициализации
    
    Проверяет наличие корректной конфигурации и переменной окружения REPO_PATH.
    Требует прав администратора.
    """
    result = await docker_service.auto_start()
    
    if result is None:
        return {
            "status": "skipped",
            "message": "Автозапуск не выполнен (Docker недоступен или конфигурация не валидна)",
        }
    
    if result.error:
        return {
            "status": "error",
            "message": result.error,
        }
    
    return {
        "status": "started" if result.status == "running" else "already_running",
        "container_id": result.container_id,
        "name": result.name,
    }
