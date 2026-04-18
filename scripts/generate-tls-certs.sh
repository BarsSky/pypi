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
rm -f "${CERT_DIR}"/*.pem "${CERT_DIR}"/*.srl "${CA_DIR}"/*.pem "${CA_DIR}"/*.srl 2>/dev/null || true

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
rm -f "${CERT_DIR}"/*.csr "${CERT_DIR}"/*.srl "${CERT_DIR}"/*.cnf 2>/dev/null || true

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
