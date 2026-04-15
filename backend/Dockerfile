FROM python:3.11-slim

WORKDIR /app

# Установка системных зависимостей
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Обновление pip
RUN pip install --upgrade pip

# Копирование requirements
COPY requirements.txt .

# Установка Python зависимостей с подробным выводом
RUN pip install -r requirements.txt 2>&1 | tee /tmp/pip_install.log || (echo "PIP INSTALL FAILED" && cat /tmp/pip_install.log && exit 1)

# Копирование приложения
COPY . .

# Создание non-root пользователя
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Переменная окружения для Python
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Экспортируемый порт
EXPOSE 8000

# Команда запуска
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
