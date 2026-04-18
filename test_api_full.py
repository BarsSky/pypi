import requests
import json
import sys
sys.path.insert(0, '/opt')

from app.utils.security import create_access_token, create_refresh_token

# Создаем токен напрямую
user_id = "00000000-0000-0000-0000-000000000001"
username = "admin"
role = "admin"

access_token = create_access_token(user_id, username, role)
print(f"Generated access token: {access_token[:50]}...")

# Запрос к repository API
headers = {'Authorization': f'Bearer {access_token}'}
r = requests.get('http://localhost:8000/api/docker/repository/list', params={'simple_api': True}, headers=headers)
print(f"\nRepository API status: {r.status_code}")
if r.status_code == 200:
    data = r.json()
    print(f"Total packages: {data.get('total', 0)}")
    print(f"Items: {json.dumps(data.get('items', [])[:5], indent=2, default=str)}")
else:
    print(f"Error: {r.text}")
