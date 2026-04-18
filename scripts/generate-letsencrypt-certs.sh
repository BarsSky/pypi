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
