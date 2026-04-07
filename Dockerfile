FROM pypa/bandersnatch:latest

# Копируем локальную папку с плагинами внутрь контейнера
COPY bandersnatch-plugins /tmp/bandersnatch-plugins

# Устанавливаем плагины из локальной папки
RUN pip install --no-cache-dir /tmp/bandersnatch-plugins && \
    rm -rf /tmp/bandersnatch-plugins