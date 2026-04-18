import requests
import json

# Прямой запрос к backend (внутри сети Docker)
print("Testing backend directly...")

# Без авторизации - должно вернуть 401
r = requests.get('http://backend:8000/api/docker/repository/list', params={'simple_api': True})
print(f"Status without auth: {r.status_code}")
print(f"Response: {r.text}")

# Проверка health endpoint
r = requests.get('http://backend:8000/health')
print(f"\nHealth status: {r.status_code}")
print(f"Health response: {r.text}")
