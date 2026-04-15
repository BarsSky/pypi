import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, Set

class StateManager:
    """
    Управляет состоянием индексации пакетов для обеспечения инкрементальных обновлений.
    Сохраняет mtime индексных файлов и информацию о последних обработанных сессиях логов.
    """

    def __init__(self, state_file: Path):
        self.state_file = state_file
        self.state: Dict[str, Any] = self._load_state()

    def _load_state(self) -> Dict[str, Any]:
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                print(f"⚠️ Ошибка при чтении файла состояния: {e}. Создаем новый.")
        
        return {
            'last_run': None,
            'index_mtimes': {},  # { 'package_name': timestamp }
            'processed_log_lines': 0,
            'version': '1.0'
        }

    def save(self) -> None:
        """Сохраняет текущее состояние в файл."""
        try:
            self.state['last_run'] = datetime.now().isoformat()
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"❌ Ошибка при сохранении состояния: {e}")

    def get_last_mtime(self, package_name: str) -> Optional[float]:
        """Возвращает сохраненный mtime для пакета."""
        return self.state.get('index_mtimes', {}).get(package_name)

    def update_mtime(self, package_name: str, mtime: float) -> None:
        """Обновляет mtime для пакета в состоянии."""
        if 'index_mtimes' not in self.state:
            self.state['index_mtimes'] = {}
        self.state['index_mtimes'][package_name] = mtime

    def is_index_updated(self, package_name: str, current_mtime: float) -> bool:
        """Проверяет, изменился ли индекс с момента последнего запуска."""
        last_mtime = self.get_last_mtime(package_name)
        if last_mtime is None:
            return True
        return current_mtime > last_mtime

    def get_last_run(self) -> Optional[str]:
        """Возвращает время последнего запуска."""
        return self.state.get('last_run')
