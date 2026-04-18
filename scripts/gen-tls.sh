#!/bin/sh
# Скрипт генерации самоподписанных TLS сертификатов

set -e

# Установка openssl
echo "Установка openssl..."
apk add --no-cache openssl 2>/dev/null || true

CERT_DIR="/certs"
CA_DIR="$CERT_DIR/ca"

echo "=== Генерация самоподписанных TLS сертификатов ==="

# Очистка
rm -rf "$CERT_DIR"/key.pem "$CERT_DIR"/cert.pem "$CERT_DIR"/ca.pem 2>/dev/null || true
rm -f "$CERT_DIR"/*.csr "$CERT_DIR"/*.srl "$CERT_DIR"/*.cnf 2>/dev/null || true

# Создание директорий
mkdir -p "$CA_DIR"
chmod 700 "$CERT_DIR" "$CA_DIR"

# Генерация CA
echo "[1/6] Генерация CA ключа..."
openssl genrsa -out "$CA_DIR/ca-key.pem" 4096 2>/dev/null
chmod 600 "$CA_DIR/ca-key.pem"

echo "[2/6] Генерация CA сертификата..."
openssl req -new -x509 -days 365 \
    -key "$CA_DIR/ca-key.pem" \
    -out "$CA_DIR/ca.pem" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=Docker CA"

# Генерация серверного сертификата
echo "[3/6] Генерация серверного ключа..."
openssl genrsa -out "$CERT_DIR/server-key.pem" 4096 2>/dev/null
chmod 600 "$CERT_DIR/server-key.pem"

echo "[4/6] Генерация серверного CSR..."
openssl req -new \
    -key "$CERT_DIR/server-key.pem" \
    -out "$CERT_DIR/server.csr" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=pypi.skynas.ru"

echo "Создание server-ext.cnf..."
cat > "$CERT_DIR/server-ext.cnf" << 'EOF'
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

echo "[5/6] Подписание серверного сертификата..."
openssl x509 -req -days 365 \
    -in "$CERT_DIR/server.csr" \
    -CA "$CA_DIR/ca.pem" \
    -CAkey "$CA_DIR/ca-key.pem" \
    -CAcreateserial \
    -out "$CERT_DIR/server-cert.pem" \
    -extfile "$CERT_DIR/server-ext.cnf" 2>/dev/null

# Генерация клиентского сертификата
echo "[6/6] Генерация клиентского сертификата..."
openssl genrsa -out "$CERT_DIR/key.pem" 4096 2>/dev/null
chmod 600 "$CERT_DIR/key.pem"

openssl req -new \
    -key "$CERT_DIR/key.pem" \
    -out "$CERT_DIR/client.csr" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=pypi.skynas.ru"

echo "Создание client-ext.cnf..."
cat > "$CERT_DIR/client-ext.cnf" << 'EOF'
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
EOF

openssl x509 -req -days 365 \
    -in "$CERT_DIR/client.csr" \
    -CA "$CA_DIR/ca.pem" \
    -CAkey "$CA_DIR/ca-key.pem" \
    -CAcreateserial \
    -out "$CERT_DIR/cert.pem" \
    -extfile "$CERT_DIR/client-ext.cnf" 2>/dev/null

# Копирование CA
echo "Копирование CA сертификата..."
cp "$CA_DIR/ca.pem" "$CERT_DIR/ca.pem"

# Права доступа
chmod 600 "$CERT_DIR"/*.pem
chmod 644 "$CERT_DIR/ca.pem" "$CERT_DIR/cert.pem" "$CERT_DIR/server-cert.pem"

# Очистка
rm -f "$CERT_DIR"/*.csr "$CERT_DIR"/*.srl "$CERT_DIR"/*.cnf

echo ""
echo "=== Генерация завершена ==="
echo ""
echo "Созданные файлы:"
ls -la "$CERT_DIR"/*.pem
echo ""
echo "CA сертификат: $CA_DIR/ca.pem"
