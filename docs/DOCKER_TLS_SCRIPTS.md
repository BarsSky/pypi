# 📜 Скрипты для управления TLS-сертификатами

## Скрипт 1: generate-tls-certs.sh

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

# Парсинг SAN переменной
IFS=',' read -ra SAN_ITEMS <<< "${SAN}"
i=1
for item in "${SAN_ITEMS[@]}"; do
    if [[ "${item}" == DNS:* ]]; then
        echo "DNS.${i} = ${item#DNS:}" >> "${CERT_DIR}/server-ext.cnf"
    elif [[ "${item}" == IP:* ]]; then
        echo "IP.${i} = ${item#IP:}" >> "${CERT_DIR}/server-ext.cnf"
    fi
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
chmod 644 "${CERT_DIR}/ca.pem" "${CERT_DIR}/cert.pem" "${CERT_DIR}/server-cert.pem"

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
echo "   Windows: Скопируйте серверные сертификаты в %USERPROFILE%\\.docker\\"
echo "   Linux: Скопируйте серверные сертификаты в ~/.docker/"
echo ""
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

### Права доступа и запуск

```bash
# Linux/Mac
chmod +x scripts/generate-tls-certs.sh
sudo ./scripts/generate-tls-certs.sh localhost

# Windows PowerShell (с Git Bash)
chmod +x scripts/generate-tls-certs.sh
./scripts/generate-tls-certs.sh localhost
```

---

## Скрипт 2: generate-letsencrypt-certs.sh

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
WEBROOT_DIR="./certs/webroot"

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

# Создание директорий
mkdir -p "${CERT_DIR}" "${WEBROOT_DIR}"

# Флаг для staging/production
STAGING_FLAG=""
if [ "$MODE" = "staging" ]; then
    STAGING_FLAG="--staging"
    echo "⚠️  STAGING режим - сертификаты не доверенные (для тестирования)"
fi

# =============================================================================
# Проверка доступности порта 80
# =============================================================================
echo ""
echo "[Проверка] Проверка доступности порта 80..."

# Проверка для Linux
if command -v netstat &> /dev/null; then
    if netstat -tuln 2>/dev/null | grep -q ":80 "; then
        echo "⚠️  Порт 80 занят. Возможные решения:"
        echo "   1. Остановить nginx: docker compose stop frontend"
        echo "   2. Использовать DNS challenge вместо HTTP"
        echo ""
        read -p "Остановить frontend контейнер? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            docker compose stop frontend
            echo "✓ Frontend остановлен"
        fi
    fi
fi

# =============================================================================
# Метод 1: Webroot (рекомендуется, не требует остановки nginx)
# =============================================================================
echo ""
echo "[Метод 1] Webroot режим (рекомендуется)..."
echo ""

# Создание .well-known директории
mkdir -p "${WEBROOT_DIR}/.well-known/acme-challenge"

echo "Запрос сертификата у Let's Encrypt..."

docker run --rm \
    -v "${CERT_DIR}:/etc/letsencrypt" \
    -v "${WEBROOT_DIR}:/var/www/certbot" \
    certbot/certbot certonly \
    --webroot \
    --webroot-path=/var/www/certbot \
    -d "${DOMAIN}" \
    --email "${EMAIL}" \
    --agree-tos \
    --non-interactive \
    ${STAGING_FLAG} \
    --force-renewal

# =============================================================================
# Метод 2: Standalone (требует остановки nginx на порту 80)
# =============================================================================
# Раскомментируйте если webroot не работает:
#
# echo ""
# echo "[Метод 2] Standalone режим (требуется свободный порт 80)..."
# echo ""
#
# # Остановка nginx
# docker compose stop frontend 2>/dev/null || true
#
# docker run --rm \
#     -v "${CERT_DIR}:/etc/letsencrypt" \
#     -p 80:80 \
#     certbot/certbot certonly \
#     --standalone \
#     -d "${DOMAIN}" \
#     --email "${EMAIL}" \
#     --agree-tos \
#     --non-interactive \
#     ${STAGING_FLAG} \
#     --force-renewal
#
# # Запуск nginx обратно
# docker compose start frontend
# =============================================================================

