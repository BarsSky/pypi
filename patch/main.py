#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт собирает Python-пакеты из зеркала bandersnatch.
ТРИ источника обнаружения + архивация Simple API индексов [1].
С ПРОГРЕСС-БАРОМ для отслеживания статуса.
"""

import os
import sys
import json
import tarfile
import re
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlparse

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
DEBUG_MODE = os.environ.get('DEBUG_MODE', 'true').lower() == 'true'
USE_LOG_PARSER = os.environ.get('USE_LOG_PARSER', 'true').lower() == 'true'
USE_INDEX_FILES = os.environ.get('USE_INDEX_FILES', 'true').lower() == 'true'
ARCHIVE_SIMPLE_API = os.environ.get('ARCHIVE_SIMPLE_API', 'true').lower() == 'true'
SHOW_PROGRESS = os.environ.get('SHOW_PROGRESS', 'true').lower() == 'true'
# =============================================

class ProgressBar:
    """Простой прогресс-бар если tqdm не доступен"""
    
    def __init__(self, total, desc="Progress"):
        self.total = total
        self.current = 0
        self.desc = desc
    
    def update(self, n=1):
        self.current += n
        self._display()
    
    def _display(self):
        if self.total == 0:
            return
        percent = (self.current / self.total) * 100
        bar_length = 30
        filled = int(bar_length * self.current / self.total)
        bar = '█' * filled + '░' * (bar_length - filled)
        sys.stdout.write(f'\r{self.desc}: |{bar}| {self.current}/{self.total} ({percent:.1f}%)')
        sys.stdout.flush()
    
    def close(self):
        print()  # Новая строка после завершения

def parse_bandersnatch_log(log_path, hours=None):
    """Парсит лог Bandersnatch и извлекает все скачанные пакеты"""
    packages_from_log = []
    
    if not log_path.exists():
        print(f"⚠️ Лог-файл не найден: {log_path}")
        return packages_from_log
    
    print(f"📄 Парсинг лога: {log_path}")
    
    cutoff_time = datetime.now() - timedelta(hours=hours) if hours else None
    url_pattern = re.compile(r'Downloading:\s+(https?://[^\s]+)')
    time_pattern = re.compile(r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2},\d{3})')
    
    downloaded_urls = set()
    
    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            
            if SHOW_PROGRESS:
                iterator = tqdm(enumerate(lines, 1), total=len(lines), desc="📄 Чтение лога") if HAS_TQDM else enumerate(lines, 1)
            else:
                iterator = enumerate(lines, 1)
            
            for line_num, line in iterator:
                if cutoff_time:
                    time_match = time_pattern.match(line)
                    if time_match:
                        time_str = time_match.group(1).replace(',', '.')
                        try:
                            line_time = datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S.%f')
                            if line_time < cutoff_time:
                                continue
                        except:
                            pass
                
                if 'Downloading:' in line:
                    url_match = url_pattern.search(line)
                    if url_match:
                        url = url_match.group(1)
                        downloaded_urls.add(url)
                        parsed = urlparse(url)
                        filename = Path(parsed.path).name
                        if filename.endswith(('.whl', '.tar.gz', '.zip')):
                            packages_from_log.append({
                                'url': url,
                                'filename': filename,
                                'name': filename.split('-')[0],
                                'extension': filename.split('.')[-1],
                                'line_num': line_num,
                                'source': 'log'
                            })
    except Exception as e:
        print(f"❌ Ошибка чтения лога: {e}")
    
    print(f"✅ Из лога найдено URL пакетов: {len(packages_from_log)}")
    return packages_from_log

def scan_index_files(mirror_path, hours=None):
    """
    Сканирует индексные файлы Simple API для обнаружения пакетов.
    Формат: /web/simple/<package_name>/index.html, index.v1_json, etc. [1]
    """
    packages_from_index = []
    cutoff_time = datetime.now() - timedelta(hours=hours) if hours else None
    
    print(f"📂 Сканирование индексных файлов: {mirror_path}/web/simple")
    
    simple_path = mirror_path / 'web' / 'simple'
    if not simple_path.exists():
        print(f"⚠️ Путь Simple API не найден: {simple_path}")
        return packages_from_index
    
    index_patterns = ['index.html', 'index.v1_html', 'index.v1_json']
    found_packages = set()
    
    # Считаем общее количество файлов для прогресс-бара
    total_files = 0
    for root, dirs, files in os.walk(simple_path):
        total_files += len(files)
    
    if SHOW_PROGRESS:
        progress = tqdm(total=total_files, desc="📂 Сканирование") if HAS_TQDM else ProgressBar(total_files, "📂 Сканирование")
    else:
        progress = None
    
    try:
        for root, dirs, files in os.walk(simple_path):
            for file in files:
                if file in index_patterns:
                    file_path = Path(root) / file
                    try:
                        mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                        
                        if cutoff_time and mtime < cutoff_time:
                            continue
                        
                        package_name = file_path.parent.name
                        
                        if package_name and package_name != 'simple' and package_name not in found_packages:
                            found_packages.add(package_name)
                            packages_from_index.append({
                                'name': package_name,
                                'index_path': file_path,
                                'mtime': mtime,
                                'source': 'index_file'
                            })
                    except Exception as e:
                        if DEBUG_MODE:
                            print(f"  ⚠️ Ошибка чтения {file_path}: {e}")
                
                if progress:
                    progress.update(1)
    finally:
        if progress:
            progress.close()
    
    print(f"✅ Из индексных файлов найдено пакетов: {len(packages_from_index)}")
    return packages_from_index

def find_package_files_in_mirror(mirror_path, package_names):
    """
    Ищет все файлы пакетов (.whl, .tar.gz) для указанных имён пакетов.
    """
    found_files = []
    
    print(f"🔍 Поиск файлов пакетов в зеркале...")
    
    # Считаем общее количество файлов для прогресс-бара
    total_files = 0
    for root, dirs, files in os.walk(mirror_path):
        if any(x in root for x in ['.git', 'status']):
            continue
        total_files += len(files)
    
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
                        except Exception as e:
                            if DEBUG_MODE:
                                print(f"  ⚠️ Ошибка {file_path}: {e}")
                
                if progress:
                    progress.update(1)
    finally:
        if progress:
            progress.close()
    
    print(f"✅ Найдено файлов пакетов: {len(found_files)}")
    return found_files

def find_simple_api_indexes(mirror_path, package_names):
    """
    Находит индексные файлы Simple API для указанных пакетов.
    Формат: /web/simple/<package_name>/index.* [1]
    """
    index_files = []
    simple_path = mirror_path / 'web' / 'simple'
    
    if not simple_path.exists():
        print(f"⚠️ Simple API не найден: {simple_path}")
        return index_files
    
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
    
    print(f"✅ Найдено Simple API индексов: {len(index_files)}")
    return index_files

def scan_all_packages_by_mtime(mirror_path, hours):
    """Резервный метод: поиск по времени модификации файлов"""
    cutoff_time = datetime.now() - timedelta(hours=hours)
    packages = []
    
    print(f"🔍 Сканирование по mtime...")
    
    total_files = 0
    for root, dirs, files in os.walk(mirror_path):
        total_files += len(files)
    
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
                    except:
                        continue
                
                if progress:
                    progress.update(1)
    finally:
        if progress:
            progress.close()
    
    return packages

def create_archive_with_manifest(files, output_path, mirror_path, source="mixed", simple_indexes=None):
    """Создаёт архив с подробным манифестом + Simple API индексы"""
    print(f"📦 Создание архива: {output_path}")
    
    manifest_data = {
        'created': datetime.now().isoformat(),
        'hours_window': HOURS_WINDOW,
        'source': source,
        'total_packages': len(files),
        'total_indexes': len(simple_indexes) if simple_indexes else 0,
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
                if 'path' not in pkg_info or not pkg_info['path'].exists():
                    if progress:
                        progress.update(1)
                    continue
                
                file_path = pkg_info['path']
                try:
                    arcname = file_path.relative_to(mirror_path)
                    tar.add(file_path, arcname=arcname)
                    
                    file_size = file_path.stat().st_size
                    total_size += file_size
                    archived_count += 1
                    
                    manifest_data['packages'].append({
                        'name': pkg_info['name'],
                        'filename': pkg_info['filename'],
                        'file': str(arcname),
                        'size': file_size,
                        'extension': pkg_info.get('extension', 'unknown'),
                        'url': pkg_info.get('url', ''),
                        'source': pkg_info.get('source', 'unknown'),
                        'type': 'package'
                    })
                except Exception as e:
                    print(f"  ⚠️ Пропущен {pkg_info['filename']}: {e}")
                
                if progress:
                    progress.update(1)
            
            # 2. Добавляем Simple API индексы
            if simple_indexes and ARCHIVE_SIMPLE_API:
                for idx_info in simple_indexes:
                    if 'path' not in idx_info or not idx_info['path'].exists():
                        if progress:
                            progress.update(1)
                        continue
                    
                    file_path = idx_info['path']
                    try:
                        arcname = file_path.relative_to(mirror_path)
                        tar.add(file_path, arcname=arcname)
                        
                        file_size = file_path.stat().st_size
                        total_size += file_size
                        archived_count += 1
                        
                        manifest_data['packages'].append({
                            'name': idx_info['name'],
                            'filename': idx_info['filename'],
                            'file': str(arcname),
                            'size': file_size,
                            'extension': 'html' if 'html' in idx_info['filename'] else 'json',
                            'source': idx_info.get('source', 'simple_api'),
                            'type': 'simple_api_index'
                        })
                    except Exception as e:
                        print(f"  ⚠️ Пропущен индекс {idx_info['filename']}: {e}")
                    
                    if progress:
                        progress.update(1)
    finally:
        if progress:
            progress.close()
    
    # JSON манифест
    manifest_path = str(output_path).replace(".tar.gz", "_manifest.json")
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)
    
    # Requirements.txt
    txt_path = str(output_path).replace(".tar.gz", "_requirements.txt")
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write(f"# Generated: {datetime.now().isoformat()}\n")
        f.write(f"# Source: {source}\n")
        f.write(f"# Total: {len(files)} packages\n")
        f.write(f"# Simple API Indexes: {len(simple_indexes) if simple_indexes else 0}\n\n")
        unique_packages = set(p['name'] for p in files if 'name' in p)
        for pkg in sorted(unique_packages):
            f.write(f"{pkg}\n")
    
    # CSV для детального анализа
    csv_path = str(output_path).replace(".tar.gz", "_details.csv")
    with open(csv_path, 'w', encoding='utf-8') as f:
        f.write("name,filename,size,type,source,url\n")
        for p in manifest_data['packages']:
            f.write(f"{p['name']},{p['filename']},{p['size']},{p.get('type','')},{p.get('source','')},{p.get('url', '')}\n")
    
    size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"✅ Архив: {output_path} ({size_mb:.2f} MB)")
    print(f"   Файлов в архиве: {archived_count}")
    print(f"   Пакетов: {len(files)}")
    print(f"   Simple API индексов: {len(simple_indexes) if simple_indexes else 0}")
    print(f"📄 Манифест: {manifest_path}")
    print(f"📝 Requirements: {txt_path}")
    print(f"📊 Details CSV: {csv_path}")
    
    return manifest_data

def print_summary(log_packages, index_packages, mirror_packages, archive_path, simple_indexes=None):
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
    
    if archive_path:
        size_mb = os.path.getsize(archive_path) / (1024 * 1024)
        print(f"\n📦 Архив:")
        print(f"  Путь: {archive_path}")
        print(f"  Размер: {size_mb:.2f} MB")
        print(f"  Пакетов в архиве: {len(log_packages) + len(mirror_packages)}")
    
    print(f"\n📋 Распределение по источникам обнаружения:")
    print(f"  Лог: {len(log_packages)}")
    print(f"  Индексные файлы: {len(index_packages)}")
    print(f"  Mtime файлов: {len(mirror_packages)}")
    if simple_indexes:
        print(f"  Simple API индексы: {len(simple_indexes)}")
    
    print("\n" + "=" * 60)

def main():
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
    print("=" * 60)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # 1. Парсинг лога (приоритет)
    log_packages = []
    if USE_LOG_PARSER and LOG_PATH.exists():
        log_packages = parse_bandersnatch_log(LOG_PATH, HOURS_WINDOW)
    
    # 2. Сканирование индексных файлов
    index_packages = []
    if USE_INDEX_FILES:
        index_packages = scan_index_files(MIRROR_PATH, HOURS_WINDOW)
    
    # 3. Резервный метод: поиск по mtime
    mirror_packages = []
    if not log_packages and not index_packages:
        print("\n⚠️ Лог и индексы не найдены, используем резервный метод (mtime)...")
        mirror_packages = scan_all_packages_by_mtime(MIRROR_PATH, HOURS_WINDOW)
    
    # 4. Собираем уникальные имена пакетов
    all_package_names = set()
    
    for pkg in log_packages:
        all_package_names.add(pkg['name'])
    
    for pkg in index_packages:
        all_package_names.add(pkg['name'])
    
    # 5. Находим все файлы для этих пакетов
    if all_package_names:
        package_files = find_package_files_in_mirror(MIRROR_PATH, all_package_names)
    else:
        package_files = mirror_packages
    
    # 6. Находим Simple API индексы для этих пакетов
    simple_indexes = []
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
    print_summary(log_packages, index_packages, mirror_packages, output_path, simple_indexes)
    
    print("\n✅ Готово к переносу на оффлайн-машину!")
    print("💡 Для установки: pip install --no-index --find-links=<путь_к_распакованному> -r requirements.txt")

if __name__ == "__main__":
    main()