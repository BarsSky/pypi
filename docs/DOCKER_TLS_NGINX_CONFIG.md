# 🌐 Nginx TLS Configuration

## Конфигурация nginx с HTTPS поддержкой

Создайте файл `frontend/nginx-tls.conf`:

```nginx
events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # =============================================================================
    # SSL/TLS Configuration - Hardened Settings
    # =============================================================================

    # Минимальная версия TLS (отключаем TLS 1.0 и 1.1)
    ssl_protocols TLSv1.2 TLSv1.3;

    # Предпочитаемые шифры (от наиболее безопасных к менее безопасным)
    # Приоритет серверным шифрам
    ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:DHE-RSA-AES128-GCM-SHA256:DHE-RSA-AES256-GCM-SHA384';
    ssl_prefer_server_ciphers off;

    # SSL сессии для производительности
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:50m;
    ssl_session_tickets off;

    # OCSP Stapling для Let's Encrypt сертификатов
    ssl_stapling on;
    ssl_stapling_verify on;
    resolver 8.8.8.8 8.8.4.4 1.1.1.1 valid=300s;
    resolver_timeout 5s;

    # =============================================================================
    # HTTP Server - Redirect all traffic to HTTPS
    # =============================================================================

    server {
        listen 80;
        server_name _;

        # Перенаправление всех HTTP запросов на HTTPS
        return 301 https://$host$request_uri;
    }

    # =============================================================================
    # HTTPS Server - Main Configuration
    # =============================================================================

    server {
        listen 443 ssl http2;
        server_name _;

        # =======================================================================
        # SSL Certificates - Paths inside container
        # =======================================================================

        # Для Let's Encrypt сертификатов:
        ssl_certificate /etc/letsencrypt/live/${DOMAIN}/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/${DOMAIN}/privkey.pem;

        # ИЛИ для самоподписанных сертификатов (раскомментируйте если используете):
        # ssl_certificate /etc/docker-tls/server-cert.pem;
        # ssl_certificate_key /etc/docker-tls/server-key.pem;

        # =======================================================================
        # Security Headers - OWASP Recommendations
        # =======================================================================

        # HSTS (HTTP Strict Transport Security)
        # Принудительное использование HTTPS в течение 1 года
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;

        # Content Security Policy
        # Защита от XSS и injection атак
        add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' https: wss:; frame-ancestors 'none'; base-uri 'self'; form-action 'self';" always;

        # X-Content-Type-Options
        # Запрет MIME-type sniffing
        add_header X-Content-Type-Options "nosniff" always;

        # X-Frame-Options
        # Защита от clickjacking
        add_header X-Frame-Options "DENY" always;

        # X-XSS-Protection
        # Включение XSS фильтра браузера
        add_header X-XSS-Protection "1; mode=block" always;

        # Referrer Policy
        # Контроль передачи Referer заголовка
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;

        # Permissions Policy (Feature Policy)
        # Ограничение возможностей браузера
        add_header Permissions-Policy "geolocation=(), microphone=(), camera=(), payment=(), usb=()" always;

        # =======================================================================
        # Document Root
        # =======================================================================

        root /usr/share/nginx/html;
        index index.html;

        # =======================================================================
        # Logging
        # =======================================================================

        access_log /var/log/nginx/access.log combined;
        error_log /var/log/nginx/error.log warn;

        # =======================================================================
        # SPA Routing - React Router support
        # =======================================================================

        location / {
            try_files $uri $uri/ /index.html;
            
            # Кэширование index.html для SPA
            add_header Cache-Control "no-cache, no-store, must-revalidate";
            add_header Pragma "no-cache";
            add_header Expires "0";
        }

        # =======================================================================
        # API Proxy - Backend connection
        # =======================================================================

        location /api {
            proxy_pass http://backend:8000;
            
            # Headers
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Port $server_port;

            # Timeouts
            proxy_connect_timeout 60s;
            proxy_send_timeout 60s;
            proxy_read_timeout 60s;

            # Buffering
            proxy_buffering off;
            proxy_request_buffering off;
        }

        # =======================================================================
        # WebSocket Proxy - For Docker logs streaming
        # =======================================================================

        location /api/docker/ws {
            proxy_pass http://backend:8000;
            
            # WebSocket specific headers
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            
            # Standard headers
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # WebSocket requires long timeout for persistent connections
            proxy_read_timeout 86400;
            proxy_send_timeout 86400;
            
            # Buffering off for real-time streaming
            proxy_buffering off;
            proxy_request_buffering off;
        }

        # =======================================================================
        # Health Check Endpoint
        # =======================================================================

        location /health {
            proxy_pass http://backend:8000/health;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            access_log off;
        }

        # =======================================================================
        # Cache Static Assets - Aggressive caching for immutable files
        # =======================================================================

        # JavaScript, CSS, fonts - versioned files with hash in name
        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot|otf)$ {
            expires 1y;
            add_header Cache-Control "public, immutable";
            access_log off;
            
            # Security headers for static files
            add_header X-Content-Type-Options "nosniff" always;
        }

        # HTML files - no caching
        location ~* \.html$ {
            expires -1;
            add_header Cache-Control "no-cache, no-store, must-revalidate";
            add_header Pragma "no-cache";
            add_header Expires "0";
        }

        # =======================================================================
        # Gzip Compression
        # =======================================================================

        gzip on;
        gzip_vary on;
        gzip_proxied any;
        gzip_comp_level 6;
        gzip_min_length 1000;
        gzip_types 
            text/plain
            text/css
            text/xml
            text/javascript
            application/json
            application/javascript
            application/x-javascript
            application/xml
            application/xml+rss
            application/xhtml+xml
            image/svg+xml;

        # =======================================================================
        # Rate Limiting - Basic protection
        # =======================================================================

        # Zone definition (10MB shared memory, 1 request per second)
        # limit_req_zone $binary_remote_addr zone=api_limit:10m rate=1r/s;

        # Apply rate limiting to API
        # location /api {
        #     limit_req zone=api_limit burst=20 nodelay;
        #     ...
        # }

        # =======================================================================
        # Security - Additional protections
        # =======================================================================

        # Hide nginx version
        server_tokens off;

        # Block access to hidden files (except .well-known for Let's Encrypt)
        location ~ /\. {
            deny all;
            access_log off;
            log_not_found off;
        }

        # Allow .well-known for Let's Encrypt validation
        location ~ /\.well-known/ {
            allow all;
        }

        # Block access to sensitive files
        location ~* /(docker-compose|\.env|\.git|README) {
            deny all;
            return 404;
        }
    }
}
```

