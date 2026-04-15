# 📚 Полное руководство по индексации локального PyPI-репозитория

## 🎯 Обзор текущего состояния

### Структура репозитория
```
c:/Ollama/pypi/
├── bandersnatch/          # Конфигурация зеркала
│   ├── bandersnatch.conf  # Основная конфигурация (325 пакетов в allowlist)
│   ├── bandersnatch_dev.conf  # Дев-конфигурация (только aiohttp)
│   └── bandersnatch-log.conf  # Настройки логирования
├── packages/              # Хранилище пакетов
│   └── web/
│       ├── simple/        # Simple API индексы (HTML/JSON)
│       └── packages/      # Физические файлы (.whl, .tar.gz)
├── logs/                  # Логи bandersnatch
├── patch/                 # Утилита генерации патчей
│   ├── main.py            # Основной скрипт
│   ├── state_manager.py   # Менеджер состояния
│   └── integrity_check.py # Проверка целостности
└── patches/               # Выходные патчи
```

### Текущая конфигурация (`bandersnatch.conf`)
- **Зеркалируемые пакеты**: 325 пакетов в allowlist (aider, langchain, numpy, pydantic, etc.)
- **Исключённые платформы**: macOS, FreeBSD, Python 2.4-3.6, 3.13-3.15
- **Типы файлов**: sdist, bdist_wheel
- **Политика версий**: latest_release.keep = 1 (только последняя версия)

---

## 🚀 Оптимальный алгоритм полного индексирования

### Этап 1: Подготовка окружения

#### 1.1 Проверка структуры зеркала
```bash
# Проверка наличия обязательных директорий
ls -la packages/web/simple/
ls -la packages/web/packages/

# Проверка логов
ls -la logs/
```

#### 1.2 Валидация конфигурации
```bash
# Проверка синтаксиса конфигурации bandersnatch
docker run --rm -v ./bandersnatch:/conf pypa/bandersnatch:latest \
    bandersnatch -c /conf/bandersnatch.conf help
```

---

### Этап 2: Синхронизация с PyPI

#### 2.1 Запуск зеркала (первичная синхронизация)
```bash
# Запуск bandersnatch в режиме зеркалирования
docker compose -f compose.yaml up bandersnatch

# Принудительная полная синхронизация
docker compose -f compose.yaml run bandersnatch \
    bandersnatch -c /conf/bandersnatch.conf mirror --force
```

#### 2.2 Инкрементальное обновление
```bash
# Обычное обновление (только изменения)
docker compose -f compose.yaml run bandersnatch \
    bandersnatch -c /conf/bandersnatch.conf mirror
```

---

### Этап 3: Индексация Simple API

#### 3.1 Генерация индексов Simple API
Bandersnatch автоматически создаёт индексы в `/web/simple/<package>/`:
- `index.html` - HTML-формат (PEP 503)
- `index.v1_html` - HTML-формат PEP 691
- `index.v1_json` - JSON-формат PEP 691

#### 3.2 Проверка наличия индексов
```bash
# Проверка количества проиндексированных пакетов
ls packages/web/simple/ | wc -l

# Проверка конкретного пакета
ls packages/web/simple/requests/
```

---

### Этап 4: Актуализация метаданных (patch/main.py)

#### 4.1 Запуск индексации сState Manager
```bash
# Запуск скрипта патчерирования
cd patch
docker compose -f docker-compose-patch.yaml up

# С переменными окружения для отладки
docker compose -f docker-compose-patch.yaml run python_req \
    env DEBUG_MODE=true HOURS_WINDOW=24 python main.py
```

#### 4.2 Конфигурация переменных окружения

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `HOURS_WINDOW` | 24 | Временное окно поиска (часы) |
| `MIRROR_PATH` | /opt/packages | Путь к зеркалу |
| `LOG_PATH` | /opt/logs/banderlogfile.log | Путь к логам |
| `OUTPUT_DIR` | /opt/patches | Выходная директория |
| `USE_LOG_PARSER` | true | Парсинг логов bandersnatch |
| `USE_INDEX_FILES` | true | Сканирование Simple API |
| `ARCHIVE_SIMPLE_API` | true | Включать индексы в архив |
| `SHOW_PROGRESS` | true | Показывать прогресс-бар |
| `LAST_SESSION_ONLY` | true | Только последняя сессия |
| `STATE_FILE` | /opt/patches/state.json | Файл состояния |