# =============================================================================
# Метод 3: DNS Challenge (не требует порт 80)
# =============================================================================
# Для использования DNS challenge (Cloudflare, Route53, etc.):
#
# echo ""
# echo "[Метод 3] DNS Challenge (не требует порт 80)..."
# echo ""
#
# # Пример для Cloudflare:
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
echo "  fullchain.pem  - Полный цепочка сертификатов (для nginx)"
echo "  privkey.pem    - Приватный ключ (защитите!)"
echo "  cert.pem       - Сертификат домена"
echo "  chain.pem      - Цепочка CA"
echo ""
echo "=== Автоматическое продление ==="
echo ""
echo "Для продления используйте:"
echo "  docker compose -f compose.yaml -f docker-compose.tls.yaml run --rm certbot renew"
echo ""
echo "Или добавьте cron job:"
echo "  0 0 1 * * docker compose -f compose.yaml -f docker-compose.tls.yaml run --rm certbot renew"
echo ""

# Проверка срока действия
echo "=== Информация о сертификате ==="
if [ -f "${CERT_DIR}/live/${DOMAIN}/cert.pem" ]; then
    openssl x509 -in "${CERT_DIR}/live/${DOMAIN}/cert.pem" -noout -dates
fi
```

### Права доступа и запуск

```bash
# Linux/Mac
chmod +x scripts/generate-letsencrypt-certs.sh
sudo ./scripts/generate-letsencrypt-certs.sh pypi-mirror.example.com admin@example.com

# Windows PowerShell (с Git Bash)
chmod +x scripts/generate-letsencrypt-certs.sh
./scripts/generate-letsencrypt-certs.sh pypi-mirror.example.com admin@example.com
```

---

## Скрипт 3: verify-tls-security.sh

Создайте файл `scripts/verify-tls-security.sh`:

```bash
#!/bin/bash
# =============================================================================
# Скрипт верификации TLS безопасности
# =============================================================================

set -e

CERT_DIR="${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}"
DOMAIN="${DOCKER_TLS_HOSTNAME:-localhost}"
LETSENCRYPT_DOMAIN="${LETSENCRYPT_DOMAIN:-}"
LETSENCRYPT_CERT_PATH="${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}"

echo "=== TLS Security Verification ==="
echo ""

# Проверка существования файлов
echo "[1/7] Проверка файлов сертификатов..."
CERT_FILES=("ca.pem" "cert.pem" "key.pem" "server-cert.pem" "server-key.pem")
for file in "${CERT_FILES[@]}"; do
    if [ -f "${CERT_DIR}/${file}" ]; then
        echo "  ✓ ${file}"
    else
        echo "  ✗ ${file} НЕ НАЙДЕН"
    fi
done

# Проверка Let's Encrypt сертификатов если домен указан
if [ -n "${LETSENCRYPT_DOMAIN}" ]; then
    echo ""
    echo "  Let's Encrypt сертификаты:"
    LE_FILES=("fullchain.pem" "privkey.pem" "cert.pem" "chain.pem")
    for file in "${LE_FILES[@]}"; do
        le_path="${LETSENCRYPT_CERT_PATH}/live/${LETSENCRYPT_DOMAIN}/${file}"
        if [ -f "${le_path}" ]; then
            echo "    ✓ ${file}"
        else
            echo "    ⚠ ${file} не найден"
        fi
    done
fi

# Проверка прав доступа
echo ""
echo "[2/7] Проверка прав доступа..."
for file in key.pem server-key.pem; do
    if [ -f "${CERT_DIR}/${file}" ]; then
        perms=$(stat -c %a "${CERT_DIR}/${file}" 2>/dev/null || stat -f %A "${CERT_DIR}/${file}" 2>/dev/null || echo "unknown")
        if [ "$perms" = "600" ]; then
            echo "  ✓ ${file} имеет правильные права (600)"
        else
            echo "  ⚠ ${file} имеет права ${perms} (рекомендуется 600)"
        fi
    fi
done

# Проверка срока действия
echo ""
echo "[3/7] Проверка срока действия сертификатов..."
for file in cert.pem server-cert.pem ca.pem; do
    if [ -f "${CERT_DIR}/${file}" ]; then
        expiry=$(openssl x509 -in "${CERT_DIR}/${file}" -noout -enddate 2>/dev/null | cut -d= -f2)
        if [ -n "$expiry" ]; then
            echo "  • ${file}: действителен до ${expiry}"
        fi
    fi
done

# Проверка Let's Encrypt срока действия
if [ -n "${LETSENCRYPT_DOMAIN}" ] && [ -f "${LETSENCRYPT_CERT_PATH}/live/${LETSENCRYPT_DOMAIN}/cert.pem" ]; then
    echo "  Let's Encrypt:"
    expiry=$(openssl x509 -in "${LETSENCRYPT_CERT_PATH}/live/${LETSENCRYPT_DOMAIN}/cert.pem" -noout -enddate)
    echo "    ${expiry}"