---

## Переменные для nginx конфигурации

### Для Docker Compose

В `docker-compose.tls.yaml` добавьте переменные:

```yaml
services:
  frontend:
    environment:
      - DOMAIN=${LETSENCRYPT_DOMAIN:-localhost}
    volumes:
      - ./frontend/nginx-tls.conf:/etc/nginx/nginx.conf:ro
      - ${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}:/etc/letsencrypt:ro
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}:/etc/docker-tls:ro
```

---

## Проверка конфигурации nginx

### Тестирование перед запуском

```bash
# Проверка синтаксиса конфигурации
docker run --rm -v $(pwd)/frontend/nginx-tls.conf:/etc/nginx/nginx.conf:ro nginx:alpine nginx -t

# Проверка с подставленными переменными
docker run --rm \
  -e DOMAIN=localhost \
  -v $(pwd)/frontend/nginx-tls.conf:/etc/nginx/nginx.conf:ro \
  -v $(pwd)/certs:/etc/certs:ro \
  nginx:alpine nginx -t
```

### SSL Labs тест (для production)

Для проверки качества SSL конфигурации используйте [SSL Labs](https://www.ssllabs.com/ssltest/):

```bash
# Для публичного домена
# Откройте https://www.ssllabs.com/ssltest/ и введите ваш домен

# Ожидаемая оценка: A+
```

### Локальная проверка

```bash
# Проверка HTTPS подключения
curl -k -I https://localhost

# Проверка редиректа HTTP -> HTTPS
curl -I http://localhost

# Проверка заголовков безопасности
curl -k -I https://localhost | grep -E "Strict-Transport-Security|X-Frame-Options|X-Content-Type-Options|Content-Security-Policy"

# Проверка SSL/TLS версии
curl -k -v https://localhost 2>&1 | grep -E "TLSv|SSL"
```

---

## Troubleshooting

### Ошибка: cannot load certificate

```
nginx: [emerg] cannot load certificate "/etc/letsencrypt/live/domain/fullchain.pem": 
BIO_new_file() failed (SSL: error:02001002:system library:fopen:No such file or directory)
```

**Решение:**

1. Проверьте существование файлов:
```bash
ls -la ./certs/letsencrypt/live/your-domain/
```

2. Для самоподписанных сертификатов измените пути в nginx.conf:
```nginx
ssl_certificate /etc/docker-tls/server-cert.pem;
ssl_certificate_key /etc/docker-tls/server-key.pem;
```

### Ошибка: certificate signed by unknown authority

**Решение:**

Используйте `-k` флаг для curl при тестировании самоподписанных сертификатов:
```bash
curl -k https://localhost
```

Или добавьте CA сертификат в доверенные:

**Linux:**
```bash
sudo cp ./certs/docker-tls/ca.pem /usr/local/share/ca-certificates/
sudo update-ca-certificates
```

**Windows:**
```powershell
Import-Certificate -FilePath ".\certs\docker-tls\ca.pem" -CertStoreLocation Cert:\LocalMachine\Root
```

### WebSocket не работает

**Симптомы:**
```
WebSocket connection failed: Error during WebSocket handshake: 
Unexpected response code: 400
```

**Решение:**

Проверьте что nginx конфигурация имеет правильные WebSocket заголовки:
```nginx
location /api/docker/ws {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
}
```

---

## Дополнительные ресурсы

- [Nginx SSL Configuration](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [OWASP TLS Configuration](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Protection_Cheat_Sheet.html)
- [Mozilla SSL Configuration Generator](https://ssl-config.mozilla.org/)
- [SSL Labs Testing](https://www.ssllabs.com/ssltest/)