#### 4.3 Механизм State Manager
Файл [`state_manager.py`](patch/state_manager.py) реализует:
- **Отслеживание mtime**: Сохранение времени модификации индексов
- **Курсор логов**: Позиция последней обработанной строки
- **Инкрементальность**: Обработка только изменений

```json
{
  "last_run": "2026-04-11T20:00:00",
  "index_mtimes": {
    "requests": 1712851200.0,
    "numpy": 1712851300.0
  },
  "processed_log_lines": 15420,
  "version": "1.0"
}
```

---

### Этап 5: Автоматизация процесса

#### 5.1 Скрипт автоматической синхронизации

Создайте файл `pipeline.sh`:

```bash
#!/bin/bash
set -e

echo "🚀 Запуск конвейера обновления PyPI зеркала"

# 1. Синхронизация зеркала
echo "📥 Синхронизация с PyPI..."
docker compose -f compose.yaml run bandersnatch \
    bandersnatch -c /conf/bandersnatch.conf mirror

# 2. Генерация патча
echo "📦 Генерация патча..."
cd patch
docker compose -f docker-compose-patch.yaml up

# 3. Проверка целостности
echo "🔍 Проверка целостности..."
docker compose -f docker-compose-patch.yaml run python_req \
    python integrity_check.py

echo "✅ Конвейер завершён успешно"
```

#### 5.2 Cron-задание (Windows Task Scheduler)

```powershell
# Создайте task.ps1 для автоматизации
$mirrorPath = "c:\Ollama\pypi"
Set-Location $mirrorPath

# Запуск bandersnatch
docker compose run bandersnatch bandersnatch -c /conf/bandersnatch.conf mirror

# Генерация патча
cd patch
docker compose -f docker-compose-patch.yaml up
```

#### 5.3 Docker Compose для расписания

Создайте `docker-compose-cron.yaml`:

```yaml
services:
  pypi-sync:
    image: pypa/bandersnatch:latest
    volumes:
      - ./bandersnatch/:/conf/
      - ./:/srv/pypi/
      - ./logs:/repo/bandersnatch/
    command: >
      sh -c "
        bandersnatch -c /conf/bandersnatch.conf mirror &&
        cd /app && python main.py
      "
    environment:
      - HOURS_WINDOW=24
      - MIRROR_PATH=/srv/pypi/packages
      - LOG_PATH=/repo/bandersnatch/banderlogfile.log
      - OUTPUT_DIR=/srv/pypi/patches
```

---

### Этап 6: Проверка целостности индексации

#### 6.1 Встроенная проверка ([`integrity_check.py`](patch/integrity_check.py))

```bash
# Запуск проверки целостности
docker compose -f docker-compose-patch.yaml run python_req \
    python integrity_check.py
```

Скрипт проверяет:
- ✅ Наличие всех файлов пакетов в Simple API индексах
- ✅ Соответствие имён файлов в индексах
- ✅ Целостность связей packages ↔ simple

#### 6.2 Ручная верификация

```bash
# Проверка соответствия количества пакетов
echo "Пакетов в Simple API:"
ls packages/web/simple/ | wc -l

echo "Уникальных пакетов в packages:"
find packages/web/packages -name "*.whl" -o -name "*.tar.gz" | \
    xargs -n1 basename | cut -d'-' -f1 | sort -u | wc -l

# Проверка хэшей в манифесте
cd patches
python -c "
import json, hashlib
with open('pypi_patch_manifest.json') as f:
    manifest = json.load(f)
for pkg in manifest['packages']:
    if pkg.get('sha256'):
        print(f\"✓ {pkg['filename']}: {pkg['sha256'][:16]}...\")
"
```

#### 6.3 Валидация Simple API формата

