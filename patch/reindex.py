#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Утилита полного переиндексирования PyPI репозитория.
Сканирует все пакеты в зеркале и генерирует полный манифест.
"""

import os
import sys
import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
from collections import defaultdict

# Конфигурация
MIRROR_PATH = Path(os.environ.get('MIRROR_PATH', '/opt/packages'))
OUTPUT_DIR = Path(os.environ.get('OUTPUT_DIR', '/opt/patches'))
STATE_FILE = Path(os.environ.get('STATE_FILE', '/opt/patches/state.json'))


class FullReindexer:
    """Полное переиндексирование репозитория"""
    
    def __init__(self, mirror_path: Path, output_dir: Path):
        self.mirror_path = mirror_path
        self.output_dir = output_dir
        self.packages_dir = mirror_path / 'web' / 'packages'
        self.simple_dir = mirror_path / 'web' / 'simple'
        
        self.stats = {
            'total_packages': 0,
            'total_files': 0,
            'total_size': 0,
            'package_versions': defaultdict(int),
            'file_types': defaultdict(int),
            'errors': []
        }
    
    def scan_all_packages(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Сканирует все пакеты в зеркале.
        Возвращает словарь {package_name: [file_info, ...]}
        """
        print(f"🔍 Сканирование зеркала: {self.packages_dir}")
        
        packages = defaultdict(list)
        
        if not self.packages_dir.exists():
            print(f"❌ Директория пакетов не найдена: {self.packages_dir}")
            return packages
        
        total_files = sum(
            1 for _ in self.packages_dir.rglob('*')
            if _.is_file() and _.suffix in ('.whl', '.gz', '.zip')
        )
        
        print(f"📊 Найдено файлов для обработки: {total_files}")
        
        processed = 0
        for file_path in self.packages_dir.rglob('*'):
            if not file_path.is_file():
                continue
            
            filename = file_path.name
            if not (filename.endswith('.whl') or 
                    filename.endswith('.tar.gz') or 
                    filename.endswith('.zip')):
                continue
            
            processed += 1
            if processed % 1000 == 0:
                print(f"  Обработано: {processed}/{total_files}")
            
            try:
                # Извлечение имени пакета
                pkg_name = self._extract_package_name(filename)
                
                # Извлечение версии
                version = self._extract_version(filename)
                
                # Вычисление хэша
                sha256 = self._compute_sha256(file_path)
                
                # Размер файла
                size = file_path.stat().st_size
                
                # Относительный путь
                relative_path = str(file_path.relative_to(self.mirror_path))
                
                file_info = {
                    'filename': filename,
                    'path': str(file_path),
                    'relative_path': relative_path,
                    'size': size,
                    'sha256': sha256,
                    'version': version,
                    'type': self._get_file_type(filename),
                    'mtime': file_path.stat().st_mtime
                }
                
                packages[pkg_name].append(file_info)
                
                self.stats['total_files'] += 1
                self.stats['total_size'] += size
                self.stats['file_types'][file_info['type']] += 1
                if version:
                    self.stats['package_versions'][pkg_name] += 1
                    
            except Exception as e:
                self.stats['errors'].append({
                    'file': str(file_path),
                    'error': str(e)
                })
        
        print(f"✅ Сканирование завершено: {len(packages)} пакетов")
        return dict(packages)
    
    def scan_simple_indexes(self) -> Dict[str, Dict[str, Any]]:
        """
        Сканирует Simple API индексы.
        Возвращает словарь {package_name: index_info}
        """
        print(f"📂 Сканирование Simple API индексов: {self.simple_dir}")
        
        indexes = {}
        
        if not self.simple_dir.exists():
            print(f"⚠️ Simple API директория не найдена: {self.simple_dir}")
            return indexes
        
        index_patterns = ['index.html', 'index.v1_html', 'index.v1_json']
        
        for pkg_dir in self.simple_dir.iterdir():
            if not pkg_dir.is_dir():
                continue
            
            pkg_name = pkg_dir.name
            
            for pattern in index_patterns:
                index_file = pkg_dir / pattern
                if index_file.exists():
                    try:
                        content = index_file.read_text(encoding='utf-8')
                        content_hash = hashlib.sha256(content.encode()).hexdigest()
                        
                        indexes[pkg_name] = {
                            'name': pkg_name,
                            'index_file': str(index_file),
                            'index_type': pattern,
                            'size': index_file.stat().st_size,
                            'content_hash': content_hash,
                            'mtime': index_file.stat().st_mtime
                        }
                        
                        # Для JSON индексов парсим содержимое
                        if pattern == 'index.v1_json':
                            try:
                                json_data = json.loads(content)
                                indexes[pkg_name]['files_count'] = len(json_data.get('files', []))
                                indexes[pkg_name]['metadata'] = {
                                    'meta': json_data.get('meta', {}),
                                    'name': json_data.get('name')
                                }
                            except json.JSONDecodeError:
                                pass
                        
                        break
                        
                    except Exception as e:
                        self.stats['errors'].append({
                            'index': str(index_file),
                            'error': str(e)
                        })
        
        print(f"✅ Найдено индексов: {len(indexes)}")
        return indexes
    
    def generate_manifest(self, packages: Dict[str, List[Dict]], 
                         indexes: Dict[str, Dict]) -> Dict[str, Any]:
        """Генерирует полный манифест репозитория"""
        
        manifest = {
            'generated_at': datetime.now().isoformat(),
            'mirror_path': str(self.mirror_path),
            'statistics': {
                'total_packages': len(packages),
                'total_files': self.stats['total_files'],
                'total_size_bytes': self.stats['total_size'],
                'total_size_mb': round(self.stats['total_size'] / (1024 * 1024), 2),
                'total_size_gb': round(self.stats['total_size'] / (1024 * 1024 * 1024), 3),
                'file_types': dict(self.stats['file_types']),
                'errors_count': len(self.stats['errors'])
            },
            'packages': {},
            'indexes': indexes,
            'errors': self.stats['errors'][:100]  # Ограничиваем количество ошибок
        }
        
        # Добавляем информацию о пакетах
        for pkg_name, files in sorted(packages.items()):
            manifest['packages'][pkg_name] = {
                'name': pkg_name,
                'versions_count': len(files),
                'versions': [f['version'] for f in files],
                'files': files,
                'total_size': sum(f['size'] for f in files),
                'has_index': pkg_name in indexes
            }
        
        return manifest
    
    def verify_integrity(self, packages: Dict[str, List[Dict]], 
                        indexes: Dict[str, Dict]) -> Dict[str, Any]:
        """
        Проверяет целостность репозитория.
        Сравнивает файлы пакетов с записями в индексах.
        """
        print("🔍 Проверка целостности...")
        
        results = {
            'valid': True,
            'files_without_index': [],
            'indexes_without_files': [],
            'hash_mismatches': [],
            'summary': {}
        }
        
        # Проверка: все ли файлы есть в индексах
        indexed_packages = set(indexes.keys())
        
        for pkg_name, files in packages.items():
            if pkg_name not in indexed_packages:
                for file_info in files:
                    results['files_without_index'].append({
                        'package': pkg_name,
                        'file': file_info['filename']
                    })
        
        # Проверка: все ли индексы имеют соответствующие файлы
        packaged_packages = set(packages.keys())
        
        for pkg_name in indexed_packages:
            if pkg_name not in packaged_packages:
                results['indexes_without_files'].append(pkg_name)
        
        results['valid'] = (
            len(results['files_without_index']) == 0 and
            len(results['indexes_without_files']) == 0
        )
        
        results['summary'] = {
            'total_packages_checked': len(packages),
            'total_indexes_checked': len(indexes),
            'files_missing_index': len(results['files_without_index']),
            'indexes_missing_files': len(results['indexes_without_files']),
            'integrity_status': 'PASS' if results['valid'] else 'FAIL'
        }
        
        status = "✅ PASS" if results['valid'] else "❌ FAIL"
        print(f"  Результат: {status}")
        print(f"  Файлов без индекса: {len(results['files_without_index'])}")
        print(f"  Индексов без файлов: {len(results['indexes_without_files'])}")
        
        return results
    
    def save_manifest(self, manifest: Dict[str, Any], filename: str = None) -> Path:
        """Сохраняет манифест в файл"""
        
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"full_manifest_{timestamp}.json"
        
        output_path = self.output_dir / filename
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        
        print(f"📄 Манифест сохранён: {output_path}")
        return output_path
    
    def _extract_package_name(self, filename: str) -> str:
        """Извлекает имя пакета из имени файла"""
        # Удаляем расширение
        if filename.endswith('.tar.gz'):
            name = filename[:-7]
        else:
            name = filename.rsplit('.', 1)[0]
        
        # Для wheel: package_name-version-...
        # Для sdist: package_name-version
        return name.split('-')[0].lower()
    
    def _extract_version(self, filename: str) -> str:
        """Извлекает версию из имени файла"""
        if filename.endswith('.tar.gz'):
            name = filename[:-7]
        else:
            name = filename.rsplit('.', 1)[0]
        
        parts = name.split('-')
        if len(parts) >= 2:
            return '-'.join(parts[1:])  # Версия может содержать дефисы
        return ''
    
    def _get_file_type(self, filename: str) -> str:
        """Определяет тип файла"""
        if filename.endswith('.whl'):
            return 'bdist_wheel'
        elif filename.endswith('.tar.gz'):
            return 'sdist'
        elif filename.endswith('.zip'):
            return 'bdist_zip'
        return 'unknown'
    
    def _compute_sha256(self, file_path: Path) -> str:
        """Вычисляет SHA-256 хэш файла"""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                sha256.update(chunk)
        return sha256.hexdigest()


