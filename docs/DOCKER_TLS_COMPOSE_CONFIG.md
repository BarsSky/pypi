# 🐳 Docker Compose TLS Configuration

## Файл docker-compose.tls.yaml

Создайте файл `docker-compose.tls.yaml` в корне проекта:

```yaml
# =============================================================================
# PyPI Mirror Manager - TLS Security Extension
# =============================================================================
# Этот файл добавляет TLS-шифрование для:
# - Управления Docker daemon (mTLS)
# - HTTPS доступа к веб-интерфейсу
#
# Использование:
#   docker compose -f compose.yaml -f docker-compose.tls.yaml up -d
# =============================================================================

services:
  # ===========================================================================
  # BACKEND - С TLS поддержкой для Docker management
  # ===========================================================================
  backend:
    environment:
      # Docker TLS Configuration
      - DOCKER_HOST=tcp://host.docker.internal:2376
      - DOCKER_TLS_VERIFY=1
      - DOCKER_TLS_CA_CERT=/etc/docker-tls/ca.pem
      - DOCKER_TLS_CLIENT_CERT=/etc/docker-tls/cert.pem
      - DOCKER_TLS_CLIENT_KEY=/etc/docker-tls/key.pem
      - DOCKER_TLS_HOSTNAME=${DOCKER_TLS_HOSTNAME:-localhost}
    volumes:
      # TLS сертификаты для подключения к Docker daemon
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}/ca.pem:/etc/docker-tls/ca.pem:ro
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}/cert.pem:/etc/docker-tls/cert.pem:ro
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}/key.pem:/etc/docker-tls/key.pem:ro
    extra_hosts:
      # Доступ к Docker host через TLS
      - "host.docker.internal:host-gateway"
    networks:
      - frontend_net
      - backend_net

  # ===========================================================================
  # FRONTEND - С HTTPS поддержкой
  # ===========================================================================
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: bandersnatch-frontend
    environment:
      - VITE_API_URL=/api
    ports:
      - "${NGINX_HTTP_PORT:-80}:80"
      - "${NGINX_HTTPS_PORT:-443}:443"
    volumes:
      # TLS сертификаты для HTTPS
      - ${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}/live/${LETSENCRYPT_DOMAIN:-localhost}:/etc/letsencrypt/live/${LETSENCRYPT_DOMAIN:-localhost}:ro
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}:/etc/docker-tls:ro
      # Nginx конфигурация с HTTPS поддержкой
      - ./frontend/nginx-tls.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      backend:
        condition: service_healthy
    networks:
      - frontend_net
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-fk", "https://localhost/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s

  # ===========================================================================
  # CERTBOT - Автоматическое получение и продление Let's Encrypt
  # ===========================================================================
  certbot:
    image: certbot/certbot:latest
    container_name: bandersnatch-certbot
    volumes:
      - ${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}:/etc/letsencrypt:rw
      - ./certs/webroot:/var/www/certbot:rw
    environment:
      - LETSENCRYPT_EMAIL=${LETSENCRYPT_EMAIL}
      - LETSENCRYPT_DOMAIN=${LETSENCRYPT_DOMAIN}
      - LETSENCRYPT_MODE=${LETSENCRYPT_MODE:-production}
    # Certbot запускается один раз для получения сертификата
    # Для продления используйте: docker compose run --rm certbot renew
    command: >
      sh -c "
        if [ -z '${LETSENCRYPT_DOMAIN}' ]; then
          echo 'LETSENCRYPT_DOMAIN не установлен, используем самоподписанные сертификаты';
          exit 0;
        fi;
        certbot certonly \
          --webroot \
          --webroot-path=/var/www/certbot \
          --email ${LETSENCRYPT_EMAIL} \
          --agree-tos \
          --non-interactive \
          --force-renewal \
          -d ${LETSENCRYPT_DOMAIN} \
          ${LETSENCRYPT_MODE:+--${LETSENCRYPT_MODE}}
      "
    profiles:
      - certbot
      - tls
    networks:
      - frontend_net

  # ===========================================================================
  # CERTBOT RENEW - Планировщик продления сертификатов
  # ===========================================================================
  certbot_renew:
    image: certbot/certbot:latest
    container_name: bandersnatch-certbot-renew
    volumes:
      - ${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}:/etc/letsencrypt:rw
      - ./certs/webroot:/var/www/certbot:rw
    command: >
      sh -c "
        certbot renew \
          --webroot \
          --webroot-path=/var/www/certbot \
          --quiet \
          && docker compose -f compose.yaml -f docker-compose.tls.yaml restart frontend || true
      "
    profiles:
      - certbot-renew
    networks:
      - frontend_net

  # ===========================================================================
  # NGINX PROXY - Опциональный отдельный reverse proxy с TLS termination
  # ===========================================================================
  # Раскомментируйте если нужен отдельный nginx для TLS termination
  # nginx_proxy:
  #   image: nginx:alpine
  #   container_name: bandersnatch-nginx-proxy
  #   ports:
  #     - "80:80"
  #     - "443:443"
  #   volumes:
  #     - ./nginx-proxy.conf:/etc/nginx/nginx.conf:ro
  #     - ${LETSENCRYPT_CERT_PATH}:/etc/letsencrypt:ro
  #     - ${DOCKER_TLS_CERT_PATH}:/etc/docker-tls:ro
  #     - ./certs/webroot:/var/www/certbot:rw
  #   depends_on:
  #     - frontend
  #   networks:
  #     - frontend_net
  #   restart: unless-stopped

# =============================================================================
# NETWORKS (наследуются из compose.yaml)
# =============================================================================
networks:
  frontend_net:
    external: true
    required: false
  backend_net:
    external: true
    required: false

# =============================================================================
# VOLUMES (наследуются из compose.yaml)
# =============================================================================
# volumes:
#   cert_data:
#     # Хранилище для сертификатов Let's Encrypt
```

