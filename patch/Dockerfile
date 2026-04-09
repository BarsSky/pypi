# PyPI Offline Patch Creator Docker Image
# Оптимизированный образ для сбора пакетов из bandersnatch

FROM python:3.11-slim

# Метаданные образа
LABEL maintainer="pypi-patch"
LABEL description="PyPI Offline Patch Creator with optimized log parsing"
LABEL version="1.0"

# Установка рабочей директории
WORKDIR /app

# Установка зависимостей
# tqdm опционален - скрипт работает и без него (fallback на ProgressBar)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt || \
    echo "⚠️ tqdm не установлен, будет использоваться встроенный прогресс-бар"

# Копирование скрипта
COPY main.py .

# Создание директорий по умолчанию (могут быть переопределены через переменные окружения)
RUN mkdir -p /opt/packages /opt/logs /opt/patches

# Переменные окружения по умолчанию
ENV HOURS_WINDOW=24
ENV MIRROR_PATH=/opt/packages
ENV LOG_PATH=/opt/logs/banderlogfile.log
ENV OUTPUT_DIR=/opt/patches
ENV DEBUG_MODE=false
ENV USE_LOG_PARSER=true
ENV USE_INDEX_FILES=true
ENV ARCHIVE_SIMPLE_API=true
ENV SHOW_PROGRESS=true
ENV LAST_SESSION_ONLY=true

# Команда для запуска скрипта
ENTRYPOINT ["python", "main.py"]
