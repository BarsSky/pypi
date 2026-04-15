"""
Сервис разрешения зависимостей пакетов
"""
import aiohttp
from typing import List, Set, Dict, Any, Optional
from packaging.requirements import Requirement
from packaging.version import Version
import structlog

logger = structlog.get_logger(__name__)


class PackageResolver:
    """Сервис для разрешения зависимостей Python пакетов"""
    
    def __init__(self, pypi_api: str = "https://pypi.org/pypi"):
        self.pypi_api = pypi_api
        self._cache: Dict[str, Dict[str, Any]] = {}
    
    async def get_package_info(self, name: str, version: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Получение информации о пакете из PyPI API"""
        cache_key = f"{name}:{version}" if version else name
        
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.pypi_api}/{name}/json"
                if version:
                    url = f"{self.pypi_api}/{name}/{version}/json"
                
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                    if response.status == 200:
                        data = await response.json()
                        self._cache[cache_key] = data
                        return data
        except Exception as e:
            logger.warning("Failed to fetch package info", name=name, version=version, error=str(e))
        
        return None
    
    async def get_dependencies(self, name: str, version: Optional[str] = None) -> List[str]:
        """Получение списка зависимостей пакета"""
        info = await self.get_package_info(name, version)
        
        if not info:
            return []
        
        # Получение зависимостей из info или releases
        if "info" in info and info["info"].get("requires_dist"):
            return info["info"]["requires_dist"]
        
        # Если версия указана, пробуем получить из release
        if version and "releases" in info and version in info["releases"]:
            releases = info["releases"][version]
            if releases and "requires_dist" in releases[0]:
                return releases[0]["requires_dist"] or []
        
        return []
    
    async def resolve_dependencies(
        self,
        packages: List[str],
        max_depth: int = 5,
        current_depth: int = 0,
        resolved: Optional[Set[str]] = None,
    ) -> Set[str]:
        """
        Рекурсивное разрешение зависимостей.
        
        Args:
            packages: Список пакетов для разрешения
            max_depth: Максимальная глубина рекурсии
            current_depth: Текущая глубина
            resolved: Уже разрешенные пакеты
        
        Returns:
            Множество всех пакетов (исходные + зависимости)
        """
        if resolved is None:
            resolved = set()
        
        if current_depth >= max_depth:
            logger.warning("Max dependency depth reached", depth=current_depth)
            return resolved
        
        for package_spec in packages:
            # Парсинг спецификации пакета
            try:
                req = Requirement(package_spec)
                package_name = req.name.lower()
            except Exception:
                # Если не удалось распарсить, используем как есть
                package_name = package_spec.split("==")[0].split(">=")[0].split("<")[0].strip().lower()
            
            if package_name in resolved:
                continue
            
            resolved.add(package_name)
            
            # Получение зависимостей
            deps = await self.get_dependencies(package_name)
            
            if deps:
                # Извлечение имен зависимостей
                dep_names = []
                for dep in deps:
                    try:
                        dep_req = Requirement(dep)
                        dep_names.append(dep_req.name.lower())
                    except Exception:
                        pass
                
                # Рекурсивное разрешение
                await self.resolve_dependencies(
                    dep_names,
                    max_depth=max_depth,
                    current_depth=current_depth + 1,
                    resolved=resolved,
                )
        
        return resolved
    
    async def resolve_all(self, packages: List[str]) -> Set[str]:
        """Полное разрешение зависимостей для списка пакетов"""
        logger.info("Resolving dependencies", packages=packages)
        
        resolved = await self.resolve_dependencies(packages)
        
        logger.info("Dependencies resolved", total=len(resolved))
        
        return resolved
    
    def parse_requirements(self, requirements_text: str) -> List[str]:
        """Парсинг requirements.txt формата"""
        packages = []
        
        for line in requirements_text.strip().split("\n"):
            line = line.strip()
            
            # Пропуск комментариев и пустых строк
            if not line or line.startswith("#"):
                continue
            
            # Пропуск опций pip
            if line.startswith("-"):
                continue
            
            packages.append(line)
        
        return packages
