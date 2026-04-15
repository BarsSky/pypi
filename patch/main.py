#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт собирает Python-пакеты из зеркала bandersnatch.
ТРИ источника обнаружения + архивация Simple API индексов [1].
С ПРОГРЕСС-БАРОМ для отслеживания статуса.

ОПТИМИЗАЦИЯ: Исключён избыточный поиск файлов в файловой системе.
Вместо os.walk() используются прямые пути из лога bandersnatch.
Улучшение производительности: O(n) → O(1) для доступа к файлам.
"""

import os
import sys
import json
import tarfile
import re
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlparse
from typing import List, Dict, Set, Optional, Any
try:
    from patch.state_manager import StateManager
except ImportError:
    import sys
    from pathlib import Path
    # Добавляем текущую директорию в путь, чтобы импорт работал при запуске из корня
    sys.path.append(str(Path(__file__).parent.parent))
    from patch.state_manager import StateManager

# Попытка импортировать tqdm для красивого прогресс-бара
try:
    from tqdm import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False
    print("⚠️ tqdm не установлен, используем простой прогресс-бар")


# ================= НАСТРОЙКИ =================
HOURS_WINDOW = int(os.environ.get('HOURS_WINDOW', 24))
MIRROR_PATH = Path(os.environ.get('MIRROR_PATH', '/opt/packages'))
LOG_PATH = Path(os.environ.get('LOG_PATH', '/opt/logs/banderlogfile.log'))
OUTPUT_DIR = Path(os.environ.get('OUTPUT_DIR', '/opt/patches'))
STATE_FILE = Path(os.environ.get('STATE_FILE', '/opt/patches/state.json'))
DEBUG_MODE = os.environ.get('DEBUG_MODE', 'true').lower() == 'true'
USE_LOG_PARSER = os.environ.get('USE_LOG_PARSER', 'true').lower() == 'true'
USE_INDEX_FILES = os.environ.get('USE_INDEX_FILES', 'true').lower() == 'true'
ARCHIVE_SIMPLE_API = os.environ.get('ARCHIVE_SIMPLE_API', 'true').lower() == 'true'
SHOW_PROGRESS = os.environ.get('SHOW_PROGRESS', 'true').lower() == 'true'
# Фильтровать только последнюю сессию bandersnatch (по умолчанию True)
LAST_SESSION_ONLY = os.environ.get('LAST_SESSION_ONLY', 'true').lower() == 'true'
# =============================================


class ProgressBar:
    """Простой прогресс-бар если tqdm не доступен"""

    def __init__(self, total: int, desc: str = "Progress"):
        self.total = total
        self.current = 0
        self.desc = desc

    def update(self, n: int = 1) -> None:
        self.current += n
        self._display()

    def _display(self) -> None:
        if self.total == 0:
            return
        percent = (self.current / self.total) * 100
        bar_length = 30
        filled = int(bar_length * self.current / self.total)
        bar = '█' * filled + '░' * (bar_length - filled)
        sys.stdout.write(f'\r{self.desc}: |{bar}| {self.current}/{self.total} ({percent:.1f}%)')
        sys.stdout.flush()

    def close(self) -> None:
        print()  # Новая строка после завершения


def parse_bandersnatch_log(log_path: Path, state_manager: StateManager, hours: Optional[int] = None, last_session_only: bool = True) -> List[Dict[str, Any]]:
    """
    Парсит лог Bandersnatch и извлекает все скачанные пакеты с ПРЯМЫМИ ПУТЯМИ.

    ОПТИМИЗАЦИЯ: Извлекает пути к файлам напрямую из лога, избегая os.walk().
    Фор��ат лога:
      - Downloading: https://files.pythonhosted.org/packages/.../filename.ext
      - Storing index page(s): <pkg> - in /path/to/simple/<pkg>

    ФИЛЬТРАЦИЯ СЕССИИ:
      - Определяет последнюю сессию синхронизации по маркерам инициализации
      - Маркеры: "No status file to move" или "Initialized project plugin"
      - Игнорирует записи из предыдущих запусков bandersnatch
      - Использует только данные последней сессии для формирования log_packages и cached_indexes

    Args:
        log_path: Путь к лог-файлу
        state_manager: Менеджер состояния для отслеживания обработанных строк лога
        hours: Временное окно в часах (None = без ограничений)
        last_session_only: Фильтровать только последнюю сессию (по умолчанию True)

    Returns:
        Список словарей с информацией о пакетах
    """
    packages_from_log: List[Dict[str, Any]] = []
    index_paths_from_log: List[Dict[str, Any]] = []

    if not log_path.exists():
        print(f"⚠️ Лог-файл не найден: {log_path}")
        return packages_from_log

    print(f"📄 Парсинг лога: {log_path}")

    cutoff_time = datetime.now() - timedelta(hours=hours) if hours else None

    # Паттерны для парсинга
    url_pattern = re.compile(r'Downloading:\s+(https?://[^\s]+)')
    time_pattern = re.compile(r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2},\d{3})')
    index_pattern = re.compile(r'Storing index page\(s\):\s+(\S+)\s+-\s+in\s+(/\S+)')
    # Маркеры начала новой сессии (после завершения предыдущей)
    # "No status file to move" или "Initialized project plugin"
    session_start_patterns = [
        re.compile(r'No status file to move'),
        re.compile(r'Initialized project plugin'),
    ]

    # Шаг 1: Находим последнюю сессию (если включена фильтрация)
    session_start_line = 0
    if last_session_only:
        try:
            with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line_num, line in enumerate(f, 1):
                    for pattern in session_start_patterns:
                        if pattern.search(line):
                            session_start_line = line_num
                            break
            if session_start_line > 0:
                print(f"📍 Найдена последняя сессия, начиная с строки {session_start_line}")
        except IOError as e:
            print(f"⚠️ Ошибка поиска сессии: {e}")

    # Шаг 2: Парсим лог (только последнюю сессию если нужно)
    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            
            # Оптимизация: начинаем с последней обработанной строки из состояния
            processed_lines = state_manager.state.get('processed_log_lines', 0)
            
            if SHOW_PROGRESS:
                desc = "📄 Чтение лога" if not last_session_only else f"📄 Чтение сессии (строки {session_start_line}-{len(lines)})"
                iterator = tqdm(enumerate(lines, 1), total=len(lines), desc=desc) if HAS_TQDM else enumerate(lines, 1)
            else:
                iterator = enumerate(lines, 1)

            for line_num, line in iterator:
                # Пропускаем строки до начала последней сессии
                if last_session_only and session_start_line > 0 and line_num < session_start_line:
                    continue
                
                # Пропускаем уже обработанные строки (если не ищем только последнюю сессию)
                if not last_session_only and line_num <= processed_lines:
                    continue

                # Фильтрация по времени
                if cutoff_time:
                    time_match = time_pattern.match(line)
                    if time_match:
                        time_str = time_match.group(1).replace(',', '.')
                        try:
                            line_time = datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S.%f')
                            if line_time < cutoff_time:
                                continue
                        except ValueError:
                            pass

                # Извлечение URL скачанных файлов
                if 'Downloading:' in line:
                    url_match = url_pattern.search(line)
                    if url_match:
                        url = url_match.group(1)
                        parsed = urlparse(url)
                        filename = Path(parsed.path).name

                        if filename.endswith(('.whl', '.tar.gz', '.zip')):
                            # Извлекаем имя пакета из filename
                            pkg_name = filename.split('-')[0]

                            # Формируем путь в зеркале на основе структуры bandersnatch
                            # URL: https://files.pythonhosted.org/packages/ab/cd/ef/filename.ext
                            # Mirror: <mirror_path>/packages/ab/cd/ef/filename.ext
                            # parsed.path = /packages/ab/cd/ef/filename.ext
                            url_path = parsed.path.lstrip('/')  # Убираем ведущий /
                            # url_path = "packages/ab/cd/ef/filename.ext"

                            packages_from_log.append({
                                'url': url,
                                'filename': filename,
                                'name': pkg_name,
                                'extension': filename.split('.')[-1],
                                'line_num': line_num,
                                'source': 'log',
                                'relative_path': url_path,  # Путь относительно mirror_path
                                'session_start': session_start_line
                            })

                # Извлечение путей к Simple API индексам
                if 'Storing index page(s):' in line:
                    index_match = index_pattern.search(line)
                    if index_match:
                        pkg_name = index_match.group(1)
                        index_dir_abs = Path(index_match.group(2))

                        # Преобразуем абсолютный путь в относительный
                        # Лог: /srv/pypi/packages/web/simple/pkg
                        # Нужно: web/simple/pkg (относительно mirror_path)
                        parts = index_dir_abs.parts
                        relative_index_dir = None

                        # Ищем 'packages' в пути и берём всё после него
                        if 'packages' in parts:
                            pkg_idx = parts.index('packages')
                            # parts[pkg_idx:] = ('packages', 'web', 'simple', 'pkg')
                            # Нам нужно 'web/simple/pkg'
                            if len(parts) > pkg_idx + 1:
                                relative_index_dir = Path(*parts[pkg_idx + 1:])  # web/simple/pkg
                            else:
                                relative_index_dir = Path('.')
                        else:
                            relative_index_dir = index_dir_abs

                        # Сохраняем путь к директории индекса
                        index_paths_from_log.append({
                            'name': pkg_name,
                            'index_dir_abs': str(index_dir_abs),
                            'relative_path': str(relative_index_dir),
                            'source': 'log_index',
                            'session_start': session_start_line
                        })

    except IOError as e:
        print(f"❌ Ошибка чтения лога: {e}")
    except Exception as e:
        print(f"❌ Неожиданная ошибка при парсинге: {e}")

    print(f"✅ Из лога найдено URL пакетов: {len(packages_from_log)}")
    print(f"✅ Из лога найдено Simple API индексов: {len(index_paths_from_log)}")

    # Сохраняем данные в объекте для последующего использования
    if index_paths_from_log:
        parse_bandersnatch_log.found_indexes = index_paths_from_log  # type: ignore
        parse_bandersnatch_log.session_start = session_start_line  # type: ignore

    # Сохраняем количество обработанных строк в состоянии
    if lines:
        state_manager.state['processed_log_lines'] = len(lines)

    # Сохраняем пакеты с их относительными путями
    parse_bandersnatch_log.found_packages = packages_from_log  # type: ignore

    return packages_from_log


def scan_index_files(mirror_path: Path, state_manager: StateManager, hours: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Сканирует индексные файлы Simple API для обнаружения пакетов.
    Использует StateManager для инкрементального обнаружения изменений.
    """
    packages_from_index: List[Dict[str, Any]] = []
    # Окно времени остается как дополнительный фильтр, если указано
    cutoff_time = datetime.now() - timedelta(hours=hours) if hours else None

    simple_path = mirror_path / 'web' / 'simple'

    if not simple_path.exists():
        print(f"⚠️ Путь Simple API не найден: {simple_path}")
        return packages_from_index

    print(f"📂 Сканирование индексных файлов: {simple_path}")

    # Проверяем, есть ли кэшированные индексы из лога
    cached_indexes = getattr(parse_bandersnatch_log, 'found_indexes', None)

    index_patterns = ['index.html', 'index.v1_html', 'index.v1_json']
    found_packages: Set[str] = set()

    if cached_indexes and USE_LOG_PARSER:
        print(f"🚀 Используем {len(cached_indexes)} путей из кэша лога")

        for idx_info in cached_indexes:
            pkg_name = idx_info['name']
            if pkg_name in found_packages:
                continue

            relative_path_str = idx_info.get('relative_path', None)
            if relative_path_str:
                index_dir = mirror_path / relative_path_str
            else:
                index_dir_abs = idx_info.get('index_dir_abs', '')
                if index_dir_abs:
                    if index_dir_abs.startswith('/srv/pypi/packages/'):
                        relative = index_dir_abs[len('/srv/pypi/packages/'):]
                        index_dir = mirror_path / relative
                    else:
                        index_dir = Path(index_dir_abs)
                else:
                    index_dir = None

            if index_dir is None or not index_dir.exists():
                continue

            for pattern in index_patterns:
                index_file = index_dir / pattern
                if index_file.exists():
                    try:
                        mtime_ts = index_file.stat().st_mtime
                        mtime = datetime.fromtimestamp(mtime_ts)

                        # Проверка через StateManager (инкрементально)
                        if not state_manager.is_index_updated(pkg_name, mtime_ts):
                            continue

                        if cutoff_time and mtime < cutoff_time:
                            continue

                        found_packages.add(pkg_name)
                        packages_from_index.append({
                            'name': pkg_name,
                            'index_path': index_file,
                            'mtime': mtime,
                            'source': 'log_index'
                        })
                        state_manager.update_mtime(pkg_name, mtime_ts)
                        break
                    except (OSError, ValueError) as e:
                        if DEBUG_MODE:
                            print(f"  ⚠️ Ошибка чтения {index_file}: {e}")
    else:
        # Резервный метод: os.walk()
        total_files = sum(len(files) for _, _, files in os.walk(simple_path))
        progress = tqdm(total=total_files, desc="📂 Сканирование") if (SHOW_PROGRESS and HAS_TQDM) else None
        if not progress and SHOW_PROGRESS:
            progress = ProgressBar(total_files, "📂 Сканирование")

        try:
            for root, dirs, files in os.walk(simple_path):
                for file in files:
                    if file in index_patterns:
                        file_path = Path(root) / file
                        try:
                            mtime_ts = file_path.stat().st_mtime
                            mtime = datetime.fromtimestamp(mtime_ts)
                            package_name = file_path.parent.name

                            if not package_name or package_name == 'simple':
                                continue

                            if not state_manager.is_index_updated(package_name, mtime_ts):
                                continue

                            if cutoff_time and mtime < cutoff_time:
                                continue

                            if package_name not in found_packages:
                                found_packages.add(package_name)
                                packages_from_index.append({
                                    'name': package_name,
                                    'index_path': file_path,
                                    'mtime': mtime,
                                    'source': 'index_file'
                                })
                                state_manager.update_mtime(package_name, mtime_ts)
                        except (OSError, ValueError) as e:
                            if DEBUG_MODE:
                                print(f"  ⚠️ Ошибка чтения {file_path}: {e}")
                    if progress:
                        progress.update(1)
        finally:
            if progress:
                progress.close()

    print(f"✅ Из индексных файлов найдено пакетов: {len(packages_from_index)}")
    return packages_from_index


