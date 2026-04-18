import requests
import json
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Создаем сессию с retry
session = requests.Session()
retry = Retry(total=3, backoff_factor=0.1)
adapter = HTTPAdapter(max_retries=retry)
session.mount('http://', adapter)

# Попытка получить данные без авторизации (для теста)
print("Testing without auth...")
r = session.get('http://localhost:8000/api/docker/repository/list', params={'simple_api': True})
print(f"Status: {r.status_code}")
print(f"Response: {r.text[:500]}")

# Проверка health endpoint
print("\n\nTesting health endpoint...")
r = session.get('http://localhost:8000/health')
print(f"Status: {r.status_code}")
print(f"Response: {r.text}")
