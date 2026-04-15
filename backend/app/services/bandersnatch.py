"""
Сервис управления bandersnatch
"""
import asyncio
import configparser
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
import structlog

from app.config import settings
from app.models.sync_job import SyncStatus

logger = structlog.get_logger(__name__)


class BandersnatchService:
    """Сервис для управления bandersnatch"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path or settings.BANDERSNATCH_CONFIG_PATH)
        self.process: Optional[subprocess.Popen] = None
        self._running = False
    
    def parse_config(self) -> Dict[str, Any]:
        """Парсинг конфигурации bandersnatch"""
        config = configparser.ConfigParser()
        
        if self.config_path.exists():
            config.read(self.config_path)
        
        result = {
            "mirror": {},
            "plugins": {},
        }
        
        # Mirror section
        if config.has_section("mirror"):
            for key, value in config.items("mirror"):
                result["mirror"][key] = value
        
        # Plugins section
        if config.has_section("plugins"):
            plugins_str = config.get("plugins", "enabled", fallback="")
            result["plugins"]["enabled"] = [p.strip() for p in plugins_str.split() if p.strip()]
        
        # Allowlist section
        if config.has_section("allowlist"):
            packages = config.get("allowlist", "packages", fallback="")
            result["allowlist"] = [p.strip() for p in packages.split() if p.strip()]
        
        # Blocklist section
        if config.has_section("blocklist"):
            platforms = config.get("blocklist", "platforms", fallback="")
            result["blocklist"] = {"platforms": [p.strip() for p in platforms.split() if p.strip()]}
        
        return result
    
    def save_config(self, config_data: Dict[str, Any]) -> None:
        """Сохранение конфигурации bandersnatch"""
        config = configparser.ConfigParser()
        
        # Mirror section
        if "mirror" in config_data:
            config.add_section("mirror")
            for key, value in config_data["mirror"].items():
                config.set("mirror", key, str(value))
        
        # Plugins section
        if "plugins" in config_data:
            config.add_section("plugins")
            enabled = config_data["plugins"].get("enabled", [])
            plugins_str = "\n    ".join(enabled)
            config.set("plugins", "enabled", f"\n    {plugins_str}\n")
        
        # Allowlist section
        if "allowlist" in config_data:
            config.add_section("allowlist")
            packages = "\n    ".join(config_data["allowlist"])
            config.set("allowlist", "packages", f"\n    {packages}\n")
        
        # Blocklist section
        if "blocklist" in config_data:
            config.add_section("blocklist")
            platforms = config_data["blocklist"].get("platforms", [])
            if platforms:
                platforms_str = "\n    ".join(platforms)
                config.set("blocklist", "platforms", f"\n    {platforms_str}\n")
        
        # Запись в файл
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, 'w') as f:
            config.write(f)
        
        logger.info("Bandersnatch config saved", path=str(self.config_path))
    
    async def run_sync(self, job_id: str) -> None:
        """
        Запуск синхронизации bandersnatch.
        Вызывается из Celery задачи.
        """
        from app.database import async_session_maker
        from app.models.sync_job import SyncJob
        
        self._running = True
        log_path = Path(settings.LOG_PATH) / f"bandersnatch-{job_id}.log"
        
        async with async_session_maker() as db:
            # Обновление статуса задания
            result = await db.execute(
                await db.execute(select(SyncJob).where(SyncJob.id == job_id))
            )
            job = result.scalar_one_or_none()
            
            if job:
                job.status = SyncStatus.RUNNING
                job.started_at = datetime.utcnow()
                await db.commit()
        
        try:
            # Запуск bandersnatch
            cmd = [
                "bandersnatch",
                "-c", str(self.config_path),
                "mirror",
                "--force",
            ]
            
            logger.info("Starting bandersnatch sync", job_id=job_id, cmd=cmd)
            
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            
            # Парсинг вывода в реальном времени
            total_downloaded = 0
            
            if self.process.stdout:
                for line in self.process.stdout:
                    if not self._running:
                        self.process.terminate()
                        break
                    
                    # Парсинг прогресса
                    if "Downloading:" in line:
                        total_downloaded += 1
                        
                        # Обновление в БД каждые 10 пакетов
                        if total_downloaded % 10 == 0:
                            async with async_session_maker() as db:
                                result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
                                job = result.scalar_one_or_none()
                                
                                if job:
                                    job.downloaded_packages = total_downloaded
                                    # Извлечение имени текущего пакета
                                    parts = line.split("/")
                                    if parts:
                                        job.current_package = parts[-1].split("-")[0]
                                    await db.commit()
                    
                    logger.debug("Bandersnatch output", line=line.strip())
            
            # Ожидание завершения
            return_code = self.process.wait()
            
            async with async_session_maker() as db:
                result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
                job = result.scalar_one_or_none()
                
                if job:
                    job.completed_at = datetime.utcnow()
                    
                    if return_code == 0:
                        job.status = SyncStatus.COMPLETED
                    else:
                        job.status = SyncStatus.FAILED
                        job.error_message = f"Exit code: {return_code}"
                    
                    await db.commit()
            
            logger.info("Bandersnatch sync completed", job_id=job_id, return_code=return_code)
            
        except Exception as e:
            logger.exception("Bandersnatch sync failed", job_id=job_id, error=str(e))
            
            async with async_session_maker() as db:
                result = await db.execute(select(SyncJob).where(SyncJob.id == job_id))
                job = result.scalar_one_or_none()
                
                if job:
                    job.status = SyncStatus.FAILED
                    job.completed_at = datetime.utcnow()
                    job.error_message = str(e)
                    await db.commit()
        
        finally:
            self._running = False
            self.process = None
    
    async def stop_sync(self) -> None:
        """Остановка текущей синхронизации"""
        if self.process:
            logger.info("Stopping bandersnatch sync")
            self._running = False
            self.process.terminate()
            
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
            
            self.process = None
    
    async def get_status(self) -> Dict[str, Any]:
        """Получение статуса bandersnatch"""
        return {
            "running": self._running,
            "config_path": str(self.config_path),
            "config_exists": self.config_path.exists(),
        }
