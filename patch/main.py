#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт собирает Python-пакеты из зеркала bandersnatch.
ТРИ источника обнаружения:
1. Лог-файл Bandersnatch (приоритет)
2. Индексные файлы Simple API (новый метод)
3. Файловая система по mtime (резерв)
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

# ================= НАСТРОЙКИ =================
HOURS_WINDOW = int(os.environ.get('HOURS_WINDOW', 24))
MIRROR_PATH = Path(os.environ.get('MIRROR_PATH', '/opt/packages'))
LOG_PATH = Path(os.environ.get('LOG_PATH', '/opt/logs/banderlogfile.log'))
OUTPUT_DIR = Path(os.environ.get('OUTPUT_DIR', '/opt/patches'))
DEBUG_MODE = os.environ.get('DEBUG_MODE', 'true').lower() == 'true'
USE_LOG_PARSER = os.environ.get('USE_LOG_PARSER', 'true').lower() == 'true'
USE_INDEX_FILES = os.environ.get('USE_INDEX_FILES', 'true').lower() == 'true'
# =============================================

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
            for line_num, line in enumerate(f, 1):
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
    
    for root, dirs, files in os.walk(simple_path):
        for file in files:
            if file in index_patterns:
                file_path = Path(root) / file
                try:
                    mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                    
                    if cutoff_time and mtime < cutoff_time:
                        continue
                    
                    # Извлекаем имя пакета из пути
                    # Пример: /web/simple/requests/index.html -> requests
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
    
    print(f"✅ Из индексных файлов найдено пакетов: {len(packages_from_index)}")
    return packages_from_index

def find_package_files_in_mirror(mirror_path, package_names):
    """
    Ищет все файлы пакетов (.whl, .tar.gz) для указанных имён пакетов.
    """
    found_files = []
    
    print(f"🔍 Поиск файлов пакетов в зеркале...")
    
    for root, dirs, files in os.walk(mirror_path):
        if any(x in root for x in ['.git', 'status', 'html']):
            continue
        
        for file in files:
            if file.endswith(('.whl', '.tar.gz', '.zip')):
                # Проверяем, принадлежит ли файл к одному из пакетов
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
    
    print(f"✅ Найдено файлов пакетов: {len(found_files)}")
    return found_files

def scan_all_packages_by_mtime(mirror_path, hours):
    """Резервный метод: поиск по времени модификации файлов"""
    cutoff_time = datetime.now() - timedelta(hours=hours)
    packages = []
    
    for root, dirs, files in os.walk(mirror_path):
        if any(x in root for x in ['.git', 'status', 'html']):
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
    
    return packages

def create_archive_with_manifest(files, output_path, mirror_path, source="mixed"):
    """Создаёт архив с подробным манифестом"""
    print(f"📦 Создание архива: {output_path}")
    
    manifest_data = {
        'created': datetime.now().isoformat(),
        'hours_window': HOURS_WINDOW,
        'source': source,
        'total_packages': len(files),
        'packages': []
    }
    
    total_size = 0
    with tarfile.open(output_path, "w:gz") as tar:
        for pkg_info in files:
            if 'path' not in pkg_info or not pkg_info['path'].exists():
                continue
            
            file_path = pkg_info['path']
            try:
                arcname = file_path.relative_to(mirror_path)
                tar.add(file_path, arcname=arcname)
                
                file_size = file_path.stat().st_size
                total_size += file_size
                
                manifest_data['packages'].append({
                    'name': pkg_info['name'],
                    'filename': pkg_info['filename'],
                    'file': str(arcname),
                    'size': file_size,
                    'extension': pkg_info.get('extension', 'unknown'),
                    'url': pkg_info.get('url', ''),
                    'source': pkg_info.get('source', 'unknown')
                })
            except Exception as e:
                print(f"  ⚠️ Пропущен {pkg_info['filename']}: {e}")
    
    # JSON манифест
    manifest_path = str(output_path).replace(".tar.gz", "_manifest.json")
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)
    
    # Requirements.txt
    txt_path = str(output_path).replace(".tar.gz", "_requirements.txt")
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write(f"# Generated: {datetime.now().isoformat()}\n")
        f.write(f"# Source: {source}\n")
        f.write(f"# Total: {len(files)} packages\n\n")
        unique_packages = set(p['name'] for p in files if 'name' in p)
        for pkg in sorted(unique_packages):
            f.write(f"{pkg}\n")
    
    # CSV для детального анализа
    csv_path = str(output_path).replace(".tar.gz", "_details.csv")
    with open(csv_path, 'w', encoding='utf-8') as f:
        f.write("name,filename,size,extension,source,url\n")
        for p in manifest_data['packages']:
            f.write(f"{p['name']},{p['filename']},{p['size']},{p['extension']},{p.get('source','')},{p.get('url', '')}\n")
    
    size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"✅ Архив: {output_path} ({size_mb:.2f} MB)")
    print(f"📄 Манифест: {manifest_path}")
    print(f"📝 Requirements: {txt_path}")
    print(f"📊 Details CSV: {csv_path}")
    
    return manifest_data

def print_summary(log_packages, index_packages, mirror_packages, archive_path):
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
    
    if archive_path:
        size_mb = os.path.getsize(archive_path) / (1024 * 1024)
        print(f"\n📦 Архив:")
        print(f"  Путь: {archive_path}")
        print(f"  Размер: {size_mb:.2f} MB")
        print(f"  Пакетов в архиве: {len(log_packages) + len(mirror_packages)}")
    
    # Статистика по источникам
    print(f"\n📋 Распределение по источникам обнаружения:")
    print(f"  Лог: {len(log_packages)}")
    print(f"  Индексные файлы: {len(index_packages)}")
    print(f"  Mtime файлов: {len(mirror_packages)}")
    
    print("\n" + "=" * 60)

def main():
    print("=" * 60)
    print("🐍 PyPI Offline Patch Creator (Multi-Source)")
    print("=" * 60)
    print(f"⏱️  Временное окно: {HOURS_WINDOW} ч.")
    print(f"📂 Зеркало: {MIRROR_PATH}")
    print(f"📄 Лог: {LOG_PATH}")
    print(f"📦 Вывод: {OUTPUT_DIR}")
    print(f"🔍 Debug: {DEBUG_MODE}")
    print(f"📋 Log Parser: {USE_LOG_PARSER}")
    print(f"📂 Index Files: {USE_INDEX_FILES}")
    print("=" * 60)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # 1. Парсинг лога (приоритет)
    log_packages = []
    if USE_LOG_PARSER and LOG_PATH.exists():
        log_packages = parse_bandersnatch_log(LOG_PATH, HOURS_WINDOW)
    
    # 2. Сканирование индексных файлов (новый метод)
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
    
    # 6. Выбираем источник
    if package_files:
        packages_to_archive = package_files
        source = "mixed"
    else:
        print("❌ Не найдено пакетов ни одним из методов!")
        print("💡 Увеличьте HOURS_WINDOW или проверьте пути")
        sys.exit(1)
    
    print(f"\n✅ Источник: {source}")
    print(f"✅ Пакетов для архивации: {len(packages_to_archive)}")
    
    # 7. Создание архива
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    archive_name = f"pypi_patch_{timestamp}.tar.gz"
    output_path = OUTPUT_DIR / archive_name
    
    create_archive_with_manifest(packages_to_archive, output_path, MIRROR_PATH, source)
    
    # 8. Итоговая сводка
    print_summary(log_packages, index_packages, mirror_packages, output_path)
    
    print("\n✅ Готово к переносу на оффлайн-машину!")

if __name__ == "__main__":
    main()