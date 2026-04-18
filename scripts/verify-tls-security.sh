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