def find_package_files_in_mirror(mirror_path: Path, package_names: Set[str]) -> List[Dict[str, Any]]:
    """
    Ищет файлы пакетов используя ПРЯМЫЕ ПУТИ из лога.

    ОПТИМИЗАЦИЯ: Вместо os.walk() по всему зеркалу (O(n)),
    используем прямые пути из распарсенного лога (O(1)).

    Args:
        mirror_path: Путь к зеркалу
        package_names: Имена пакетов для поиска

    Returns:
        Список найденных файлов пакетов
    """
    found_files: List[Dict[str, Any]] = []

    # Проверяем, есть ли данные из лога с прямыми путями
    log_packages = getattr(parse_bandersnatch_log, 'found_packages', [])

    if log_packages:
        # Используем прямые пути из лога - мгновенный доступ
        print(f"🚀 Используем {len(log_packages)} прямых путей из лога")

        debug_count = 0
        for pkg_info in log_packages:
            if pkg_info.get('name') not in package_names:
                continue

            # Формируем путь из относительного пути в логе
            # URL: https://files.pythonhosted.org/packages/ab/cd/ef/filename.ext
            # parsed.path = /packages/ab/cd/ef/filename.ext
            # relative_path = "packages/ab/cd/ef/filename.ext"
            relative_path = pkg_info.get('relative_path', '')

            if relative_path:
                # Структура bandersnatch в зеркале:
                # C:\Ollama\pypi\packages\web\packages\ab\cd\ef\filename.ext
                # Монтирование: C:\Ollama\pypi\ → /opt/
                # mirror_path = /opt/packages
                # Файлы: /opt/packages/web/packages/ab/cd/ef/filename.ext
                # Индексы: /opt/packages/web/simple/pkg

                # relative_path = "packages/ab/cd/ef/filename.ext"
                # file_path = mirror_path / 'web' / relative_path
                #           = /opt/packages/web/packages/ab/cd/ef/filename.ext
                file_path = mirror_path / 'web' / relative_path

                if file_path.exists():
                    found_files.append({
                        'path': file_path,
                        'filename': pkg_info['filename'],
                        'name': pkg_info['name'],
                        'extension': pkg_info.get('extension', 'unknown'),
                        'source': 'log_direct',
                        'url': pkg_info.get('url', '')
                    })
                elif DEBUG_MODE and debug_count < 5:
                    # Выводим отладочную информацию для первых 5 файлов
                    print(f"  ⚠️ Файл не найден:")
                    print(f"     Имя: {pkg_info['filename']}")
                    print(f"     URL: {pkg_info.get('url', '')[:80]}...")
                    print(f"     relative_path: {relative_path}")
                    print(f"     file_path: {file_path}")
                    debug_count += 1

        print(f"✅ Найдено файлов пакетов (из лога): {len(found_files)}")
        return found_files

    # Резервный метод: os.walk() если нет данных из лога
    print(f"🔍 Поиск файлов пакетов в зеркале (резервный метод)...")

    total_files = sum(
        len(files) for root, dirs, files in os.walk(mirror_path)
        if not any(x in root for x in ['.git', 'status'])
    )

    if SHOW_PROGRESS:
        progress = tqdm(total=total_files, desc="🔍 Поиск пакетов") if HAS_TQDM else ProgressBar(total_files, "🔍 Поиск пакетов")
    else:
        progress = None

    try:
        for root, dirs, files in os.walk(mirror_path):
            if any(x in root for x in ['.git', 'status']):
                if progress:
                    progress.update(len(files))
                continue

            for file in files:
                if file.endswith(('.whl', '.tar.gz', '.zip')):
                    pkg_name = file.split('-')[0]
                    if pkg_name in package_names:
                        file_path = Path(root) / file
                        try:
                            found_files.append({
                                'path': file_path,
                                'filename': file,
                                'name': pkg_name,
                                'extension': file.split('.')[-1],
                                'source': 'mirror_scan'
                            })
                        except (OSError, ValueError) as e:
                            if DEBUG_MODE:
                                print(f"  ⚠️ Ошибка {file_path}: {e}")

                if progress:
                    progress.update(1)
    finally:
        if progress:
            progress.close()

    print(f"✅ Найдено файлов пакетов: {len(found_files)}")
    return found_files