```bash
# Проверка HTML-индексов на соответствие PEP 503
for index in packages/web/simple/*/index.html; do
    if ! grep -q '<a href=' "$index"; then
        echo "⚠️ Проблемы с $index"
    fi
done

# Проверка JSON-индексов на соответствие PEP 691
for json in packages/web/simple/*/index.v1_json; do
    python -c "import json; json.load(open('$json'))" 2>/dev/null || \
        echo "⚠️ Invalid JSON: $json"
done
```

---

## 📊 Метрики и мониторинг

### Ключевые показатели

| Метрика | Команда для проверки |
|---------|---------------------|
| Количество пакетов | `ls packages/web/simple/ \| wc -l` |
| Общий размер зеркала | `du -sh packages/` |
| Количество файлов | `find packages/web/packages -type f \| wc -l` |
| Размер последнего патча | `ls -lh patches/*.tar.gz \| tail -1` |
| Статус state.json | `cat patches/state.json \| jq .processed_log_lines` |

### Логирование

Файл [`logs/banderlogfile.log`](logs/banderlogfile.log) содержит:
- Время начала/окончания сессии
- Список загруженных пакетов
- Ошибки и предупреждения

---

## 🔧 Решение проблем

### Проблема 1: Пакеты не видны в Simple API

**Симптомы**: Файлы есть в `packages/web/packages/`, но нет в `packages/web/simple/`

**Решение**:
```bash
# Принудительная регенерация индексов
docker compose -f compose.yaml run bandersnatch \
    bandersnatch -c /conf/bandersnatch.conf mirror --force
```

### Проблема 2: State Manager потерял состояние

**Симптомы**: Скрипт обрабатывает все пакеты заново

**Решение**:
```bash
# Сброс состояния
rm patches/state.json

# Перезапуск с полной индексацией
docker compose -f docker-compose-patch.yaml up
```

### Проблема 3: Логи не парсятся

**Симптомы**: `parse_bandersnatch_log` возвращает 0 пакетов

**Решение**:
```bash
# Проверка формата логов
head -50 logs/banderlogfile.log

# Проверка маркеров сессии
grep -E "No status file to move|Initialized project plugin" logs/banderlogfile.log

# Отключение фильтрации сессии
docker compose -f docker-compose-patch.yaml run python_req \
    env LAST_SESSION_ONLY=false python main.py
```

### Проблема 4: Пустые файлы в зеркале

**Симптомы**: Файлы размером 0 байт

**Решение**:
```bash
# Поиск и удаление пустых файлов
find packages/web/packages -size 0 -delete

# Повторная синхронизация
docker compose run bandersnatch bandersnatch -c /conf/bandersnatch.conf mirror
```

---

## 📈 Оптимизация производительности

### Рекомендации

1. **Использование SSD**: Зеркало PyPI требует быстрого доступа к множеству мелких файлов
2. **Увеличение workers**: В `bandersnatch.conf` установлено `workers = 10`
3. **Кэширование DNS**: Настройте локальный DNS-кэш
4. **Регулярная очистка**: Удаляйте старые патчи из `patches/`

### Настройка для продакшена

```ini
[mirror]
workers = 20              ; Увеличить для быстрых соединений
timeout = 60              ; Увеличить таймаут
global-timeout = 14400    ; 4 часа для больших обновлений
hash-index = true         ; Включить хэширование индексов
json = true               ; Генерировать JSON-индексы
```

---

## 📋 Чеклист развёртывания

- [ ] Проверена конфигурация `bandersnatch.conf`
- [ ] Запущена первичная синхронизация
- [ ] Сгенерированы Simple API индексы
- [ ] Настроен `state_manager.py`
- [ ] Протестирована генерация патчей
- [ ] Настроена автоматизация (cron/task scheduler)
- [ ] Настроено логирование и мониторинг
- [ ] Проведена проверка целостности
- [ ] Документированы процедуры восстановления

---

## 🔗 Дополнительные ресурсы

- [Bandersnatch Documentation](https://bandersnatch.readthedocs.io/)
- [PEP 503 - Simple Repository API](https://peps.python.org/pep-0503/)
- [PEP 691 - JSON-based Simple API](https://peps.python.org/pep-0691/)
- [PyPI Mirror Guide](https://wiki.archlinux.org/title/PyPI#Mirror)