fi

# Проверка цепочки
echo ""
echo "[4/7] Проверка цепочки сертификатов..."
if openssl verify -CAfile "${CERT_DIR}/ca.pem" "${CERT_DIR}/cert.pem" >/dev/null 2>&1; then
    echo "  ✓ Клиентский сертификат подписан CA"
else
    echo "  ✗ Клиентский сертификат НЕ прошел проверку"
fi

if openssl verify -CAfile "${CERT_DIR}/ca.pem" "${CERT_DIR}/server-cert.pem" >/dev/null 2>&1; then
    echo "  ✓ Серверный сертификат подписан CA"
else
    echo "  ✗ Серверный сертификат НЕ прошел проверку"
fi

# Проверка CN/SAN
echo ""
echo "[5/7] Проверка CN/SAN..."
if [ -f "${CERT_DIR}/server-cert.pem" ]; then
    cn=$(openssl x509 -in "${CERT_DIR}/server-cert.pem" -noout -subject 2>/dev/null | grep -oP "CN\s*=\s*\K[^,]+" | xargs 2>/dev/null || echo "unknown")
    echo "  • Server CN: ${cn}"

    san=$(openssl x509 -in "${CERT_DIR}/server-cert.pem" -noout -ext subjectAltName 2>/dev/null | grep -v "Subject Alternative Name:" | xargs 2>/dev/null || echo "unknown")
    echo "  • SAN: ${san}"

    if [[ "${san}" == *"${DOMAIN}"* ]]; then
        echo "  ✓ SAN содержит правильный хост '${DOMAIN}'"
    else
        echo "  ⚠ SAN может не содержать хост '${DOMAIN}'"
    fi
fi

# Проверка размера ключа
echo ""
echo "[6/7] Проверка размера ключа..."
for file in key.pem server-key.pem; do
    if [ -f "${CERT_DIR}/${file}" ]; then
        key_size=$(openssl rsa -in "${CERT_DIR}/${file}" -text -noout 2>/dev/null | grep "Private-Key:" | grep -oP "\d+" | head -1)
        if [ -n "$key_size" ] && [ "$key_size" -ge 4096 ]; then
            echo "  ✓ ${file}: ${key_size} бит (рекомендуется)"
        elif [ -n "$key_size" ] && [ "$key_size" -ge 2048 ]; then
            echo "  ⚠ ${file}: ${key_size} бит (минимум 2048, рекомендуется 4096)"
        else
            echo "  ⚠ ${file}: размер не определен"
        fi
    fi
done

# Проверка подключения к Docker
echo ""
echo "[7/7] Проверка подключения к Docker Daemon..."
if command -v docker &> /dev/null; then
    if docker -H "tcp://${DOMAIN}:2376" --tlsverify ps >/dev/null 2>&1; then
        echo "  ✓ Подключение к Docker Daemon успешно"
        echo "     TLS версия:"
        docker -H "tcp://${DOMAIN}:2376" --tlsverify version 2>/dev/null | grep -i "TLS" || echo "     (информация о TLS недоступна)"
    else
        echo "  ✗ Подключение к Docker Daemon НЕ удалось"
        echo "     Проверьте что Docker daemon запущен с TLS"
    fi
else
    echo "  ⚠ Docker CLI не найден"
fi

# Проверка HTTPS (если frontend запущен)
echo ""
echo "=== Проверка HTTPS ==="
if command -v curl &> /dev/null; then
    echo "Проверка HTTPS подключения..."
    if curl -k -s -o /dev/null -w "%{http_code}" "https://${DOMAIN}" 2>/dev/null | grep -q "200\|301\|302"; then
        echo "  ✓ HTTPS доступен"
        
        # Проверка заголовков безопасности
        echo "  Заголовки безопасности:"
        curl -k -s -I "https://${DOMAIN}" 2>/dev/null | grep -iE "strict-transport-security|x-frame-options|x-content-type-options" || echo "    (не найдены)"
    else
        echo "  ⚠ HTTPS недоступен или frontend не запущен"
    fi
fi

