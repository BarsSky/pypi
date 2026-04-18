from pathlib import Path

# Тестируем логику из docker.py
repo_path = Path('/opt/packages')
target_path = repo_path
simple_path = target_path / 'web' / 'simple'

print('repo_path:', repo_path)
print('target_path:', target_path)
print('simple_path:', simple_path)
print('simple_path.exists():', simple_path.exists())

if simple_path.exists():
    packages = [p.name for p in simple_path.iterdir() if p.is_dir() and not p.name.startswith('.')]
    print('Package count:', len(packages))
    print('First 10 packages:', packages[:10])
