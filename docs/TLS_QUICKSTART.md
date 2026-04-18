# 🔐 Быстрый старт с HTTPS/TLS

## Автоматическая генерация самоподписных сертификатов

Начиная с этой версии, самоподписные TLS сертификаты генерируются автоматически при первом запуске.

## Важно: HTTPS vs Docker TLS

Этот проект поддерживает **два независимых у��овня TLS**:

| Уровень | Описание | Требуется настройка хоста |
|---------|----------|--------------------------|
| **HTTPS для веб-интерфейса** | Шифрование между браузером и nginx | ❌ Нет |
| **TLS для Docker daemon** | mTLS аутентификация backend → Docker | ✅ Да |

### По умолчанию (рекомендуется для разработки)

- ✅ **HTTPS для веб-интерфейса** работает автоматически
- ❌ **Docker TLS** отключен (backend подключается через TCP порт 2375)

## Настройка портов Frontend

### Через файл .env

Создайте файл `.env` в корне проекта для настройки портов:

```bash
# Нестандартные порты для разработки (чтобы не занимать 80/443)
NGINX_HTTP_PORT=8080
NGINX_HTTPS_PORT=8443

# Или для production
NGINX_HTTP_PORT=9080
NGINX_HTTPS_PORT=9443
```

### Примеры конфигураций

| Сценарий | HTTP порт | HTTPS порт |
|----------|-----------|------------|
| По умолчанию | 80 | 443 |
| Разработка (без root) | 8080 | 8443 |
| Альтернативные | 9080 | 9443 |
| High ports | 8000 | 8443 |

### Запуск с HTTPS (без Docker TLS)

```bash
# Просто запустите с профилем tls для генерации сертификатов HTTPS
docker compose --profile tls -f compose.yaml -f docker-compose.tls.yaml up -d
```

Сервис `certgen` автоматически:
- Проверит наличие существующих сертификатов
- Если сертификатов нет - сгенерирует новые самоподписные сертификаты
- Если сертификаты существуют - пропустит генерацию

### Проверка работы HTTPS

```bash
# Проверка HTTPS подключения (самоподписные сертификаты требуют -k)
# Для стандартных портов:
curl -k https://localhost

# Для нестандартных портов (например, 8443):
curl -k https://localhost:8443

# Проверка редиректа HTTP -> HTTPS
curl -I http://localhost:8080

# Должен вернуть 301 Redirect на HTTPS
```

## 🚀 Автоматическая настройка Docker TLS

Для включения **Docker TLS** (mTLS аутентификация) используйте скрипты автоматической настройки.

### Windows (PowerShell от администратора)

```powershell
# Настройка Docker TLS
.\scripts\setup-docker-tls.ps1

# Проверка настройки
.\scripts\verify-docker-tls.ps1

# Удаление настройки
.\scripts\setup-docker-tls.ps1 -Uninstall
```

### Linux (sudo)

```bash
# Настройка Docker TLS
sudo ./scripts/setup-docker-tls.sh

# Проверка настройки
openssl verify -CAfile ./certs/docker-tls-files/ca.pem ./certs/docker-tls-files/server-cert.pem

# Удаление настройки
sudo ./scripts/setup-docker-tls.sh --uninstall
```

### После настройки

1. Перезапустите Docker Desktop / Docker daemon
2. Включите TLS в `docker-compose.tls.yaml` (раскомментируйте секцию backend)
3. Запустите проект:

```bash
docker compose --profile tls -f compose.yaml -f docker-compose.tls.yaml up -d
```

## Структура сертификатов

```
certs/
└── docker-tls-files/
    ├── ca.pem              # CA сертификат (публичный)
    ├── cert.pem            # Клиентский сертификат (для Docker)
    ├── key.pem             # Клиентский ключ (для Docker)
    ├── server-cert.pem     # Серверный сертификат (для nginx HTTPS)
    └── server-key.pem      # Серверный ключ (для nginx HTTPS)
```

## Ручная генерация сертификатов

Если нужна ручная генерация (например, для перевыпуска):

### Linux/Mac

```bash
./scripts/certgen.sh
```

### Windows PowerShell

```powershell
docker run --rm -v ${PWD}/certs/docker-tls-files:/certs alpine:latest sh /scripts/certgen.sh
```

### Через Docker Compose

```bash
docker compose --profile tls run --rm certgen
```

## Настройка переменных окружения

Создайте файл `.env` для настройки параметров:

```bash
# =============================================================================
# Порты Frontend
# =============================================================================
# HTTP порт (по умолчанию: 80)
NGINX_HTTP_PORT=8080

# HTTPS порт (по умолчанию: 443)
NGINX_HTTPS_PORT=8443

# =============================================================================
# Параметры сертификатов
# =============================================================================
CERT_DAYS=365
CERT_CN=pypi.skynas.ru
CERT_ORG=PyPI Mirror Manager

# =============================================================================
# Docker TLS
# =============================================================================
DOCKER_TLS_HOSTNAME=localhost
DOCKER_TLS_CERT_PATH=./certs/docker-tls
```

## Добавление CA в доверенные (опционально)

### Windows

1. Скопируйте `certs/docker-tls-files/ca.pem` в `%USERPROFILE%\AppData\Local\Microsoft\Credentials`
2. Или импортируйте через `certmgr.msc` в "Trusted Root Certification Authorities"

### Linux (Ubuntu/Debian)

```bash
sudo cp ./certs/docker-tls-files/ca.pem /usr/local/share/ca-certificates/
sudo update-ca-certificates
```

### macOS

```bash
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain ./certs/docker-tls-files/ca.pem
```

## Продление сертификатов

Через год сертификаты истекут. Для продления:

```bash
# Удалите старые сертификаты
rm -rf certs/docker-tls-files/*.pem

# Запустите генерацию заново
docker compose --profile tls run --rm certgen
```

## Отладка

### Проверка сертификата

```bash
# Информация о серверном сертификате
openssl x509 -in certs/docker-tls-files/server-cert.pem -text -noout

# Проверка цепочки
openssl verify -CAfile certs/docker-tls-files/ca.pem certs/docker-tls-files/server-cert.pem
```

### Логи certgen

```bash
docker compose logs certgen
```

### Проверка HTTPS

```bash
# Детальная информация о подключении
curl -kv https://localhost

# Проверка версии TLS
openssl s_client -connect localhost:443 -tls1_2 </dev/null 2>/dev/null | grep -E "Protocol|Cipher"
```

## Решение проблем

### Ошибка: "certificate signed by unknown authority"

Браузер не доверяет самоподписному сертификату. Решение:
1. Добавьте CA сертификат в доверенные (см. выше)
2. Или используйте `-k` флаг в curl для тестирования

### Ошибка: "certificate has expired"

Сертификаты истекли. Перегенерируйте их:
```bash
rm -rf certs/docker-tls-files/*.pem
docker compose --profile tls run --rm certgen
```

### Frontend не запускается после certgen

Убедитесь, что certgen успешно завершился:
```bash
docker compose logs certgen
```

Проверьте наличие файлов:
```bash
ls -la certs/docker-tls-files/*.pem
```

## Безопасность

⚠️ **Важно**: Самоподписные сертификаты подходят только для:
- Разработки и тестирования
- Внутренних сетей с контролируемым доступом

Для production среды используйте:
- Let's Encrypt (бесплатно)
- Коммерческие SSL сертификаты

См. [`DOCKER_TLS_SECURITY_GUIDE.md`](DOCKER_TLS_SECURITY_GUIDE.md) для подробной информации.
