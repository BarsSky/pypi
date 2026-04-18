# 🔐 Руководство по настройке безопасного TLS-шифрования для Docker Management

## 📋 Содержание

1. [Обзор архитектуры безопасности](#обзор-архитектуры-безопасности)
2. [Быстрый старт](#быстрый-старт)
3. [Вариант 1: Самоподписанные сертификаты через OpenSSL](#вариант-1-самоподписанные-сертификаты-через-openssl)
4. [Вариант 2: Let's Encrypt сертификаты через Certbot](#вариант-2-lets-encrypt-сертификаты-через-certbot)
5. [Настройка Docker Daemon для TLS](#настройка-docker-daemon-для-tls)
6. [Настройка Nginx reverse proxy с HTTPS](#настройка-nginx-reverse-proxy-с-https)
7. [Конфигурация backend для TLS-подключения](#конфигурация-backend-для-tls-подключения)
8. [Меры по защите приватных ключей](#меры-по-защите-приватных-ключей)
9. [Верификация безопасности](#верификация-безопасности)
10. [Устранение неполадок](#устранение-неполадок)

---

## 🏗️ Обзор архитектуры безопасности

### Схема TLS-защищенного подключения

```mermaid
flowchart TB
    subgraph Client
        Browser[Веб-браузер]
    end

    subgraph Frontend["Frontend + Nginx Container"]
        Nginx[Nginx Reverse Proxy<br/>HTTPS Port 443]
        React[React SPA]
    end

    subgraph Backend["Backend Container"]
        FastAPI[FastAPI Application]
        DockerClient[Docker SDK Client<br/>TLS Connection]
    end

    subgraph Host["Docker Host"]
        DockerDaemon[Docker Daemon<br/>TLS Port 2376]
        Bandersnatch[Bandersnatch Container]
    end

    Browser -->|HTTPS TLS 1.3| Nginx
    Nginx -->|HTTP| FastAPI
    FastAPI -->|TCP + TLS mTLS| DockerDaemon
    DockerDaemon -->|Docker Network| Bandersnatch

    style Browser fill:#e1f5fe
    style Nginx fill:#c8e6c9
    style FastAPI fill:#fff3e0
    style DockerDaemon fill:#f3e5f5
    style Frontend fill:#f5f5f5
    style Backend fill:#f5f5f5
    style Host fill:#f5f5f5
```

### Компоненты безопасности

| Компонент | Описание | Порт |
|-----------|----------|------|
| **Nginx HTTPS** | TLS termination для веб-интерфейса | 443 |
| **Docker Daemon TLS** | Защищенное управление Docker | 2376 |
| **mTLS Authentication** | Взаимная аутентификация клиент-сервер | - |
| **Certificate Authority** | Корневой сертификат для проверки | - |

### Уровни защиты

1. **Транспортное шифрование** - TLS 1.2/1.3 для всех соединений
2. **Взаимная аутентификация** - Клиент и сервер проверяют сертификаты друг друга
3. **Защита ключей** - Приватные ключи защищены правами доступа 600
4. **HSTS** - Принудительное HTTPS соединение
5. **OCSP Stapling** - Проверка отзыва сертификатов

---

## 🚀 Быстрый старт

### Шаг 1: Создание директории для сертификатов

```bash
# Windows PowerShell
New-Item -ItemType Directory -Force -Path ".\certs\docker-tls"
New-Item -ItemType Directory -Force -Path ".\certs\letsencrypt"

# Linux/Mac
mkdir -p ./certs/docker-tls ./certs/letsencrypt
chmod 700 ./certs/docker-tls
```

### Шаг 2: Выбор типа сертификатов

**Для локальной разработки** (самоподписанные):
```bash
# Перейти к разделу Самоподписанные сертификаты
```

**Для production** (Let's Encrypt):
```bash
# Требуется доменное имя
# Перейти к разделу Let's Encrypt сертификаты
```

### Шаг 3: Запуск с TLS

```bash
# Запуск с TLS конфигурацией
docker compose -f compose.yaml -f docker-compose.tls.yaml up -d
```

---

## 🔒 Вариант 1: Самоподписанные сертификаты через OpenSSL

### 1.1 Скрипт генерации самоподписанных сертификатов

Создайте файл `scripts/generate-tls-certs.sh`:

```bash
#!/bin/bash
# =============================================================================
# Скрипт генерации самоподписанных TLS-сертификатов для Docker
# =============================================================================
# Использование: ./scripts/generate-tls-certs.sh [CN]
# Пример: ./scripts/generate-tls-certs.sh localhost
# =============================================================================

set -e

# Конфигурация из .env.docker-tls или значения по умолчанию
CERT_DIR="${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}"
CA_DIR="${CERT_DIR}/ca"
DAYS="${SELF_SIGNED_CERT_DAYS:-365}"
COUNTRY="${SELF_SIGNED_CERT_COUNTRY:-RU}"
STATE="${SELF_SIGNED_CERT_STATE:-Moscow}"
LOCALITY="${SELF_SIGNED_CERT_LOCALITY:-Moscow}"
ORG="${SELF_SIGNED_CERT_ORGANIZATION:-PyPI Mirror Manager}"
OU="${SELF_SIGNED_CERT_ORGANIZATIONAL_UNIT:-IT Security}"
CN="${1:-${SELF_SIGNED_CERT_COMMON_NAME:-localhost}}"
SAN="${SELF_SIGNED_CERT_SAN:-DNS:localhost,DNS:host.docker.internal,IP:127.0.0.1}"
KEY_SIZE="${OPENSSL_KEY_SIZE:-4096}"

echo "=== Генерация самоподписанных TLS-сертификатов для Docker ==="
echo "Cert Directory: ${CERT_DIR}"
echo "Common Name: ${CN}"
echo "Validity: ${DAYS} days"
echo ""

# Создание директорий
mkdir -p "${CERT_DIR}" "${CA_DIR}"
chmod 700 "${CERT_DIR}" "${CA_DIR}"

# Очистка старых сертификатов
rm -f "${CERT_DIR}"/*.pem "${CERT_DIR}"/*.srl "${CA_DIR}"/*.pem "${CA_DIR}"/*.srl

# =============================================================================
# Шаг 1: Генерация Certificate Authority (CA)
# =============================================================================
echo "[1/5] Генерация Certificate Authority (CA)..."

openssl genrsa -out "${CA_DIR}/ca-key.pem" ${KEY_SIZE}
chmod 600 "${CA_DIR}/ca-key.pem"

openssl req -new -x509 -days ${DAYS} \
    -key "${CA_DIR}/ca-key.pem" \
    -out "${CA_DIR}/ca.pem" \
    -subj "/C=${COUNTRY}/ST=${STATE}/L=${LOCALITY}/O=${ORG}/OU=${OU}/CN=Docker CA"

echo "✓ CA сертификат создан: ${CA_DIR}/ca.pem"

# =============================================================================
# Шаг 2: Генерация серверного сертификата для Docker Daemon
# =============================================================================
echo "[2/5] Генерация серверного сертификата для Docker Daemon..."

# Создание конфигурации для SAN
cat > "${CERT_DIR}/server-ext.cnf" << EOF
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @alt_names

[alt_names]
EOF

# Парсинг SAN переменой
IFS=',' read -ra SAN_ITEMS <<< "${SAN}"
i=1
for item in "${SAN_ITEMS[@]}"; do
    echo "${item}" >> "${CERT_DIR}/server-ext.cnf"
    ((i++))
done

openssl genrsa -out "${CERT_DIR}/server-key.pem" ${KEY_SIZE}
chmod 600 "${CERT_DIR}/server-key.pem"

openssl req -new \
    -key "${CERT_DIR}/server-key.pem" \
    -out "${CERT_DIR}/server.csr" \
    -subj "/C=${COUNTRY}/ST=${STATE}/L=${LOCALITY}/O=${ORG}/OU=${OU}/CN=${CN}"

openssl x509 -req -days ${DAYS} \
    -in "${CERT_DIR}/server.csr" \
    -CA "${CA_DIR}/ca.pem" \
    -CAkey "${CA_DIR}/ca-key.pem" \
    -CAcreateserial \
    -out "${CERT_DIR}/server-cert.pem" \
    -extfile "${CERT_DIR}/server-ext.cnf"

echo "✓ Серверный сертификат создан: ${CERT_DIR}/server-cert.pem"

# =============================================================================
# Шаг 3: Генерация клиентского сертификата для Backend
# =============================================================================
echo "[3/5] Генерация клиентского сертификата для Backend..."

cat > "${CERT_DIR}/client-ext.cnf" << EOF
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = clientAuth
EOF

openssl genrsa -out "${CERT_DIR}/key.pem" ${KEY_SIZE}
chmod 600 "${CERT_DIR}/key.pem"

openssl req -new \
    -key "${CERT_DIR}/key.pem" \
    -out "${CERT_DIR}/client.csr" \
    -subj "/C=${COUNTRY}/ST=${STATE}/L=${LOCALITY}/O=${ORG}/OU=${OU}/CN=${CN}"

openssl x509 -req -days ${DAYS} \
    -in "${CERT_DIR}/client.csr" \
    -CA "${CA_DIR}/ca.pem" \
    -CAkey "${CA_DIR}/ca-key.pem" \
    -CAcreateserial \
    -out "${CERT_DIR}/cert.pem" \
    -extfile "${CERT_DIR}/client-ext.cnf"

echo "✓ Клиентский сертификат создан: ${CERT_DIR}/cert.pem"

# =============================================================================
# Шаг 4: Копирование CA сертификата для клиентов
# =============================================================================
echo "[4/5] Копирование CA сертификата..."
cp "${CA_DIR}/ca.pem" "${CERT_DIR}/ca.pem"

# =============================================================================
# Шаг 5: Установка правильных прав доступа
# =============================================================================
echo "[5/5] Установка прав доступа..."

chmod 600 "${CERT_DIR}"/*.pem
chmod 644 "${CERT_DIR}/ca.pem" "${CERT_DIR}/cert.pem"

# Удаление временных файлов
rm -f "${CERT_DIR}"/*.csr "${CERT_DIR}"/*.srl "${CERT_DIR}"/*.cnf

echo ""
echo "=== Генерация завершена успешно ==="
echo ""
echo "Сгенерированные файлы:"
echo "  CA сертификат:        ${CERT_DIR}/ca.pem"
echo "  Клиентский ключ:      ${CERT_DIR}/key.pem (защитите!)"
echo "  Клиентский сертиф:    ${CERT_DIR}/cert.pem"
echo "  Серверный ключ:       ${CERT_DIR}/server-key.pem (защитите!)"
echo "  Серверный сертиф:     ${CERT_DIR}/server-cert.pem"
echo ""
echo "=== Инструкция по настройке ==="
echo ""
echo "1. Для Docker Daemon (хост):"
echo "   Скопируйте серверные сертификаты в ~/.docker/"
echo "   cp ${CERT_DIR}/ca.pem ~/.docker/"
echo "   cp ${CERT_DIR}/server-cert.pem ~/.docker/cert.pem"
echo "   cp ${CERT_DIR}/server-key.pem ~/.docker/key.pem"
echo ""
echo "2. Для Backend контейнера:"
echo "   Используйте тома в docker-compose.tls.yaml"
echo ""
echo "3. Проверка сертификатов:"
echo "   openssl x509 -in ${CERT_DIR}/cert.pem -text -noout"
echo ""
```

### 1.2 Запуск скрипта генерации

```bash
# Windows PowerShell (с Git Bash или WSL)
chmod +x scripts/generate-tls-certs.sh
./scripts/generate-tls-certs.sh localhost

# Linux/Mac
chmod +x scripts/generate-tls-certs.sh
sudo ./scripts/generate-tls-certs.sh localhost
```

### 1.3 Настройка Docker Daemon на хосте

**Windows:**

1. Откройте Docker Desktop Settings
2. Перейдите в Settings → Docker Engine
3. Добавьте конфигурацию TLS:

```json
{
  "tls": true,
  "tlsverify": true,
  "tlscacert": "C:\\Ollama\\pypi\\certs\\docker-tls\\ca.pem",
  "tlscert": "C:\\Ollama\\pypi\\certs\\docker-tls\\server-cert.pem",
  "tlskey": "C:\\Ollama\\pypi\\certs\\docker-tls\\server-key.pem",
  "hosts": ["tcp://0.0.0.0:2376"]
}
```

**Linux:**

1. Создайте/отредактируйте `/etc/docker/daemon.json`:

```json
{
  "tls": true,
  "tlsverify": true,
  "tlscacert": "/home/user/pypi/certs/docker-tls/ca.pem",
  "tlscert": "/home/user/pypi/certs/docker-tls/server-cert.pem",
  "tlskey": "/home/user/pypi/certs/docker-tls/server-key.pem",
  "hosts": ["tcp://0.0.0.0:2376"]
}
```

2. Перезапустите Docker:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
```

---

## 🌐 Вариант 2: Let's Encrypt сертификаты через Certbot

### 2.1 Скрипт получения сертификатов Let's Encrypt

Создайте файл `scripts/generate-letsencrypt-certs.sh`:

```bash
#!/bin/bash
# =============================================================================
# Скрипт получения TLS-сертификатов Let's Encrypt через Certbot
# =============================================================================
# Использование: ./scripts/generate-letsencrypt-certs.sh <domain> <email>
# Пример: ./scripts/generate-letsencrypt-certs.sh pypi.example.com admin@example.com
# =============================================================================

set -e

DOMAIN="${1:-${LETSENCRYPT_DOMAIN}}"
EMAIL="${2:-${LETSENCRYPT_EMAIL}}"
MODE="${LETSENCRYPT_MODE:-production}"
CERT_DIR="${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}"

# Проверка входных данных
if [ -z "$DOMAIN" ]; then
    echo "❌ Ошибка: Доменное имя не указано"
    echo "Использование: $0 <domain> [email]"
    exit 1
fi

if [ -z "$EMAIL" ]; then
    echo "❌ Ошибка: Email не указан"
    echo "Использование: $0 <domain> [email]"
    exit 1
fi

echo "=== Получение сертификатов Let's Encrypt ==="
echo "Domain: ${DOMAIN}"
echo "Email: ${EMAIL}"
echo "Mode: ${MODE}"
echo "Certificate Directory: ${CERT_DIR}"
echo ""

# Создание директории
mkdir -p "${CERT_DIR}"

# Флаг для staging/production
STAGING_FLAG=""
if [ "$MODE" = "staging" ]; then
    STAGING_FLAG="--staging"
    echo "⚠️  STAGING режим - сертификаты не доверенные"
fi

# =============================================================================
# Метод 1: Standalone (требует остановки nginx на порту 80)
# =============================================================================
echo ""
echo "[Метод 1] Standalone режим (требуется порт 80)..."
echo ""

# Проверка доступности порта 80
if netstat -tuln 2>/dev/null | grep -q ":80 "; then
    echo "⚠️  Порт 80 занят. Остановка nginx..."
    docker compose stop nginx 2>/dev/null || true
    # Для нативного nginx:
    # sudo systemctl stop nginx
fi

# Запуск certbot
echo "Запрос сертификата у Let's Encrypt..."

docker run --rm \
    -v "${CERT_DIR}:/etc/letsencrypt" \
    certbot/certbot certonly \
    --standalone \
    --standalone-supported-challenges http-01 \
    -d "${DOMAIN}" \
    --email "${EMAIL}" \
    --agree-tos \
    --non-interactive \
    ${STAGING_FLAG} \
    --force-renewal

# =============================================================================
# Метод 2: DNS Challenge (не требует порт 80, работает через DNS провайдера)
# =============================================================================
# Для использования DNS challenge раскомментируйте:
#
# docker run --rm \
#     -v "${CERT_DIR}:/etc/letsencrypt" \
#     -e CERTBOT_DNS_PROVIDER=cloudflare \
#     -e CERTBOT_DNS_CLOUDFLARE_API_KEY=${CLOUDFLARE_API_KEY} \
#     certbot/certbot certonly \
#     --dns-cloudflare \
#     -d "${DOMAIN}" \
#     --email "${EMAIL}" \
#     --agree-tos \
#     --non-interactive \
#     ${STAGING_FLAG}
# =============================================================================

echo ""
echo "=== Сертификаты получены успешно ==="
echo ""
echo "Путь к сертификатам: ${CERT_DIR}/live/${DOMAIN}/"
echo ""
echo "Файлы:"
echo "  fullchain.pem  - Полный цепочка сертификатов"
echo "  privkey.pem    - Приватный ключ (защитите!)"
echo "  cert.pem       - Сертификат домена"
echo "  chain.pem      - Цепочка CA"
echo ""
echo "=== Автоматическое продление ==="
echo ""
echo "Для продления используйте:"
echo "  docker compose -f docker-compose.tls.yaml run --rm certbot renew"
echo ""
echo "Или добавьте cron job:"
echo "  0 0 1 * * docker compose -f docker-compose.tls.yaml run --rm certbot renew"
echo ""
```

### 2.2 Получение сертификата

```bash
# Предварительные требования:
# 1. Доменное имя настроено на ваш сервер
# 2. Порт 80 открыт для проверки Let's Encrypt

chmod +x scripts/generate-letsencrypt-certs.sh

# Для production
./scripts/generate-letsencrypt-certs.sh pypi-mirror.example.com admin@example.com

# Для тестирования (staging - не доверенные сертификаты)
export LETSENCRYPT_MODE=staging
./scripts/generate-letsencrypt-certs.sh pypi-mirror.example.com admin@example.com
```

### 2.3 Автоматическое продление

Добавьте в crontab для автоматического продления:

```bash
# Редактирование crontab
crontab -e

# Добавление задачи продления (проверка каждый день в 00:00)
0 0 * * * docker compose -f /path/to/docker-compose.tls.yaml run --rm certbot renew --quiet

# Перезагрузка nginx после продления
0 0 * * * docker compose -f /path/to/docker-compose.tls.yaml run --rm certbot renew --quiet && docker compose -f /path/to/docker-compose.tls.yaml restart nginx
```

---

## ⚙️ Настройка Docker Daemon для TLS

### 3.1 Конфигурация Docker Daemon (хост)

**Windows Docker Desktop:**

1. Откройте Docker Desktop → Settings → Docker Engine
2. Добавьте конфигурацию:

```json
{
  "builder": {
    "gc": {
      "defaultKeepStorage": "20GB",
      "enabled": true
    }
  },
  "experimental": false,
  "tls": true,
  "tlsverify": true,
  "tlscacert": "C:\\Ollama\\pypi\\certs\\docker-tls\\ca.pem",
  "tlscert": "C:\\Ollama\\pypi\\certs\\docker-tls\\server-cert.pem",
  "tlskey": "C:\\Ollama\\pypi\\certs\\docker-tls\\server-key.pem",
  "hosts": ["tcp://0.0.0.0:2376", "npipe://"]
}
```

**Linux (systemd):**

1. Создайте override для systemd:

```bash
sudo systemctl edit docker
```

2. Добавьте конфигурацию:

```ini
[Service]
ExecStart=
ExecStart=/usr/bin/dockerd -H fd:// \
    --host=tcp://0.0.0.0:2376 \
    --tlsverify \
    --tlscacert=/home/user/pypi/certs/docker-tls/ca.pem \
    --tlscert=/home/user/pypi/certs/docker-tls/server-cert.pem \
    --tlskey=/home/user/pypi/certs/docker-tls/server-key.pem
```

3. Перезапустите Docker:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
```

### 3.2 Проверка подключения

```bash
# Проверка статуса Docker
docker -H tcp://localhost:2376 --tlsverify ps

# Проверка информации о системе
docker -H tcp://localhost:2376 --tlsverify info
```

---

## 🌐 Настройка Nginx reverse proxy с HTTPS

### 4.1 Обновленная конфигурация nginx.conf

Создайте файл `frontend/nginx-tls.conf`:

```nginx
events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # =============================================================================
    # SSL/TLS Configuration
    # =============================================================================

    # Минимальная версия TLS
    ssl_protocols TLSv1.2 TLSv1.3;

    # Предпочитаемые шифры (от наиболее безопасных)
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:DHE-RSA-AES128-GCM-SHA256:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;

    # SSL сессии
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:50m;
    ssl_session_tickets off;

    # OCSP Stapling
    ssl_stapling on;
    ssl_stapling_verify on;
    resolver 8.8.8.8 8.8.4.4 1.1.1.1 valid=300s;
    resolver_timeout 5s;

    # HSTS (HTTP Strict Transport Security)
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;

    # =============================================================================
    # HTTP Server - Redirect to HTTPS
    # =============================================================================

    server {
        listen 80;
        server_name _;

        # Перенаправление всех HTTP запросов на HTTPS
        return 301 https://$host$request_uri;
    }

    # =============================================================================
    # HTTPS Server
    # =============================================================================

    server {
        listen 443 ssl http2;
        server_name _;

        # =======================================================================
        # SSL Certificates - Пути внутри контейнера
        # =======================================================================

        # Для Let's Encrypt сертификатов:
        ssl_certificate /etc/letsencrypt/live/${DOMAIN}/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/${DOMAIN}/privkey.pem;

        # ИЛИ для самоподписанных сертификатов (раскомментируйте):
        # ssl_certificate /etc/docker-tls/server-cert.pem;
        # ssl_certificate_key /etc/docker-tls/server-key.pem;

        # =======================================================================
        # Security Headers
        # =======================================================================

        # Content Security Policy
        add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' https: wss:; frame-ancestors 'none';" always;

        # X-Content-Type-Options
        add_header X-Content-Type-Options "nosniff" always;

        # X-Frame-Options (clickjacking protection)
        add_header X-Frame-Options "DENY" always;

        # X-XSS-Protection
        add_header X-XSS-Protection "1; mode=block" always;

        # Referrer Policy
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;

        # =======================================================================
        # Document Root
        # =======================================================================

        root /usr/share/nginx/html;
        index index.html;

        # =======================================================================
        # SPA Routing
        # =======================================================================

        location / {
            try_files $uri $uri/ /index.html;
        }

        # =======================================================================
        # API Proxy
        # =======================================================================

        location /api {
            proxy_pass http://backend:8000;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # Timeouts
            proxy_connect_timeout 60s;
            proxy_send_timeout 60s;
            proxy_read_timeout 60s;
        }

        # =======================================================================
        # WebSocket Proxy for Docker logs and status
        # =======================================================================

        location /api/docker/ws {
            proxy_pass http://backend:8000;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # WebSocket requires long timeout
            proxy_read_timeout 86400;
            proxy_send_timeout 86400;
        }

        # =======================================================================
        # Cache Static Assets
        # =======================================================================

        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
            expires 1y;
            add_header Cache-Control "public, immutable";
            access_log off;
        }

        # =======================================================================
        # Gzip Compression
        # =======================================================================

        gzip on;
        gzip_vary on;
        gzip_proxied any;
        gzip_comp_level 6;
        gzip_types text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript;
        gzip_min_length 1000;
    }
}
```

---

## 🔧 Конфигурация backend для TLS-подключения

### 5.1 Обновление docker_service.py

Добавьте поддержку TLS параметров в [`docker_service.py`](backend/app/services/docker_service.py):

```python
def _connect(self) -> None:
    """Подключение к Docker daemon с TLS поддержкой"""
    try:
        docker_host = os.environ.get("DOCKER_HOST", "")
        
        # TLS параметры
        tls_verify = os.environ.get("DOCKER_TLS_VERIFY", "0") == "1"
        tls_ca_cert = os.environ.get("DOCKER_TLS_CA_CERT", "")
        tls_client_cert = os.environ.get("DOCKER_TLS_CLIENT_CERT", "")
        tls_client_key = os.environ.get("DOCKER_TLS_CLIENT_KEY", "")
        
        if docker_host:
            if tls_verify and tls_ca_cert:
                # TLS подключение
                logger.info("Connecting to Docker with TLS", host=docker_host)
                
                # Создание TLS конфигурации
                tls_config = docker.tls.TLSConfig(
                    client_cert=(tls_client_cert, tls_client_key),
                    ca_cert=tls_ca_cert,
                    verify=tls_verify,
                    assert_hostname=os.environ.get("DOCKER_TLS_HOSTNAME", "localhost")
                )
                
                self.client = docker.DockerClient(
                    base_url=docker_host,
                    tls=tls_config
                )
                self.api_client = docker.APIClient(
                    base_url=docker_host,
                    tls=tls_config
                )
            else:
                # Без TLS (для локальной разработки)
                self.client = docker.DockerClient(base_url=docker_host)
                self.api_client = docker.APIClient(base_url=docker_host)
            
            # Проверка подключения
            if self.client:
                self.client.ping()
                self._initialized = True
                logger.info("Docker service initialized with TLS" if tls_verify else "Docker service initialized")
            else:
                logger.warning("Could not connect to Docker daemon")
                
    except Exception as e:
        logger.warning("Docker connection failed", error=str(e))
        self._initialized = False
```

### 5.2 Переменные окружения для backend

Добавьте в `backend/.env`:

```env
# Docker TLS Configuration
DOCKER_HOST=tcp://host.docker.internal:2376
DOCKER_TLS_VERIFY=1
DOCKER_TLS_CA_CERT=/etc/docker-tls/ca.pem
DOCKER_TLS_CLIENT_CERT=/etc/docker-tls/cert.pem
DOCKER_TLS_CLIENT_KEY=/etc/docker-tls/key.pem
DOCKER_TLS_HOSTNAME=localhost
```

---

## 🛡️ Меры по защите приватных ключей

### 6.1 Права доступа к файлам

**Linux/Mac:**

```bash
# Установка правильных прав для директории сертификатов
chmod 700 ./certs/docker-tls

# Приватные ключи - только владелец может читать/писать
chmod 600 ./certs/docker-tls/key.pem
chmod 600 ./certs/docker-tls/server-key.pem

# Публичные сертификаты - чтение для всех
chmod 644 ./certs/docker-tls/ca.pem
chmod 644 ./certs/docker-tls/cert.pem
chmod 644 ./certs/docker-tls/server-cert.pem

# Проверка прав
ls -la ./certs/docker-tls/
```

**Windows:**

```powershell
# PowerShell - установка ACL для приватных ключей
$acl = Get-Acl ".\certs\docker-tls\key.pem"
$rule = New-Object System.Security.AccessControl.FileSystemAccessRule(
    $env:USERNAME, 
    "Read,Write", 
    "Allow"
)
$acl.SetAccessRule($rule)
Set-Acl ".\certs\docker-tls\key.pem" $acl
```

### 6.2 Docker volume mounts с защитой

В `docker-compose.tls.yaml`:

```yaml
services:
  backend:
    volumes:
      # TLS сертификаты - read-only для безопасности
      - ./certs/docker-tls/ca.pem:/etc/docker-tls/ca.pem:ro
      - ./certs/docker-tls/cert.pem:/etc/docker-tls/cert.pem:ro
      - ./certs/docker-tls/key.pem:/etc/docker-tls/key.pem:ro
```

### 6.3 Шифрование на диске

**Linux - использование eCryptfs:**

```bash
# Установка eCryptfs
sudo apt install ecryptfs-utils

# Создание зашифрованной директории
mkdir -p ~/.certs-encrypted
mount -t ecryptfs ~/.certs-encrypted ./certs/docker-tls
```

**Windows - BitLocker:**

Убедитесь, что диск с сертификатами зашифрован BitLocker.

---

## ✅ Верификация безопасности

### 7.1 Проверка TLS-сертификатов

```bash
# Проверка клиентского сертификата
openssl x509 -in ./certs/docker-tls/cert.pem -text -noout

# Проверка серверного сертификата
openssl x509 -in ./certs/docker-tls/server-cert.pem -text -noout

# Проверка CA сертификата
openssl x509 -in ./certs/docker-tls/ca.pem -text -noout

# Проверка цепочки сертификатов
openssl verify -CAfile ./certs/docker-tls/ca.pem ./certs/docker-tls/cert.pem
openssl verify -CAfile ./certs/docker-tls/ca.pem ./certs/docker-tls/server-cert.pem
```

### 7.2 Проверка подключения к Docker Daemon

```bash
# Тест подключения с TLS
docker -H tcp://localhost:2376 --tlsverify ps

# Подробная информация о подключении
docker -H tcp://localhost:2376 --tlsverify info | grep -i tls

# Проверка версии TLS
openssl s_client -connect localhost:2376 -tls1_2 </dev/null 2>/dev/null | grep -E "Protocol|Cipher"
```

### 7.3 Проверка HTTPS конфигурации nginx

```bash
# Проверка SSL конфигурации (локально)
curl -k -I https://localhost

# Проверка редиректа HTTP -> HTTPS
curl -I http://localhost

# Проверка ��аголовков безопасности
curl -k -I https://localhost | grep -E "Strict-Transport-Security|X-Frame-Options|X-Content-Type-Options"

# Онлайн проверка (для production домена)
# Используйте: https://www.ssllabs.com/ssltest/
```

### 7.4 Чеклист безопасности

```markdown
## TLS Security Verification Checklist

### Сертификаты
- [ ] CA сертификат сгенерирован с ключом 4096 бит
- [ ] Сертификаты имеют правильный CN/SAN
- [ ] Срок действия сертификатов проверен
- [ ] Приватные ключи защищены (chmod 600)

### Docker Daemon
- [ ] Docker daemon слушает только порт 2376 (TLS)
- [ ] Порт 2375 (без TLS) отключен
- [ ] TLS verification включен (tlsverify=true)
- [ ] Подключение работает с клиентскими сертификатами

### Nginx
- [ ] HTTP автоматически перенаправляется на HTTPS
- [ ] TLS 1.2/1.3 включены, старые версии отключены
- [ ] HSTS заголовок присутствует
- [ ] Security headers настроены (X-Frame-Options, etc.)
- [ ] OCSP Stapling включен (для Let's Encrypt)

### Backend
- [ ] Backend подключается к Docker через TLS
- [ ] TLS параметры настроены через переменные окружения
- [ ] Сертификаты смонтированы как read-only

### Мониторинг
- [ ] Настроены уведомления об истечении сертификатов
- [ ] Настроено автоматическое продление Let's Encrypt
- [ ] Логируются попытки несанкционированного доступа
```

---

## 🔧 Устранение неполадок

### 8.1 Docker daemon не принимает TLS подключения

**Симптомы:**
```
error during connect: Get "https://localhost:2376/v1.24/containers/json": 
dial tcp [::1]:2376: connectex: No connection could be made because the target machine actively refused it.
```

**Решение:**

1. Проверьте, что Docker daemon слушает порт 2376:

```bash
# Windows
netstat -an | findstr 2376

# Linux
sudo netstat -tuln | grep 2376
```

2. Проверьте конфигурацию Docker daemon:

```bash
# Linux
sudo cat /etc/docker/daemon.json

# Windows - Docker Desktop Settings → Docker Engine
```

3. Перезапустите Docker daemon:

```bash
# Linux
sudo systemctl restart docker

# Windows - Restart Docker Desktop
```

### 8.2 Ошибка проверки сертификата

**Симптомы:**
```
remote trust data verification failed for localhost:2376: 
x509: certificate signed by unknown authority
```

**Решение:**

1. Убедитесь, что CA сертификат правильный:

```bash
# Проверка что сертификат подписан CA
openssl verify -CAfile ./certs/docker-tls/ca.pem ./certs/docker-tls/server-cert.pem
```

2. Проверьте что CN сертификата совпадает с хостом:

```bash
# Проверка CN
openssl x509 -in ./certs/docker-tls/server-cert.pem -noout -subject
openssl x509 -in ./certs/docker-tls/server-cert.pem -noout -ext subjectAltName
```

3. Перегенерируйте сертификаты с правильным CN:

```bash
./scripts/generate-tls-certs.sh localhost
```

### 8.3 Nginx не запускается с HTTPS

**Симптомы:**
```
nginx: [emerg] cannot load certificate "/etc/letsencrypt/live/domain/fullchain.pem": 
BIO_new_file() failed (SSL: error:02001002:system library:fopen:No such file or directory)
```

**Решение:**

1. Проверьте путь к сертификатам:

```bash
# Проверка существования файлов
ls -la ./certs/letsencrypt/live/your-domain/
```

2. Для самоподписанных сертификатов используйте правильные пути в nginx.conf:

```nginx
ssl_certificate /etc/docker-tls/server-cert.pem;
ssl_certificate_key /etc/docker-tls/server-key.pem;
```

3. Проверьте права доступа:

```bash
chmod 644 ./certs/letsencrypt/live/*/fullchain.pem
chmod 600 ./certs/letsencrypt/live/*/privkey.pem
```

### 8.4 WebSocket не работает через HTTPS

**Симптомы:**
```
WebSocket connection to 'wss://domain/api/docker/ws' failed
```

**Решение:**

1. Проверьте конфигурацию nginx для WebSocket:

```nginx
location /api/docker/ws {
    proxy_pass http://backend:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
}
```

2. Проверьте что backend слушает WebSocket подключения:

```bash
docker logs bandersnatch-backend | grep -i websocket
```

---

## 📎 Приложения

### A. Полный список файлов конфигурации

| Файл | Описание |
|------|----------|
| `.env.docker-tls` | Переменные окружения для TLS |
| `docker-compose.tls.yaml` | Docker Compose overlay для TLS |
| `scripts/generate-tls-certs.sh` | Генерация самоподписанных сертификатов |
| `scripts/generate-letsencrypt-certs.sh` | Получение Let's Encrypt сертификатов |
| `frontend/nginx-tls.conf` | Nginx конфигурация с HTTPS |
| `backend/app/services/docker_service.py` | Backend с TLS поддержкой |

### B. Скрипт проверки безопасности

Создайте `scripts/verify-tls-security.sh`:

```bash
#!/bin/bash
# =============================================================================
# Скрипт верификации TLS безопасности
# =============================================================================

set -e

CERT_DIR="${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}"
DOMAIN="${DOCKER_TLS_HOSTNAME:-localhost}"

echo "=== TLS Security Verification ==="
echo ""

# Проверка существования файлов
echo "[1/6] Проверка файлов сертификатов..."
for file in ca.pem cert.pem key.pem server-cert.pem server-key.pem; do
    if [ -f "${CERT_DIR}/${file}" ]; then
        echo "  ✓ ${file}"
    else
        echo "  ✗ ${file} НЕ НАЙДЕН"
        exit 1
    fi
done

# Проверка прав доступа
echo ""
echo "[2/6] Проверка прав доступа..."
for file in key.pem server-key.pem; do
    perms=$(stat -c %a "${CERT_DIR}/${file}" 2>/dev/null || stat -f %A "${CERT_DIR}/${file}")
    if [ "$perms" = "600" ]; then
        echo "  ✓ ${file} имеет правильные права (600)"
    else
        echo "  ⚠ ${file} имеет права ${perms} (рекомендуется 600)"
    fi
done

# Проверка срока действия
echo ""
echo "[3/6] Проверка срока действия сертификатов..."
for file in cert.pem server-cert.pem ca.pem; do
    expiry=$(openssl x509 -in "${CERT_DIR}/${file}" -noout -enddate | cut -d= -f2)
    echo "  • ${file}: действителен до ${expiry}"
done

# Проверка цепочки
echo ""
echo "[4/6] Проверка цепочки сертификатов..."
if openssl verify -CAfile "${CERT_DIR}/ca.pem" "${CERT_DIR}/cert.pem" >/dev/null 2>&1; then
    echo "  ✓ Клиентский сертификат подписан CA"
else
    echo "  ✗ Клиентский сертификат НЕ прошел проверку"
    exit 1
fi

if openssl verify -CAfile "${CERT_DIR}/ca.pem" "${CERT_DIR}/server-cert.pem" >/dev/null 2>&1; then
    echo "  ✓ Серверный сертификат подписан CA"
else
    echo "  ✗ Серверный сертификат НЕ прошел проверку"
    exit 1
fi

# Проверка CN/SAN
echo ""
echo "[5/6] Проверка CN/SAN..."
cn=$(openssl x509 -in "${CERT_DIR}/server-cert.pem" -noout -subject | grep -oP "CN\s*=\s*\K[^,]+" | xargs)
echo "  • Server CN: ${cn}"

san=$(openssl x509 -in "${CERT_DIR}/server-cert.pem" -noout -ext subjectAltName | grep -v "Subject Alternative Name:" | xargs)
echo "  • SAN: ${san}"

if [[ "${san}" == *"${DOMAIN}"* ]]; then
    echo "  ✓ SAN содержит правильный хост"
else
    echo "  ⚠ SAN может не содержать хост '${DOMAIN}'"
fi

# Проверка подключения к Docker
echo ""
echo "[6/6] Проверка подключения к Docker Daemon..."
if docker -H "tcp://${DOMAIN}:2376" --tlsverify ps >/dev/null 2>&1; then
    echo "  ✓ Подключение к Docker Daemon успешно"
else
    echo "  ✗ Подключение к Docker Daemon НЕ удалось"
    echo "     Проверьте что Docker daemon запущен с TLS"
fi

echo ""
echo "=== Verification Complete ==="
```

### C. Ссылки на документацию

- [Docker TLS Security Documentation](https://docs.docker.com/engine/security/protect-access/)
- [Let's Encrypt Certbot Documentation](https://certbot.eff.org/)
- [Nginx HTTPS Configuration](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [OWASP TLS Configuration Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Protection_Cheat_Sheet.html)
- [SSL Labs Testing Tool](https://www.ssllabs.com/ssltest/)
