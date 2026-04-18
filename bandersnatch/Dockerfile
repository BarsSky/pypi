# =============================================================================
# Bandersnatch Mirror с HTTP Wrapper для управления и мониторинга
# =============================================================================
# Этот Dockerfile создает образ bandersnatch с дополнительным wrapper-скриптом,
# который предоставляет HTTP API для:
# - Получения статуса синхронизации
# - Потоковой передачи логов (SSE)
# - Управления процессом bandersnatch (старт, стоп, рестарт)
# - Health check endpoint
# =============================================================================

FROM pypa/bandersnatch:latest

# Переменные окружения для wrapper
ENV WRAPPER_HOST=0.0.0.0
ENV WRAPPER_PORT=8080
ENV BANDERSNATCH_CONFIG=/conf/bandersnatch.conf
ENV MIRROR_PATH_INTERNAL=/srv/pypi/packages
ENV LOG_PATH=/repo/bandersnatch

# Установка дополнительных зависимостей для wrapper
# (большинство уже есть в базовом образе bandersnatch)
RUN pip install --no-cache-dir \
    beautifulsoup4 \
    && rm -rf /root/.cache/pip

# Копирование wrapper-скрипта
COPY wrapper.py /usr/local/bin/wrapper.py

# Делаем wrapper исполняемым
RUN chmod +x /usr/local/bin/wrapper.py

# Создание директорий (если не существуют)
RUN mkdir -p /conf /srv/pypi/packages /repo/bandersnatch

# Порт для HTTP API wrapper
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# Точка входа - запускаем wrapper, который управляет bandersnatch
# Wrapper автоматически запускает bandersnatch при старте
ENTRYPOINT ["/usr/local/bin/wrapper.py"]