def find_simple_api_indexes(mirror_path: Path, package_names: Set[str]) -> List[Dict[str, Any]]:
    """
    Находит индексные файлы Simple API для указанных пакетов.
    Формат: /web/simple/<package_name>/index.* [1]

    ОПТИМИЗАЦИЯ: Прямой доступ к путям вместо поиска.
    """
    index_files: List[Dict[str, Any]] = []
    simple_path = mirror_path / 'web' / 'simple'

    if not simple_path.exists():
        print(f"⚠️ Simple API не найден: {simple_path}")
        return index_files

    # Проверяем кэшированные индексы из лога
    cached_indexes = getattr(parse_bandersnatch_log, 'found_indexes', None)

    if cached_indexes:
        # Используем прямые пути из лога, преобразуя их относительно mirror_path
        index_patterns = ['index.html', 'index.v1_html', 'index.v1_json']

        if SHOW_PROGRESS:
            iterator = tqdm(cached_indexes, desc="🌐 Проверка индексов") if HAS_TQDM else cached_indexes
        else:
            iterator = cached_indexes

        for idx_info in iterator:
            pkg_name = idx_info['name']
            if pkg_name not in package_names:
                continue

            # Преобразуем относительный путь из лога в абсолютный
            relative_path = idx_info.get('relative_path', None)
            if relative_path:
                # Лог: /srv/pypi/packages/web/simple/pkg -> packages/web/simple/pkg
                # Mirror: /opt/packages/web/simple/pkg
                index_dir = mirror_path / relative_path
            else:
                # Резерв: используем абсолютный путь напрямую (может не совпадать)
                index_dir = idx_info.get('index_dir')

            if index_dir is None or not index_dir.exists():
                continue

            # Проверяем существование и читаем файлы индексов
            for index_file in index_patterns:
                index_path = index_dir / index_file
                if index_path.exists():
                    index_files.append({
                        'path': index_path,
                        'filename': index_file,
                        'name': pkg_name,
                        'type': 'simple_api_index',
                        'source': 'log_index'
                    })
                    break  # Один индекс на пакет достаточно
    else:
        # Резервный метод: прямой доступ по именам пакетов
        print(f"🔍 Поиск Simple API индексов для {len(package_names)} пакетов...")

        index_patterns = ['index.html', 'index.v1_html', 'index.v1_json']

        if SHOW_PROGRESS:
            iterator = tqdm(package_names, desc="🌐 Поиск индексов") if HAS_TQDM else package_names
        else:
            iterator = package_names

        for pkg_name in iterator:
            pkg_index_path = simple_path / pkg_name
            if pkg_index_path.exists():
                for index_file in index_patterns:
                    index_path = pkg_index_path / index_file
                    if index_path.exists():
                        index_files.append({
                            'path': index_path,
                            'filename': index_file,
                            'name': pkg_name,
                            'type': 'simple_api_index',
                            'source': 'simple_api'
                        })
                        break

    print(f"✅ Найдено Simple API индексов: {len(index_files)}")
    return index_files


