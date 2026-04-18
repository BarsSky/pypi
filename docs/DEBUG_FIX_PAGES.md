# Исправление ошибок на страницах Sync, Repository и Dashboard

## Проблема

На скриншотах были выявлены следующие проблемы:

1. **Страница Sync** - ошибка "Request failed with status code 404"
2. **Страница Repository** - ошибка "Request failed with status code 404" и пустой список файлов
3. **Dashboard** - статус контейнера "Not Found"

## Причины проблем

### 1. Отсутствующий импорт `settings` в `docker.py`

В файле [`backend/app/routers/docker.py`](backend/app/routers/docker.py) использовалась переменная `settings.PYPI_MIRROR_PATH`, но отсутствовал импорт `settings` из `app.config`.

**Решение:** Добавлен импорт:
```python
from app.config import settings
```

### 2. Неправильное получение пути к репозиторию

Функции использовали `os.environ.get("REPO_PATH")`, что не соответствует конфигурации проекта.

**Решение:** Изменено на использование `settings.PYPI_MIRROR_PATH` с преобразованием в абсолютный путь:
```python
repo_path = Path(settings.PYPI_MIRROR_PATH)
if not repo_path.is_absolute():
    repo_path = Path.cwd() / repo_path
```

### 3. Недостаточное логирование

Отсутствие логов затрудняло диагностику проблем.

**Решение:** Добавлено логирование через `structlog` в backend и `console.log` в frontend.

## Внесенные изменения

### Backend (`backend/app/routers/docker.py`)

1. **Добавлены импорты:**
   ```python
   import os
   import shutil
   import mimetypes
   from pathlib import Path
   from fastapi import Response
   from app.config import settings
   ```

2. **Обновлены функции работы с репозиторием:**
   - `list_repository()` - добавлено логирование и исправлен путь
   - `get_repository_info()` - добавлено логирование и исправлен путь
   - `download_file()` - добавлено логирование и исправлен путь
   - `delete_file()` - добавлено логирование и исправлен путь

### Frontend

#### `frontend/src/store/dockerSlice.ts`

1. Доб��влена обработка ошибок с `rejectWithValue` для всех async thunk
2. Добавлено логирование в консоль для отладки
3. Улучшена обработка ошибок в редюсерах

#### `frontend/src/store/syncSlice.ts`

1. Добавлена обработка ошибок с `rejectWithValue` для всех async thunk
2. Добавлено логирование в консоль для отладки
3. Улучшена обработка состояний pending/fulfilled/rejected

#### `frontend/src/api/client.ts`

1. Добавлено логирование запросов и ответов
2. Улучшена обработка ошибок 401, 403, 404
3. Добавлено логирование процесса refresh токена

#### `frontend/src/pages/Sync.tsx`

Добавлено логирование при инициализации и выполнении действий.

#### `frontend/src/pages/Repository.tsx`

Добавлено логирование при загрузке содержимого репозитория.

#### `frontend/src/pages/Dashboard.tsx`

Добавлено логирование при инициализации и выполнении действий.

## Тестирование

### 1. Проверка backend

```bash
# Запуск backend в режиме разработки
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --log-level debug
```

Проверьте логи на наличие ошибок импорта.

### 2. Проверка frontend

```bash
# Установка зависимостей
cd frontend
npm install

# Запуск в режиме разработки
npm run dev
```

Откройте консоль браузера (F12) и проверьте логи:
- `[API] Request:` - показывает все API запросы
- `[API] Response:` - показывает ответы сервера
- `[Sync]`, `[Repository]`, `[Dashboard]` - логи компонентов

### 3. Проверка API endpoints

```bash
# Проверка доступности Docker
curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8000/api/docker/check

# Проверка списка репозитория
curl -H "Authorization: Bearer YOUR_TOKEN" "http://localhost:8000/api/docker/repository/list?path="

# Проверка статуса контейнера
curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8000/api/docker/status
```

### 4. Проверка в Docker Compose

```bash
# Пересборка и запуск
docker compose down
docker compose build
docker compose up -d

# Просмотр логов
docker compose logs -f backend
docker compose logs -f frontend
```

## Ожидаемые результаты

После применения исправлений:

1. **Страница Sync** - должна загружаться без ошибок 404, отображать статус контейнера и историю синхронизаций
2. **Страница Repository** - должна показывать содержимое директории репозитория
3. **Dashboard** - должен корректно отображать статус контейнера и статистику синхронизации

## Дополнительные проверки

1. Убедитесь, что директория `PYPI_MIRROR_PATH` существует
2. Проверьте, что токен аутентификации действителен
3. Убедитесь, что backend сервис доступен через nginx proxy

## Отладка

Если проблемы сохраняются, проверьте:

1. Логи backend в консоли или через `docker compose logs backend`
2. Логи frontend в консоли браузера
3. Network tab в браузере (F12 -> Network) для проверки API запросов
4. Что переменная окружения `PYPI_MIRROR_PATH` установлена корректно