---

## Инструкции по использованию

### Быстрый старт с самоподписанными сертификатами

```bash
# 1. Генерация самоподписанных сертификатов
chmod +x scripts/generate-tls-certs.sh
./scripts/generate-tls-certs.sh localhost

# 2. Настройка Docker daemon для TLS (см. DOCKER_TLS_SECURITY_GUIDE.md)

# 3. Запуск с TLS
docker compose -f compose.yaml -f docker-compose.tls.yaml up -d

# 4. Проверка
curl -k https://localhost
```

### Быстрый старт с Let's Encrypt

```bash
# 1. Настройка DNS (домен должен указывать на ваш сервер)

# 2. Получение сертификата
export LETSENCRYPT_DOMAIN=pypi-mirror.example.com
export LETSENCRYPT_EMAIL=admin@example.com
docker compose -f compose.yaml -f docker-compose.tls.yaml --profile certbot run certbot

# 3. Запуск с TLS
docker compose -f compose.yaml -f docker-compose.tls.yaml up -d

# 4. Проверка
curl https://pypi-mirror.example.com
```

### Продление сертификатов Let's Encrypt

```bash
# Ручное продление
docker compose -f compose.yaml -f docker-compose.tls.yaml --profile certbot-renew run certbot_renew

# Автоматическое продление (добавить в crontab)
0 0 * * * docker compose -f /path/to/compose.yaml -f /path/to/docker-compose.tls.yaml --profile certbot-renew run certbot_renew
```

---

## Переменные окружения

Все переменные вынесены в `.env.docker-tls`:

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `DOCKER_TLS_CERT_PATH` | Путь к TLS сертификатам Docker | `./certs/docker-tls` |
| `DOCKER_TLS_HOSTNAME` | Hostname для TLS проверки | `localhost` |
| `LETSENCRYPT_CERT_PATH` | Путь к Let's Encrypt сертификатам | `./certs/letsencrypt` |
| `LETSENCRYPT_DOMAIN` | Домен для сертификата | (пусто) |
| `LETSENCRYPT_EMAIL` | Email для Let's Encrypt | (пусто) |
| `LETSENCRYPT_MODE` | `production` или `staging` | `production` |
| `NGINX_HTTPS_PORT` | HTTPS порт nginx | `443` |
| `NGINX_HTTP_PORT` | HTTP порт nginx | `80` |

---

## Структура директорий сертификатов

```
certs/
├── docker-tls/              # TLS сертификаты для Docker
│   ├── ca.pem              # Certificate Authority
│   ├── ca-key.pem          # CA private key
│   ├── cert.pem            # Client certificate
│   ├── key.pem             # Client private key
│   ├── server-cert.pem     # Server certificate
│   └── server-key.pem      # Server private key
├── letsencrypt/            # Let's Encrypt сертификаты
│   └── live/
│       └── <domain>/
│           ├── fullchain.pem
│           ├── privkey.pem
│           ├── cert.pem
│           └── chain.pem
└── webroot/               # Webroot для Certbot HTTP challenge
    └── .well-known/
        └── acme-challenge/
```
