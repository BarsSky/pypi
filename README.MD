# PyPI Offline Patch Creator

[English](#pypi-offline-patch-creator) | [Русский](#pypi-offline-patch-creator-русский)

<a name="pypi-offline-patch-creator"></a>
## PyPI Offline Patch Creator

This project provides a specialized toolset for managing a local PyPI mirror (using `bandersnatch`) and generating incremental "patches" of Python packages. These patches are designed to be transferred to air-gapped (offline) environments to keep them synchronized with the latest package updates.

## 🚀 Functionality

The core of the system is the `patch/main.py` script, which automates the identification and collection of recently updated Python packages from a local mirror.

### Package Discovery Mechanisms
The tool employs three tiered strategies to identify new or updated packages within a specified time window (`HOURS_WINDOW`):

1.  **Bandersnatch Log Parsing (Primary):** Scans the mirror's log files for `Downloading:` entries to identify exactly which files were fetched.
2.  **Simple API Index Scanning:** Analyzes `index.html` and JSON index files in the `/web/simple` directory to detect modified package indices.
3.  **Filesystem MTime Scan (Fallback):** Performs a recursive search of the mirror directory for files (`.whl`, `.tar.gz`, `.zip`) modified within the time window.

### Patch Generation Process
Once packages are identified, the tool generates a deployment bundle consisting of:
- **Compressed Archive (`.tar.gz`):** A collection of the identified package files, preserving their relative paths from the mirror.
- **JSON Manifest:** A detailed metadata file containing timestamps, source of discovery, and a list of all included packages.
- **Requirements File (`_requirements.txt`):** A flat list of package names for easy installation via `pip`.
- **Details CSV (`_details.csv`):** A tabular report of filenames, sizes, and sources for auditing.

## 🔄 Execution Workflow

For a successful deployment and update cycle, follow this sequential workflow:

### 1. Configuration
Generate and verify the initial configuration file for the mirror:
- File: `bandersnatch/bandersnatch.conf`

### 2. Deployment
Start the mirroring services using Docker Compose:
```bash
docker compose -f compose.yaml up -d
```

### 3. Regeneration Logic (If applicable)
If you need to perform a clean re-generation of the mirror or state:
- **Cleanup:** Remove all `generation` and `todo` files within the `packages/` directory to prevent stale data.
- **Rebuild:** Force a rebuild of the containers to ensure a clean environment:
  ```bash
  docker compose -f compose.yaml up -d --build --force-recreate
  ```

### 4. Patch Generation
Generate the incremental update bundle using the patch utility:
```bash
cd patch
docker compose -f docker-compose-patch.yaml up
```
*Note: By default, this process ingests and processes logs from the bandersnatch service located in the `@/logs` directory.*

## 🛠 Technical Architecture

### Project Structure
- `bandersnatch/`: Configuration and requirements for the PyPI mirror.
- `patch/`: The patch generation engine, including the Python logic and Docker environment.
- `packages/`: Storage for the mirrored PyPI repository.
- `logs/`: Bandersnatch operational logs used for discovery.
- `patches/`: Output directory for generated patch archives and manifests.

### Configuration
The system is configured via environment variables:
- `HOURS_WINDOW`: Time window for detecting updates (default: 24h).
- `MIRROR_PATH`: Path to the local PyPI mirror.
- `LOG_PATH`: Path to the bandersnatch log file.
- `OUTPUT_DIR`: Destination for generated patches.
- `USE_LOG_PARSER` / `USE_INDEX_FILES`: Toggles for discovery methods.

## 📦 Usage

The patch creator is containerized for consistent execution. It can be deployed using the provided `compose.yaml` or the specific `patch/Dockerfile`.

1. **Initialize Mirror:** Configure and run `bandersnatch` to synchronize with PyPI.
2. **Generate Patch:** Run the `patch/main.py` script (via Docker) to collect updates.
3. **Deploy:** Transfer the resulting `.tar.gz` and manifest to the offline machine.

---

<a name="pypi-offline-patch-creator-русский"></a>
# PyPI Offline Patch Creator (Русский)

Этот проект предоставляет специализированный набор инструментов для управления локальным зеркалом PyPI (с использованием `bandersnatch`) и создания инкрементальных «патчей» Python-пакетов. Эти патчи предназначены для переноса в изолированные (оффлайн) среды для синхронизации с последними обновлениями пакетов.

## 🚀 Функциональность

Ядром системы является скрипт `patch/main.py`, который автоматизирует поиск и сбор недавно обновленных Python-пакетов из локального зеркала.

### Механизмы обнаружения пакетов
Инструмент использует три уровня стратегий для поиска новых или обновленных пакетов в заданном временном окне (`HOURS_WINDOW`):

1.  **Парсинг логов Bandersnatch (Основной):** Сканирует лог-файлы зеркала на наличие записей `Downloading:`, чтобы точно определить, какие файлы были загружены.
2.  **Сканирование индексов Simple API:** Анализирует файлы `index.html` и JSON-индексы в директории `/web/simple` для обнаружения измененных индексов пакетов.
3.  **Сканирование MTime файловой системы (Резервный):** Выполняет рекурсивный поиск в директории зеркала файлов (`.whl`, `.tar.gz`, `.zip`), измененных в течение заданного времени.

### Процесс генерации патча
После идентификации пакетов инструмент создает пакет для развертывания, состоящий из:
- **Сжатого архива (`.tar.gz`):** Коллекция найденных файлов пакетов с сохранением их относительных путей из зеркала.
- **JSON-манифеста:** Подробный файл метаданных, содержащий временные метки, источник обнаружения и список всех включенных пакетов.
- **Файла зависимостей (`_requirements.txt`):** Плоский список имен пакетов для простой установки через `pip`.
- **CSV-файла с деталями (`_details.csv`):** Табличный отчет с именами файлов, их размерами и источниками для аудита.

## 🔄 Порядок выполнения (Workflow)

Для успешного развертывания и цикла обновления следуйте этому последовательному процессу:

### 1. Конфигурация
Создайте и проверьте начальный конфигурационный файл зеркала:
- Файл: `bandersnatch/bandersnatch.conf`

### 2. Развертывание
Запустите сервисы зеркалирования с помощью Docker Compose:
```bash
docker compose -f compose.yaml up -d
```

### 3. Логика перегенерации (если применимо)
Если необходимо выполнить чистую перегенерацию зеркала или состояния:
- **Очистка:** Удалите все файлы `generation` и `todo` в директории `packages/`, чтобы избежать использования устаревших данных.
- **Пересборка:** Принудительно пересоберите контейнеры для обеспечения чистого состояния:
  ```bash
  docker compose -f compose.yaml up -d --build --force-recreate
  ```

### 4. Генерация патча
Создайте пакет инкрементального обновления с помощью утилиты патчей:
```bash
cd patch
docker compose -f docker-compose-patch.yaml up
```
*Примечание: По умолчанию этот процесс поглощает и обрабатывает логи сервиса bandersnatch, расположенные в директории `@/logs`.*

## 🛠 Техническая архитектура

### Структура проекта
- `bandersnatch/`: Конфигурация и зависимости для зеркала PyPI.
- `patch/`: Движок генерации патчей, включая Python-логику и Docker-окружение.
- `packages/`: Хранилище для зеркалированного репозитория PyPI.
- `logs/`: Операционные логи Bandersnatch, используемые для обнаружения.
- `patches/`: Выходная директория для созданных архивов патчей и манифестов.

### Конфигурация
Система настраивается через переменные окружения:
- `HOURS_WINDOW`: Временное окно для обнаружения обновлений (по умолчанию: 24ч).
- `MIRROR_PATH`: Путь к локальному зеркалу PyPI.
- `LOG_PATH`: Путь к лог-файлу bandersnatch.
- `OUTPUT_DIR`: Директория для сохранения созданных патчей.
- `USE_LOG_PARSER` / `USE_INDEX_FILES`: Переключатели методов обнаружения.

## 📦 Использование

Инструмент контейнеризирован для обеспечения стабильного выполнения. Его можно развернуть с помощью предоставленного `compose.yaml` или конкретного `patch/Dockerfile`.

1. **Инициализация зеркала:** Настройте и запустите `bandersnatch` для синхронизации с PyPI.
2. **Генерация патча:** Запустите скрипт `patch/main.py` (через Docker) для сбора обновлений.
3. **Развертывание:** Перенесите полученный архив `.tar.gz` и манифест на оффлайн-машину.
