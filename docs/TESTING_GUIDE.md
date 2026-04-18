# Руководство по тестированию

Данное руководство описывает структуру тестов, запуск и написание новых тестов для Bandersnatch Web Service.

---

## 1. Структура тестов

```
backend/tests/
├── __init__.py              # Инициализация пакета тестов
├── conftest.py              # Фикстуры и конфигурация pytest
├── pytest.ini               # Конфигурация pytest
├── test_security.py         # Тесты утилит безопасности
├── test_config.py           # Тесты конфигурации
├── test_models.py           # Тесты моделей SQLAlchemy
├── test_auth_middleware.py  # Тесты middleware аутентификации
├── test_auth_api.py         # Интеграционные тесты auth API
├── test_exceptions.py       # Тесты системы исключений
└── test_container_manager.py # Тесты container_manager
```

---

## 2. Зависимости для тестирования

### Основные зависимости

```
# backend/requirements.txt (добавить)
pytest>=7.4.0
pytest-asyncio>=0.21.0
pytest-cov>=4.1.0
httpx>=0.24.0
aiosqlite>=0.19.0
```

### Установка

```bash
cd backend
pip install -r requirements.txt
pip install pytest pytest-asyncio pytest-cov httpx aiosqlite
```

---

## 3. Запуск тестов

### Все тесты

```bash
cd backend
pytest
```

### С покрытием кода

```bash
pytest --cov=app --cov-report=html --cov-report=term-missing
```

### Отчет о покрытии в HTML

```bash
pytest --cov=app --cov-report=html
# Открыть: backend/htmlcov/index.html
```

### Конкретный файл

```bash
pytest tests/test_security.py
```

### Конкретный тест

```bash
pytest tests/test_security.py::TestPasswordHashing::test_hash_password_returns_string
```

### По маркерам

```bash
# Unit тесты
pytest -m unit

# Интеграционные тесты
pytest -m integration

# Тесты безопасности
pytest -m security

# Медленные тесты
pytest -m slow
```

### С подробным выводом

```bash
pytest -v
```

### С остановкой на первой ошибке

```bash
pytest -x
```

### Показать локальные переменные при ошибке

```bash
pytest -l
```

---

## 4. Фикстуры

### Доступные фикстуры

| Фикстура | Область | Описание |
|----------|---------|----------|
| `event_loop` | session | Event loop для асинхронных тестов |
| `test_engine` | function | Тестовый движок SQLAlchemy (SQLite in-memory) |
| `test_session_maker` | function | Фабрика сессий для тестов |
| `db_session` | function | Сессия БД с авто-rollback |
| `client` | function | AsyncClient для HTTP тестов |
| `test_user_data` | function | Данные тестового пользователя |
| `test_user` | function | Пользователь в БД (role=user) |
| `admin_user` | function | Пользователь в БД (role=admin) |
| `auth_headers` | function | Заголовки авторизации |

### Использование фикстур

```python
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_with_db(db_session, test_user):
    """Тест с сессией БД и пользователем"""
    # db_session автоматически откатывается после теста
    # test_user доступен в БД
    pass

@pytest.mark.asyncio
async def test_with_client(client, test_user):
    """Тест с HTTP клиентом"""
    response = await client.get("/api/auth/me")
    assert response.status_code == 401
```

---

## 5. Написание новых тестов

### Шаблон unit теста

```python
"""Тесты для модуля example.py"""
import pytest
from app.example import example_function


class TestExampleFunction:
    """Тесты для example_function"""
    
    def test_success_case(self):
        """Успешный случай"""
        result = example_function(input_data)
        assert result == expected_value
    
    def test_error_case(self):
        """Случай с ошибкой"""
        with pytest.raises(ValueError) as exc_info:
            example_function(invalid_input)
        
        assert "expected message" in str(exc_info.value)
    
    def test_edge_case(self):
        """Граничный случай"""
        result = example_function(edge_input)
        assert result is not None
```

### Шаблон интеграционного теста

```python
"""Интеграционные тесты для API"""
import pytest
from httpx import AsyncClient

from app.utils.security import create_access_token


class TestAPIEndpoint:
    """Тесты для endpoint"""
    
    @pytest.mark.asyncio
    async def test_endpoint_success(self, client, test_user):
        """Успешный запрос"""
        access_token = create_access_token({"sub": str(test_user.id)})
        
        response = await client.get(
            "/api/endpoint",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "expected_field" in data
    
    @pytest.mark.asyncio
    async def test_endpoint_unauthorized(self, client):
        """Запрос без авторизации"""
        response = await client.get("/api/endpoint")
        
        assert response.status_code == 401
```

### Параметризованные тесты

```python
import pytest


@pytest.mark.parametrize("input_value,expected", [
    (1, 2),
    (2, 4),
    (3, 6),
    (10, 20),
])
def test_double_function(input_value, expected):
    """Тест с параметрами"""
    result = double(input_value)
    assert result == expected
```