def scan_all_packages_by_mtime(mirror_path: Path, hours: int) -> List[Dict[str, Any]]:
    """Резервный метод: поиск по времени модификации файлов"""
    cutoff_time = datetime.now() - timedelta(hours=hours)
    packages: List[Dict[str, Any]] = []

    print(f"🔍 Сканирование по mtime (резервный метод)...")

    total_files = sum(
        len(files) for root, dirs, files in os.walk(mirror_path)
        if not any(x in root for x in ['.git', 'status'])
    )

    if SHOW_PROGRESS:
        progress = tqdm(total=total_files, desc="🔍 Сканирование mtime") if HAS_TQDM else ProgressBar(total_files, "🔍 Сканирование mtime")
    else:
        progress = None

    try:
        for root, dirs, files in os.walk(mirror_path):
            if any(x in root for x in ['.git', 'status']):
                if progress:
                    progress.update(len(files))
                continue

            for file in files:
                if file.endswith(('.whl', '.tar.gz', '.zip')):
                    file_path = Path(root) / file
                    try:
                        mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                        if mtime >= cutoff_time:
                            packages.append({
                                'path': file_path,
                                'filename': file,
                                'name': file.split('-')[0],
                                'mtime': mtime,
                                'extension': file.split('.')[-1],
                                'source': 'mtime'
                            })
                    except (OSError, ValueError):
                        continue

                if progress:
                    progress.update(1)
    finally:
        if progress:
            progress.close()

    return packages