def main():
    print("=" * 60)
    print("🔄 PyPI Full Repository Reindexer")
    print("=" * 60)
    print(f"📂 Зеркало: {MIRROR_PATH}")
    print(f"📦 Вывод: {OUTPUT_DIR}")
    print("=" * 60)
    
    reindexer = FullReindexer(MIRROR_PATH, OUTPUT_DIR)
    
    # 1. Сканирование пакетов
    packages = reindexer.scan_all_packages()
    
    # 2. Сканирование индексов
    indexes = reindexer.scan_simple_indexes()
    
    # 3. Генерация манифеста
    print("\n📋 Генерация манифеста...")
    manifest = reindexer.generate_manifest(packages, indexes)
    
    # 4. Проверка целостности
    print("\n🔍 Проверка целостности...")
    integrity = reindexer.verify_integrity(packages, indexes)
    manifest['integrity_check'] = integrity
    
    # 5. Сохранение манифеста
    manifest_path = reindexer.save_manifest(manifest)
    
    # 6. Вывод статистики
    print("\n" + "=" * 60)
    print("📊 СТАТИСТИКА")
    print("=" * 60)
    stats = manifest['statistics']
    print(f"  Пакетов: {stats['total_packages']}")
    print(f"  Файлов: {stats['total_files']}")
    print(f"  Размер: {stats['total_size_mb']} MB ({stats['total_size_gb']} GB)")
    print(f"  Типы файлов:")
    for ftype, count in stats['file_types'].items():
        print(f"    - {ftype}: {count}")
    print(f"  Ошибок: {stats['errors_count']}")
    print("=" * 60)
    
    # 7. Генерация сводного отчёта
    report_path = OUTPUT_DIR / "reindex_report.txt"
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(f"Отчёт о переиндексации PyPI\n")
        f.write(f"Дата: {datetime.now().isoformat()}\n")
        f.write(f"Зеркало: {MIRROR_PATH}\n\n")
        f.write(f"Статистика:\n")
        f.write(f"  Пакетов: {stats['total_packages']}\n")
        f.write(f"  Файлов: {stats['total_files']}\n")
        f.write(f"  Размер: {stats['total_size_mb']} MB\n\n")
        f.write(f"Целостность: {integrity['summary']['integrity_status']}\n")
        f.write(f"  Файлов без индекса: {integrity['summary']['files_missing_index']}\n")
        f.write(f"  Индексов без файлов: {integrity['summary']['indexes_missing_files']}\n")
    
    print(f"\n✅ Переиндексация завершена!")
    print(f"📄 Манифест: {manifest_path}")
    print(f"📋 Отчёт: {report_path}")


if __name__ == "__main__":
    main()
