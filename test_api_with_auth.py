import requests
import json

# Получаем токен с правильным паролем (минимум 8 символов)
login_data = {'username': 'admin', 'password': 'adminpass'}
r = requests.post('http://localhost:8000/api/auth/login', json=login_data)
print('Login status:', r.status_code)
if r.status_code == 200:
    token = r.json().get('access_token')
    print('Token received:', token[:50] + '...' if token else 'None')
    
    # Запрос к repository API
    headers = {'Authorization': f'Bearer {token}'}
    r = requests.get('http://localhost:8000/api/docker/repository/list', params={'simple_api': True}, headers=headers)
    print('Repository API status:', r.status_code)
    if r.status_code == 200:
        data = r.json()
        print('Total packages:', data.get('total', 0))
        print('First 5 packages:', json.dumps(data.get('items', [])[:5], indent=2))
    else:
        print('Error:', r.text)
else:
    print('Login error:', r.text)
