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
