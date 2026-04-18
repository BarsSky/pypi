#!/bin/sh
# Скрипт генерации самоподписных TLS сертификатов для PyPI Mirror Manager
# Использование: docker run -v ./certs/docker-tls-files:/certs alpine sh /scripts/certgen.sh

set -e

CERT_DIR="/certs"
CA_DIR="$CERT_DIR/ca"

echo "=== TLS Certificate Generator ==="

# Проверка существования сертификатов
if [ -f "$CERT_DIR/server-cert.pem" ] && [ -f "$CERT_DIR/server-key.pem" ]; then
    echo "Сертификаты уже существуют, пропускаем генерацию"
    exit 0
fi

echo "Генерация самоподписных TLS сертификатов..."

# Установка openssl
apk add --no-cache openssl

# Создание директорий
mkdir -p "$CA_DIR"
chmod 700 "$CERT_DIR" "$CA_DIR"

# Параметры сертификатов
CERT_DAYS="${CERT_DAYS:-365}"
CERT_CN="${CERT_CN:-pypi.skynas.ru}"
CERT_ORG="${CERT_ORG:-PyPI Mirror Manager}"

# Генерация CA ключа
echo "[1/7] Генерация CA ключа..."
openssl genrsa -out "$CA_DIR/ca-key.pem" 4096 2>/dev/null
chmod 600 "$CA_DIR/ca-key.pem"

# Генерация CA сертификата
echo "[2/7] Генерация CA сертификата..."
openssl req -new -x509 -days 365 \
    -key "$CA_DIR/ca-key.pem" \
    -out "$CA_DIR/ca.pem" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=${CERT_ORG}/OU=IT Security/CN=Docker CA"

# Генерация серверного ключа
echo "[3/7] Генерация серверного ключа..."
openssl genrsa -out "$CERT_DIR/server-key.pem" 4096 2>/dev/null
chmod 600 "$CERT_DIR/server-key.pem"

# Создание конфига для server extension с SAN
echo "Создание server-ext.cnf..."
cat > "$CERT_DIR/server-ext.cnf" << EOF
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1,DNS:${CERT_CN}
EOF

# Генерация CSR для сервера
echo "[4/7] Генерация серверного CSR..."
openssl req -new \
    -key "$CERT_DIR/server-key.pem" \
    -out "$CERT_DIR/server.csr" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=${CERT_ORG}/OU=IT Security/CN=${CERT_CN}"

# Подписание серверного сертификата
echo "[5/7] Подписание серверного сертификата..."
openssl x509 -req -days "$CERT_DAYS" \
    -in "$CERT_DIR/server.csr" \
    -CA "$CA_DIR/ca.pem" \
    -CAkey "$CA_DIR/ca-key.pem" \
    -CAcreateserial \
    -out "$CERT_DIR/server-cert.pem" \
    -extfile "$CERT_DIR/server-ext.cnf" 2>/dev/null

# Копирование CA для клиента
echo "[6/7] Копирование CA сертификата..."
cp "$CA_DIR/ca.pem" "$CERT_DIR/ca.pem"

# Генерация клиентского сертификата для Docker
echo "[7/7] Генерация клиентского сертификата..."
openssl genrsa -out "$CERT_DIR/key.pem" 4096 2>/dev/null
chmod 600 "$CERT_DIR/key.pem"

openssl req -new \
    -key "$CERT_DIR/key.pem" \
    -out "$CERT_DIR/client.csr" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=${CERT_ORG}/OU=IT Security/CN=${CERT_CN}"

cat > "$CERT_DIR/client-ext.cnf" << EOF
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
EOF

openssl x509 -req -days "$CERT_DAYS" \
    -in "$CERT_DIR/client.csr" \
    -CA "$CA_DIR/ca.pem" \
    -CAkey "$CA_DIR/ca-key.pem" \
    -CAcreateserial \
    -out "$CERT_DIR/cert.pem" \
    -extfile "$CERT_DIR/client-ext.cnf" 2>/dev/null

# Установка прав
chmod 600 "$CERT_DIR"/*.pem
chmod 644 "$CERT_DIR/ca.pem" "$CERT_DIR/cert.pem" "$CERT_DIR/server-cert.pem"

# Очистка временных файлов
rm -f "$CERT_DIR"/*.csr "$CERT_DIR"/*.srl "$CERT_DIR"/*.cnf

echo ""
echo "=== Генерация завершена ==="
echo ""
echo "Созданные файлы:"
ls -la "$CERT_DIR"/*.pem
echo ""
echo "CA сертификат: $CERT_DIR/ca.pem"
echo "Серверный сертификат: $CERT_DIR/server-cert.pem"
echo "Клиентский сертификат: $CERT_DIR/cert.pem"