def create_archive_with_manifest(
    files: List[Dict[str, Any]],
    output_path: Path,
    mirror_path: Path,
    source: str = "mixed",
    simple_indexes: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """Создаёт архив с подробным манифестом + Simple API индексы"""
    print(f"📦 Создание архива: {output_path}")

    manifest_data: Dict[str, Any] = {
        'created': datetime.now().isoformat(),
        'hours_window': HOURS_WINDOW,
        'source': source,
        'total_packages': len(files),
        'total_indexes': len(simple_indexes) if simple_indexes else 0,
        'is_incremental': True,
        'packages': []
    }

    total_size = 0
    archived_count = 0

    # Общее количество элементов для архивации
    total_items = len(files) + (len(simple_indexes) if simple_indexes and ARCHIVE_SIMPLE_API else 0)

    if SHOW_PROGRESS:
        progress = tqdm(total=total_items, desc="📦 Архивация") if HAS_TQDM else ProgressBar(total_items, "📦 Архивация")
    else:
        progress = None

    try:
        with tarfile.open(output_path, "w:gz") as tar:
            # 1. Добавляем файлы пакетов
            for pkg_info in files:
                if 'path' not in pkg_info:
                    if progress:
                        progress.update(1)
                    continue

                file_path = pkg_info['path']
                if isinstance(file_path, str):
                    file_path = Path(file_path)

                if not file_path.exists():
                    if DEBUG_MODE:
                        print(f"  ⚠️ Файл не найден: {file_path}")
                    if progress:
                        progress.update(1)
                    continue

                # Верификация файла (проверка на нулевой размер)
                try:
                    if file_path.stat().st_size == 0:
                        print(f"  ⚠️ Пропуск пустого файла: {file_path}")
                        if progress:
                            progress.update(1)
                        continue
                except OSError as e:
                    print(f"  ⚠️ Ошибка доступа к файлу {file_path}: {e}")
                    if progress:
                        progress.update(1)
                    continue

                try:
                    arcname = file_path.relative_to(mirror_path)
                    tar.add(file_path, arcname=arcname)

                    file_size = file_path.stat().st_size
                    total_size += file_size
                    archived_count += 1

                    # Вычисляем хэш файла для верификации на стороне получателя
                    sha256_hash = ""
                    try:
                        with open(file_path, "rb") as f:
                            sha256_hash = hashlib.sha256(f.read()).hexdigest()
                    except OSError:
                        pass

                    manifest_data['packages'].append({
                        'name': pkg_info['name'],
                        'filename': pkg_info['filename'],
                        'file': str(arcname),
                        'size': file_size,
                        'sha256': sha256_hash,
                        'extension': pkg_info.get('extension', 'unknown'),
                        'url': pkg_info.get('url', ''),
                        'source': pkg_info.get('source', 'unknown'),
                        'type': 'package'
                    })
                except (OSError, ValueError) as e:
                    print(f"  ⚠️ Пропущен {pkg_info['filename']}: {e}")

                if progress:
                    progress.update(1)

            # 2. Добавляем Simple API индексы
            if simple_indexes and ARCHIVE_SIMPLE_API:
                for idx_info in simple_indexes:
                    if 'path' not in idx_info:
                        if progress:
                            progress.update(1)
                        continue

                    file_path = idx_info['path']
                    if isinstance(file_path, str):
                        file_path = Path(file_path)

                    if not file_path.exists():
                        if DEBUG_MODE:
                            print(f"  ⚠️ Индекс не найден: {file_path}")
                        if progress:
                            progress.update(1)
                        continue

                    # Верификация индекса
                    try:
                        if file_path.stat().st_size == 0:
                            print(f"  ⚠️ Пропуск пустого индекса: {file_path}")
                            if progress:
                                progress.update(1)
                            continue
                    except OSError as e:
                        print(f"  ⚠️ Ошибка доступа к индексу {file_path}: {e}")
                        if progress:
                            progress.update(1)
                        continue

                    try:
                        arcname = file_path.relative_to(mirror_path)
                        tar.add(file_path, arcname=arcname)

                        file_size = file_path.stat().st_size
                        total_size += file_size
                        archived_count += 1

                        # Вычисляем хэш индекса
                        sha256_hash = ""
                        try:
                            with open(file_path, "rb") as f:
                                sha256_hash = hashlib.sha256(f.read()).hexdigest()
                        except OSError:
                            pass
    
                        manifest_data['packages'].append({
                            'name': idx_info['name'],
                            'filename': idx_info['filename'],
                            'file': str(arcname),
                            'size': file_size,
                            'sha256': sha256_hash,
                            'extension': 'html' if 'html' in idx_info['filename'] else 'json',
                            'source': idx_info.get('source', 'simple_api'),
                            'type': 'simple_api_index'
                        })
                    except (OSError, ValueError) as e:
                        print(f"  ⚠️ Пропущен индекс {idx_info['filename']}: {e}")

                    if progress:
                        progress.update(1)
    finally:
        if progress:
            progress.close()

    # JSON манифест
    manifest_path = Path(str(output_path).replace(".tar.gz", "_manifest.json"))
    try:
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest_data, f, indent=2, ensure_ascii=False)
    except IOError as e:
        print(f"⚠️ Ошибка записи манифеста: {e}")

    # Requirements.txt
    txt_path = Path(str(output_path).replace(".tar.gz", "_requirements.txt"))
    try:
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f"# Generated: {datetime.now().isoformat()}\n")
            f.write(f"# Source: {source}\n")
            f.write(f"# Total: {len(files)} packages\n")
            f.write(f"# Simple API Indexes: {len(simple_indexes) if simple_indexes else 0}\n\n")
            unique_packages = set(p['name'] for p in files if 'name' in p)
            for pkg in sorted(unique_packages):
                f.write(f"{pkg}\n")
    except IOError as e:
        print(f"⚠️ Ошибка записи requirements: {e}")

    # CSV для детального анализа
    csv_path = Path(str(output_path).replace(".tar.gz", "_details.csv"))
    try:
        with open(csv_path, 'w', encoding='utf-8') as f:
            f.write("name,filename,size,type,source,url\n")
            for p in manifest_data['packages']:
                f.write(f"{p['name']},{p['filename']},{p['size']},{p.get('type','')},{p.get('source','')},{p.get('url', '')}\n")
    except IOError as e:
        print(f"⚠️ Ошибка записи CSV: {e}")

    try:
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"✅ Архив: {output_path} ({size_mb:.2f} MB)")
        print(f"   Файлов в архиве: {archived_count}")
        print(f"   Пакетов: {len(files)}")
        print(f"   Simple API индексов: {len(simple_indexes) if simple_indexes else 0}")
        print(f"📄 Манифест: {manifest_path}")
        print(f"📝 Requirements: {txt_path}")
        print(f"📊 Details CSV: {csv_path}")
    except OSError as e:
        print(f"⚠️ Ошибка получения размера архива: {e}")

    return manifest_data


