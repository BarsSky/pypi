import sys
sys.path.insert(0, '/opt')

from pathlib import Path
from bs4 import BeautifulSoup
import re
import json

# Тестируем логику из _list_simple_packages
simple_path = Path('/opt/packages/web/simple')

print(f"simple_path: {simple_path}")
print(f"simple_path.exists(): {simple_path.exists()}")

packages = []
for item in simple_path.iterdir():
    if item.is_dir() and not item.name.startswith("."):
        if item.name in ("index", "local-stats"):
            continue
        
        index_path = item / "index.html"
        print(f"Package: {item.name}, index.html exists: {index_path.exists()}")
        
        if index_path.exists():
            try:
                with open(index_path, "r", encoding="utf-8") as f:
                    content = f.read()
                
                soup = BeautifulSoup(content, "html.parser")
                versions = []
                files = []
                
                for link in soup.find_all("a", href=True):
                    filename = link.get_text(strip=True)
                    if filename:
                        match = re.search(r'-([\d][\w\.\-]*?)(?:\.tar\.gz|\.whl|\.zip)', filename)
                        if match and match.group(1) not in versions:
                            versions.append(match.group(1))
                        files.append(filename)
                
                total_size = 0  # Не вычисляем для теста
                
                packages.append({
                    "name": item.name,
                    "path": f"web/simple/{item.name}",
                    "type": "package",
                    "versions": versions,
                    "files_count": len(files),
                    "total_size": total_size,
                })
                
                print(f"  -> Found {len(versions)} versions, {len(files)} files")
                
            except Exception as e:
                print(f"  -> Error: {e}")
        
        if len(packages) >= 5:  # Только первые 5 для теста
            break

print(f"\nTotal packages found: {len(packages)}")
print(json.dumps(packages, indent=2))
