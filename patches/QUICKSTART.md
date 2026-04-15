# ⚡ Быстрый старт: Индексация PyPI репозитория

## 📋 Краткое руководство

### 1. Первичная настройка

```bash
# Проверка структуры проекта
ls -la

# Проверка конфигурации bandersnatch
cat bandersnatch/bandersnatch.conf
```

### 2. Запуск зеркала

```bash
# Запуск bandersnatch для синхронизации
docker compose -f compose.yaml up -d

# Просмотр логов в реальном времени
docker logs -f bandersnatch-mirror

# Остановка после завершения
docker compose -f compose.yaml stop
```

### 3. Генерация патча (инкрементально)

```bash
# Запуск скрипта патчерирования
cd patch
docker compose -f docker-compose-patch.yaml up

# Патчи сохраняются в ../patches/
```

### 4. Полное переиндексирование

```bash
# Windows PowerShell
.\pipeline.ps1 --full-reindex

# Linux/Mac
./pipeline.sh --full-reindex
```

### 5. Проверка целостности

```bash
cd patch
docker compose -f docker-compose-patch.yaml run --rm python_req python integrity_check.py
```

---

## 🎯 Команды для ежедневного использования

| Задача | Команда |
|--------|---------|
| Синхронизация | `docker compose run bandersnatch bandersnatch -c /conf/bandersnatch.conf mirror` |
| Инкрементальный патч | `cd patch && docker compose -f docker-compose-patch.yaml up` |
| Полная переиндексация | `./pipeline.sh --full-reindex` |
| Проверка целостности | `./pipeline.sh --index-only` |
| Только синхронизация | `./pipeline.sh --sync-only` |

---

## 📁 Структура выходных файлов

После запуска генератора патчей в директории `patches/` создаются:

```
patches/
├── pypi_patch_20260411_120000.tar.gz    # Архив с пакетами
├── pypi_patch_20260411_120000_manifest.json  # JSON-манифест
├── pypi_patch_20260411_120000_requirements.txt  # Список пакетов
├── pypi_patch_20260411_120000_details.csv  # Детали файлов
├── full_manifest_20260411_120000.json    # Полный манифест (при --full-reindex)
├── state.json                             # Состояние индексации
└── pipeline_report_20260411_120000.txt   # Отчёт конвейера
```

---

## 🔧 Переменные окружения

| Переменная | Значение по умолчанию | Описание |
|------------|----------------------|----------|
| `HOURS_WINDOW` | 24 | Временное окно поиска обновлений (часы) |
| `DEBUG_MODE` | false | Режим отладки |
| `USE_LOG_PARSER` | true | Использовать парсинг логов |
| `USE_INDEX_FILES` | true | Сканировать индексные файлы |
| `LAST_SESSION_ONLY` | true | Только последняя сессия bandersnatch |

---

## 🐛 Решение проблем

### Ошибка: "Файл не найден"
```bash
# Проверьте пути в переменных окружения
echo $MIRROR_PATH
echo $LOG_PATH

# Убедитесь, что файлы существуют
ls -la packages/web/simple/
ls -la logs/
```

### Ошибка: "Docker не найден"
```bash
# Установите Docker Desktop для Windows/Mac
# Или docker.io для Linux
```

### Пустой лог
```bash
# Запустите bandersnatch вручную
docker compose run bandersnatch bandersnatch -c /conf/bandersnatch.conf mirror --force
```

---

## 📊 Мониторинг состояния

```bash
# Проверка состояния индексации
cat patches/state.json | jq .

# Количество обработанных строк лога
jq '.processed_log_lines' patches/state.json

# Последний запуск
jq '.last_run' patches/state.json
```

---

## 📖 Дополнительная документация

- [`complete_indexing_guide.md`](complete_indexing_guide.md) - Полное руководство
- [`indexing_optimization.md`](indexing_optimization.md) - Оптимизация индексации
- [`../README.MD`](../README.MD) - Основная документация проекта