echo ""
echo "=== Verification Complete ==="
```

### Запуск проверки

```bash
chmod +x scripts/verify-tls-security.sh
./scripts/verify-tls-security.sh
```

---

## Скрипт 4: renew-letsencrypt-certs.sh

Создайте файл `scripts/renew-letsencrypt-certs.sh`:

```bash
#!/bin/bash
# =============================================================================
# Скрипт продления сертификатов Let's Encrypt
# =============================================================================

set -e

CERT_DIR="${LETSENCRYPT_CERT_PATH:-./certs/letsencrypt}"
DOMAIN="${LETSENCRYPT_DOMAIN:-}"
WEBROOT_DIR="./certs/webroot"

echo "=== Продление сертификатов Let's Encrypt ==="
echo ""

if [ -z "${DOMAIN}" ]; then
    echo "❌ Ошибка: LETSENCRYPT_DOMAIN не установлен"
    echo "Установите переменную окружения или передайте домен как аргумент:"
    echo "  $0 <domain>"
    exit 1
fi

# Проверка срока действия текущего сертификата
if [ -f "${CERT_DIR}/live/${DOMAIN}/cert.pem" ]; then
    echo "[Информация] Текущий сертификат:"
    openssl x509 -in "${CERT_DIR}/live/${DOMAIN}/cert.pem" -noout -dates
    echo ""
    
    # Проверка дней до истечения
    expiry_date=$(openssl x509 -in "${CERT_DIR}/live/${DOMAIN}/cert.pem" -noout -enddate | cut -d= -f2)
    expiry_epoch=$(date -d "$expiry_date" +%s 2>/dev/null || date -j -f "%b %d %T %Y %Z" "$expiry_date" +%s 2>/dev/null || echo "0")
    current_epoch=$(date +%s)
    days_left=$(( (expiry_epoch - current_epoch) / 86400 ))
    
    echo "  Дней до истечения: ${days_left}"
    
    if [ ${days_left} -gt 30 ]; then
        echo "  ⚠️  Сертификат действителен более 30 дней"
        read -p "Продолжить продление? (y/n): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo "Продление отменено"
            exit 0
        fi
    fi
fi

# Продление
echo "[Продление] Запрос продления сертификата..."

docker run --rm \
    -v "${CERT_DIR}:/etc/letsencrypt" \
    -v "${WEBROOT_DIR}:/var/www/certbot" \
    certbot/certbot renew \
    --webroot \
    --webroot-path=/var/www/certbot \
    --quiet

# Проверка результата
if [ $? -eq 0 ]; then
    echo ""
    echo "✓ Сертификат успешно продлен"
    
    # Перезагрузка frontend для применения нового сертификата
    echo ""
    echo "[Перезагрузка] Перезагрузка frontend контейнера..."
    docker compose -f compose.yaml -f docker-compose.tls.yaml restart frontend
    
    echo ""
    echo "=== Продление завершено ==="
    
    # Проверка нового сертификата
    if [ -f "${CERT_DIR}/live/${DOMAIN}/cert.pem" ]; then
        echo ""
        echo "Новый сертификат:"
        openssl x509 -in "${CERT_DIR}/live/${DOMAIN}/cert.pem" -noout -dates
    fi
else
    echo ""
    echo "❌ Ошибка при продлении сертификата"
    exit 1
fi
```

### Запуск продления

```bash
chmod +x scripts/renew-letsencrypt-certs.sh
./scripts/renew-letsencrypt-certs.sh
```

---

## Скрипт 5: setup-docker-tls-host.sh (Linux)

Создайте файл `scripts/setup-docker-tls-host.sh`:

```bash
#!/bin/bash
# =============================================================================
# Скрипт настройки Docker Daemon для TLS на Linux хосте
# =============================================================================

set -e

CERT_DIR="${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}"
DOCKER_TLS_DIR="/etc/docker/tls"

echo "=== Настройка Docker Daemon для TLS на Linux ==="
echo ""

# Проверка root прав
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Требуется запуск от root"
    echo "Используйте: sudo $0"
    exit 1
fi

# Проверка существования сертификатов
if [ ! -f "${CERT_DIR}/server-cert.pem" ] || [ ! -f "${CERT_DIR}/server-key.pem" ] || [ ! -f "${CERT_DIR}/ca.pem" ]; then
    echo "❌ Сертификаты не найдены в ${CERT_DIR}"
    echo "Сначала запустите generate-tls-certs.sh"
    exit 1
fi

# Создание директории Docker TLS
echo "[1/4] Создание директории Docker TLS..."
mkdir -p "${DOCKER_TLS_DIR}"
chmod 700 "${DOCKER_TLS_DIR}"

