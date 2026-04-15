#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт валидации целостности индексов Simple API.
Проверяет, что все физические файлы пакетов в зеркале имеют соответствующие записи в HTML-индексах.
"""

import os
import sys
from pathlib import Path
from typing import List, Tuple

def validate_mirror_integrity(mirror_path: Path):
    """
    Проверяет целостность связей между файлами пакетов и их индексами.
    """
    print(f"🔍 Начало проверки целостности репозитория: {mirror_path}")
    
    # Пути согласно структуре bandersnatch
    packages_base = mirror_path / 'web' / 'packages'
    simple_base = mirror_path / 'web' / 'simple'
    
    if not packages_base.exists() or not simple_base.exists():
        print(f"❌ Ошибка: Структура зеркала не найдена. Ожидались {packages_base} и {simple_base}")
        sys.exit(1)

    missing_in_index: List[Tuple[Path, str]] = []
    total_files = 0
    
    # 1. Рекурсивный поиск всех файлов пакетов (.whl, .tar.gz, .zip)
    print("📂 Сканирование физических файлов пакетов...")
    for root, _, files in os.walk(packages_base):
        for file in files:
            if file.endswith(('.whl', '.tar.gz', '.zip')):
                total_files += 1
                file_path = Path(root) / file
                
                # Извлекаем имя пакета (первая часть до первого дефиса)
                pkg_name = file.split('-')[0].lower()
                
                # Путь к соответствующему индексу Simple API
                index_file = simple_base / pkg_name / 'index.html'
                
                if not index_file.exists():
                    missing_in_index.append((file_path, pkg_name))
                    continue
                
                # Проверяем, содержится ли имя файла в HTML-индексе
                try:
                    with open(index_file, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        if file not in content:
                            missing_in_index.append((file_path, pkg_name))
                except IOError as e:
                    print(f"⚠️ Ошибка чтения индекса {index_file}: {e}")
                    missing_in_index.append((file_path, pkg_name))

    print(f"✅ Проверено файлов: {total_files}")
    
    if not missing_in_index:
        print("\n✨ Целостность индексации подтверждена: все файлы имеют записи в Simple API.")
        return True
    else:
        print(f"\n❌ Найдено несоответствий: {len(missing_in_index)}")
        print("-" * 60)
        for file_path, pkg_name in missing_in_index:
            print(f"Файл: {file_path.name} | Пакет: {pkg_name} | Статус: ОТСУТСТВУЕТ В ИНДЕКСЕ")
        print("-" * 60)
        print("\n💡 Рекомендация: Запустите 'bandersnatch mirror' для обновления метаданных.")
        return False

if __name__ == "__main__":
    # Путь к зеркалу берется из переменной окружения или по умолчанию
    MIRROR_PATH = Path(os.environ.get('MIRROR_PATH', '/opt/packages'))
    
    try:
        success = validate_mirror_integrity(MIRROR_PATH)
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"❌ Критическая ошибка при валидации: {e}")
        sys.exit(1)
