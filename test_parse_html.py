from pathlib import Path
from bs4 import BeautifulSoup
import re

index_path = Path('/opt/packages/web/simple/accelerate/index.html')
print(f"Reading: {index_path}")

with open(index_path, "r", encoding="utf-8") as f:
    content = f.read()

print(f"Content length: {len(content)}")

soup = BeautifulSoup(content, "html.parser")
versions = []
files = []

for link in soup.find_all("a", href=True):
    filename = link.get_text(strip=True)
    print(f"Found link text: '{filename}'")
    
    if filename:
        # Извлечение версии из имени файла
        match = re.search(r'-([\d][\w\.\-]*?)(?:\.tar\.gz|\.whl|\.zip)', filename)
        if match:
            version = match.group(1)
            print(f"  -> Version match: {version}")
            if version not in versions:
                versions.append(version)
        else:
            print(f"  -> No version match in: {filename}")
        files.append(filename)

print(f"\nTotal versions: {len(versions)}")
print(f"Versions: {versions}")
print(f"Total files: {len(files)}")
print(f"Files: {files}")