def print_summary(
    log_packages: List[Dict[str, Any]],
    index_packages: List[Dict[str, Any]],
    mirror_packages: List[Dict[str, Any]],
    archive_path: Optional[Path],
    simple_indexes: Optional[List[Dict[str, Any]]] = None
) -> None:
    """Выводит итоговую сводку по всем источникам"""
    print("\n" + "=" * 60)
    print("📊 ИТОГОВАЯ СВОДКА ПО ИСТОЧНИКАМ")
    print("=" * 60)

    print(f"\n📄 Из лога Bandersnatch:")
    print(f"  Скачано пакетов (URL): {len(log_packages)}")

    print(f"\n📂 Из индексных файлов Simple API:")
    print(f"  Найдено пакетов: {len(index_packages)}")

    print(f"\n📁 Из зеркала (по файлам):")
    print(f"  Найдено файлов: {len(mirror_packages)}")

    if simple_indexes:
        print(f"\n🌐 Simple API индексы:")
        print(f"  Найдено индексов: {len(simple_indexes)}")

    if archive_path and archive_path.exists():
        try:
            size_mb = os.path.getsize(archive_path) / (1024 * 1024)
            print(f"\n📦 Архив:")
            print(f"  Путь: {archive_path}")
            print(f"  Размер: {size_mb:.2f} MB")
            print(f"  Пакетов в архиве: {len(log_packages) + len(mirror_packages)}")
        except OSError:
            print(f"\n📦 Архив:")
            print(f"  Путь: {archive_path}")
            print(f"  Размер: недоступно")

    print(f"\n📋 Распределение по источникам обнаружения:")
    print(f"  Лог: {len(log_packages)}")
    print(f"  Индексные файлы: {len(index_packages)}")
    print(f"  Mtime файлов: {len(mirror_packages)}")
    if simple_indexes:
        print(f"  Simple API индексы: {len(simple_indexes)}")

    print("\n" + "=" * 60)