---

## 6. Покрытие кода

### Текущие требования

Целевое покрытие: **80%** для критических модулей

| Модуль | Целевое пок��ытие |
|--------|-----------------|
| utils/security.py | 95% |
| middleware/auth.py | 90% |
| exceptions.py | 90% |
| models/*.py | 85% |
| routers/*.py | 80% |
| services/*.py | 75% |

### Проверка покрытия

```bash
# Запуск с проверкой минимального покрытия
pytest --cov=app --cov-fail-under=80
```

---

## 7. Best Practices

### Именование тестов

- Используйте описательные имена: `test_<function>_<case>_<expected>`
- Примеры:
  - `test_hash_password_returns_string`
  - `test_verify_password_incorrect_returns_false`
  - `test_login_with_invalid_credentials_returns_401`

### Организация тестов

- Группируйте тесты в классы по функциональности
- Используйте docstrings для описания каждого теста
- Разделяйте unit и integration тесты

### Фикстуры

- Используйте scope="function" для изоляции тестов
- Очищайте ресурсы после тестов
- Избегайте зависимости между тестами

### Асинхронные тесты

- Всегда используйте `@pytest.mark.asyncio`
- Используйте `await` для асинхронных операций
- Закрывайте клиенты после использования

### Mock объектов

```python
from unittest.mock import AsyncMock, MagicMock, patch

# Mock асинхронной функции
@patch("app.module.async_function", new_callable=AsyncMock)
async def test_with_mock(mock_async_func):
    mock_async_func.return_value = {"result": "value"}
    # ...

# Mock синхронной функции
@patch("app.module.sync_function")
def test_with_sync_mock(mock_sync_func):
    mock_sync_func.return_value = "value"
    # ...
```

---

## 8. CI/CD Интеграция

### GitHub Actions пример

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: "3.11"
    
    - name: Install dependencies
      run: |
        cd backend
        pip install -r requirements.txt
        pip install pytest pytest-asyncio pytest-cov
    
    - name: Run tests
      run: |
        cd backend
        pytest --cov=app --cov-fail-under=80 --cov-report=xml
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
      with:
        file: ./backend/coverage.xml
```

---

## 9. Отладка тестов

### Вывод print в тестах

```bash
pytest -s  # Показать вывод print()
```

### Post-mortem отладка

```bash
pytest --pdb  # Запустить pdb при ошибке
```

### Логирование в тестах

```python
import logging

def test_with_logging(caplog):
    """Тест с проверкой логов"""
    with caplog.at_level(logging.INFO):
        some_function()
    
    assert "expected message" in caplog.text
```

---

## 10. Распространенные проблемы

### Problem: asyncio.run() в тестах

**Solution:** Используйте `@pytest.mark.asyncio` и `await`

```python
# Неправильно
def test_async():
    asyncio.run(async_function())

# Правильно
@pytest.mark.asyncio
async def test_async():
    await async_function()
```

### Problem: Изоляция БД между тестами

**Solution:** Используйте `db_session` фикстуру с rollback

```python
@pytest_asyncio.fixture
async def db_session(test_session_maker):
    async with test_session_maker() as session:
        yield session
        await session.rollback()  # Авто-rollback
```

### Problem: Тесты зависят от порядка выполнения

**Solution:** Тесты должны быть независимыми. Используйте отдельные фикстуры.

---

## 11. Расширение набора тестов

### Приоритетные области для добавления тестов

1. **routers/packages.py** - CRUD операции с пакетами
2. **routers/config.py** - Управление конфигурацией
3. **routers/sync.py** - Синхронизация jobs
4. **services/bandersnatch.py** - Сервис синхронизации
5. **services/bandersnatch_wrapper.py** - HTTP wrapper
6. **validators/config_validator.py** - Валидация конфигурации

### Пример добавления теста для роутера

```python
"""tests/test_packages_api.py"""
import pytest
from httpx import AsyncClient

from app.utils.security import create_access_token


class TestPackagesAPI:
    """Тесты для packages API"""
    
    @pytest.mark.asyncio
    async def test_list_packages(self, client, test_user, db_session):
        """Получение списка пакетов"""
        from app.models.package import Package
        
        # Создаем тестовые пакеты
        package = Package(name="test-package", is_active=True)
        db_session.add(package)
        await db_session.commit()
        
        access_token = create_access_token({"sub": str(test_user.id)})
        
        response = await client.get(
            "/api/packages",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
```

---

## 12. Ресурсы

- [pytest документация](https://docs.pytest.org/)
- [pytest-asyncio документация](https://pytest-asyncio.readthedocs.io/)
- [SQLAlchemy тестирование](https://docs.sqlalchemy.org/en/20/orm/testing.html)
- [FastAPI тестирование](https://fastapi.tiangolo.com/tutorial/testing/)