# Копирование сертификатов
echo "[2/4] Копирование сертификатов..."
cp "${CERT_DIR}/ca.pem" "${DOCKER_TLS_DIR}/ca.pem"
cp "${CERT_DIR}/server-cert.pem" "${DOCKER_TLS_DIR}/cert.pem"
cp "${CERT_DIR}/server-key.pem" "${DOCKER_TLS_DIR}/key.pem"

chmod 644 "${DOCKER_TLS_DIR}/ca.pem" "${DOCKER_TLS_DIR}/cert.pem"
chmod 600 "${DOCKER_TLS_DIR}/key.pem"

echo "  ✓ Сертификаты скопированы в ${DOCKER_TLS_DIR}"

# Создание/обновление daemon.json
echo "[3/4] Настройка daemon.json..."

DAEMON_JSON="/etc/docker/daemon.json"

if [ -f "${DAEMON_JSON}" ]; then
    # Резервная копия
    cp "${DAEMON_JSON}" "${DAEMON_JSON}.bak.$(date +%Y%m%d%H%M%S)"
    echo "  ✓ Создана резервная копия daemon.json.bak"
fi

# Создание нового daemon.json
cat > "${DAEMON_JSON}" << EOF
{
  "tls": true,
  "tlsverify": true,
  "tlscacert": "${DOCKER_TLS_DIR}/ca.pem",
  "tlscert": "${DOCKER_TLS_DIR}/cert.pem",
  "tlskey": "${DOCKER_TLS_DIR}/key.pem",
  "hosts": ["tcp://0.0.0.0:2376", "unix:///var/run/docker.sock"]
}
EOF

echo "  ✓ daemon.json настроен"

# Проверка systemd конфигурации
echo "[4/4] Проверка systemd конфигурации..."

SYSTEMD_OVERRIDE="/etc/systemd/system/docker.service.d/tls.conf"

if [ -f "${SYSTEMD_OVERRIDE}" ]; then
    echo "  ⚠️  systemd override уже существует"
    read -p "Пересоздать? (y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Пропущено"
    else
        mkdir -p "$(dirname "${SYSTEMD_OVERRIDE}")"
        cat > "${SYSTEMD_OVERRIDE}" << EOF
[Service]
ExecStart=
ExecStart=/usr/bin/dockerd -H fd:// --config-file=${DAEMON_JSON}
EOF
        echo "  ✓ systemd override создан"
    fi
else
    mkdir -p "$(dirname "${SYSTEMD_OVERRIDE}")"
    cat > "${SYSTEMD_OVERRIDE}" << EOF
[Service]
ExecStart=
ExecStart=/usr/bin/dockerd -H fd:// --config-file=${DAEMON_JSON}
EOF
    echo "  ✓ systemd override создан"
fi

# Перезапуск Docker
echo ""
echo "[Перезапуск] Перезапуск Docker daemon..."
systemctl daemon-reload
systemctl restart docker

# Проверка статуса
echo ""
echo "[Проверка] Проверка статуса Docker..."
if systemctl is-active --quiet docker; then
    echo "  ✓ Docker daemon запущен"
    
    # Проверка TLS подключения
    echo ""
    echo "[Тест] Проверка TLS подключения..."
    if docker -H tcp://localhost:2376 --tlsverify ps >/dev/null 2>&1; then
        echo "  ✓ TLS подключение работает"
    else
        echo "  ⚠️  TLS подключение не работает"
        echo "     Проверьте логи: journalctl -u docker"
    fi
else
    echo "  ❌ Docker daemon не запущен"
    echo "     Проверьте логи: journalctl -u docker"
    exit 1
fi

echo ""
echo "=== Настройка завершена успешно ==="
echo ""
echo "Сертификаты для клиентского подключения:"
echo "  CA:     ${CERT_DIR}/ca.pem"
echo "  Cert:   ${CERT_DIR}/cert.pem"
echo "  Key:    ${CERT_DIR}/key.pem"
echo ""
echo "Для подключения с клиента:"
echo "  export DOCKER_HOST=tcp://localhost:2376"
echo "  export DOCKER_TLS_VERIFY=1"
echo "  export DOCKER_CERT_PATH=${CERT_DIR}"
echo ""
```

### Запуск настройки Docker TLS

```bash
chmod +x scripts/setup-docker-tls-host.sh
sudo ./scripts/setup-docker-tls-host.sh
```