def main() -> None:
    print("=" * 60)
    print("🐍 PyPI Offline Patch Creator (Multi-Source + Simple API)")
    print("=" * 60)
    print(f"⏱️  Временное окно: {HOURS_WINDOW} ч.")
    print(f"📂 Зеркало: {MIRROR_PATH}")
    print(f"📄 Лог: {LOG_PATH}")
    print(f"📦 Вывод: {OUTPUT_DIR}")
    print(f"🔍 Debug: {DEBUG_MODE}")
    print(f"📋 Log Parser: {USE_LOG_PARSER}")
    print(f"📂 Index Files: {USE_INDEX_FILES}")
    print(f"🌐 Archive Simple API: {ARCHIVE_SIMPLE_API}")
    print(f"📊 Progress Bar: {SHOW_PROGRESS}")
    print(f"🔄 Last Session Only: {LAST_SESSION_ONLY}")
    print("=" * 60)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Инициализация StateManager
    state_manager = StateManager(STATE_FILE)
    print(f"💾 Состояние загружено из: {STATE_FILE}")

    # 1. Парсинг лога (приоритет) - теперь извлекает прямые пути
    log_packages: List[Dict[str, Any]] = []
    if USE_LOG_PARSER and LOG_PATH.exists():
        log_packages = parse_bandersnatch_log(LOG_PATH, state_manager, HOURS_WINDOW, LAST_SESSION_ONLY)
        # Сохраняем для последующего использования
        parse_bandersnatch_log.found_packages = log_packages  # type: ignore

    # 2. Сканирование индексных файлов (использует кэш из лога и StateManager)
    index_packages: List[Dict[str, Any]] = []
    if USE_INDEX_FILES:
        index_packages = scan_index_files(MIRROR_PATH, state_manager, HOURS_WINDOW)

    # 3. Резервный метод: поиск по mtime
    mirror_packages: List[Dict[str, Any]] = []
    if not log_packages and not index_packages:
        print("\n⚠️ Лог и индексы не найдены, используем резервный метод (mtime)...")
        mirror_packages = scan_all_packages_by_mtime(MIRROR_PATH, HOURS_WINDOW)

    # 4. Собираем уникальные имена пакетов
    all_package_names: Set[str] = set()

    for pkg in log_packages:
        all_package_names.add(pkg['name'])

    for pkg in index_packages:
        all_package_names.add(pkg['name'])

    # 5. Находим все файлы для этих пакетов (использует прямые пути из лога)
    if all_package_names:
        package_files = find_package_files_in_mirror(MIRROR_PATH, all_package_names)
    else:
        package_files = mirror_packages

    # 6. Находим Simple API индексы для этих пакетов (использует кэш)
    simple_indexes: List[Dict[str, Any]] = []
    if ARCHIVE_SIMPLE_API and all_package_names:
        simple_indexes = find_simple_api_indexes(MIRROR_PATH, all_package_names)

    # 7. Выбираем источник
    if package_files:
        packages_to_archive = package_files
        source = "mixed"
    else:
        print("❌ Не найдено пакетов ни одним из методов!")
        print("💡 Увеличьте HOURS_WINDOW или проверьте пути")
        sys.exit(1)

    print(f"\n✅ Источник: {source}")
    print(f"✅ Пакетов для архивации: {len(packages_to_archive)}")
    print(f"✅ Simple API индексов: {len(simple_indexes)}")

    # 8. Создание архива
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    archive_name = f"pypi_patch_{timestamp}.tar.gz"
    output_path = OUTPUT_DIR / archive_name

    create_archive_with_manifest(packages_to_archive, output_path, MIRROR_PATH, source, simple_indexes)

    # 9. Итоговая сводка
    # Сохранение состояния после успешного завершения
    state_manager.save()
    print(f"💾 Состояние сохранено в {STATE_FILE}")

    print_summary(log_packages, index_packages, mirror_packages, output_path, simple_indexes)

    print("\n✅ Готово к переносу на оффлайн-машину!")
    print("💡 Для установки: pip install --no-index --find-links=<путь_к_распакованному> -r requirements.txt")

    # Интеграция проверки целостности
    try:
        import subprocess
        print("\n🔍 Запуск проверки целостности индексов...")
        # Запускаем скрипт валидации. Используем sys.executable для гарантии использования того же интерпретатора
        result = subprocess.run([sys.executable, 'patch/integrity_check.py'], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Проверка целостности пройдена успешно.")
        else:
            print("⚠️ Внимание: Обнаружены несоответствия в индексах!")
            print(result.stdout)
            print(result.stderr)
    except Exception as e:
        print(f"⚠️ Не удалось запустить проверку целостности: {e}")


if __name__ == "__main__":
    main()
