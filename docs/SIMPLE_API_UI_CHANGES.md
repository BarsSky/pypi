# Изменения в отображении репозитория в стиле Simple API

## Обзор

Изменения позволяют отображать пакеты в стиле PyPI Simple API, который формирует bandersnatch, вместо физической структуры папок.

## Изменения в бэкенде

### 1. Новые схемы данных (`backend/app/schemas/package.py`)

```python
class SimpleAPIFile(BaseModel):
    """Файл в Simple API (PEP 691)"""
    filename: str
    url: str
    hashes: dict[str, str] = {}
    requires_python: str | None = None
    size: int | None = None
    upload_time: str | None = None
    yanked: bool = False

class SimpleAPIPackage(BaseModel):
    """Пакет в Simple API формате"""
    name: str
    versions: list[str] = []
    files: list[SimpleAPIFile] = []
    meta: dict | None = None
    last_serial: int | None = None

class RepositoryPackage(BaseModel):
    """Пакет репозитория для отображения в UI"""
    name: str
    path: str
    type: str = "package"
    versions: list[str] = []
    files_count: int = 0
    total_size: int = 0
    last_modified: str | None = None
    last_serial: int | None = None
```

### 2. Новые endpoint'ы (`backend/app/routers/docker.py`)

#### `GET /api/docker/repository/list?simple_api=true`
Возвращает список пакетов в стиле Simple API:
- Группировка по имени пакета
- Количество версий и файлов
- Общий размер пакета

#### `GET /api/docker/repository/package/{package_name}`
Детальная информация о пакете:
- Все версии
- Список файлов с метаданными
- Статистика по типам файлов (wheel, sdist, zip)

#### `GET /api/docker/repository/package/{package_name}/files?version=X.Y.Z`
Список файлов конкретной версии пакета

### 3. Парсинг Simple API

Функция `_parse_simple_api_index()` поддерживает:
- **JSON формат (PEP 691)**: `index.v1_json`
- **HTML формат (PEP 503)**: `index.html`

## Изменения во фронтенде

### `frontend/src/pages/Repository.tsx`

Новый интерфейс отображает:

1. **Список пакетов** (таблица):
   - Имя пакета
   - Количество версий
   - Количество файлов
   - Общий размер

2. **Детали пакета**:
   - Заголовок с названием и статистикой
   - Карточки с типами файлов (wheel, sdist, etc.)
   - Табы по версиям
   - Таблица файлов с:
     - Именем файла
     - Размером
     - Требуемой версией Python
     - Датой загрузки
     - Кнопкой скачивания

## Новые зависимости

### Backend
```
beautifulsoup4>=4.12.0  # Для парсинга HTML индексов
```

## Структура Simple API

```
packages/
└── web/
    ├── simple/              # Simple API индексы
    │   ├── requests/
    │   │   ├── index.html       # PEP 503 HTML формат
    │   │   └── index.v1_json    # PEP 691 JSON формат
    │   ├── numpy/
    │   └── ...
    └── packages/            # Физические файлы
        ├── d7/8e/7540e8a2036f79a125c1d2ebadf69ed7901608859186c856fa0388ef4197/
        │   └── requests-2.33.1-py3-none-any.whl
        └─��� ...
```

## Пример ответа API

### GET /api/docker/repository/list

```json
{
  "path": "",
  "items": [
    {
      "name": "requests",
      "path": "web/simple/requests",
      "type": "package",
      "versions": ["2.33.1"],
      "files_count": 2,
      "total_size": 199067,
      "last_serial": 35624791
    }
  ],
  "total": 1,
  "simple_api": true
}
```

### GET /api/docker/repository/package/requests

```json
{
  "name": "requests",
  "path": "web/simple/requests",
  "type": "package",
  "versions": ["2.33.1"],
  "versions_count": 1,
  "files": [
    {
      "filename": "requests-2.33.1-py3-none-any.whl",
      "url": "../../packages/d7/8e/.../requests-2.33.1-py3-none-any.whl",
      "hashes": {"sha256": "4e6d1ef462f3626a1f0a0a9c42dd93c63bad33f9f1c1937509b8c5c8718ab56a"},
      "requires_python": ">=3.10",
      "size": 64947,
      "upload_time": "2026-03-30T16:09:13.830020Z",
      "yanked": false
    }
  ],
  "files_count": 2,
  "total_size": 199067,
  "file_types": {
    "wheel": 1,
    "sdist": 1
  },
  "last_serial": 35624791
}
```

## Тестирование

1. Запустите backend:
   ```bash
   docker compose up backend
   ```

2. Откройте Swagger UI: `http://localhost:8000/docs`

3. Проверьте endpoint'ы:
   - `GET /api/docker/repository/list?simple_api=true`
   - `GET /api/docker/repository/package/requests`

4. Проверьте фронтенд:
   - Откройте страницу Repository в веб-интерфейсе
   - Убедитесь, что пакеты отображаются в виде списка
   - Кликните на пакет для просмотра деталей

## Обратная совместимость

Параметр `simple_api=false` (или не указан) возвращает старую физическую структуру папок для совместимости с существующим кодом.
