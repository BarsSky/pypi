#!/bin/sh
# Скрипт генерации клиентского сертификата

set -e

CERT_DIR="/certs"
CA_DIR="$CERT_DIR/ca"

echo "=== Генерация клиентского сертификата ==="

# Очистка - используем find для удаления файлов
find "$CERT_DIR" -maxdepth 1 -name "*.csr" -delete 2>/dev/null || true
find "$CERT_DIR" -maxdepth 1 -name "*.srl" -delete 2>/dev/null || true
find "$CERT_DIR" -maxdepth 1 -name "*.cnf" -delete 2>/dev/null || true

# Установка openssl
apk add --no-cache openssl 2>/dev/null

# Генерация клиентского ключа (используем временное имя)
echo "Генерация клиентского ключа..."
openssl genrsa -out "$CERT_DIR/client-key-temp.pem" 4096 2>/dev/null
chmod 600 "$CERT_DIR/client-key-temp.pem"

# Генерация CSR
echo "Генерация CSR..."
openssl req -new \
    -key "$CERT_DIR/client-key-temp.pem" \
    -out "$CERT_DIR/client.csr" \
    -subj "/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=pypi.skynas.ru"

# Создание конфига
echo "Создание client-ext.cnf..."
cat > "$CERT_DIR/client-ext.cnf" << 'EOF'
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
EOF

# Подписание сертификата
echo "Подписание клиентского сертификата..."
openssl x509 -req -days 365 \
    -in "$CERT_DIR/client.csr" \
    -CA "$CA_DIR/ca.pem" \
    -CAkey "$CA_DIR/ca-key.pem" \
    -CAcreateserial \
    -out "$CERT_DIR/cert.pem" \
    -extfile "$CERT_DIR/client-ext.cnf" 2>/dev/null

# Копирование CA (используем временное имя)
echo "Копирование CA сертификата..."
cp "$CA_DIR/ca.pem" "$CERT_DIR/ca-temp.pem"

# Переименование файлов
mv "$CERT_DIR/client-key-temp.pem" "$CERT_DIR/key.pem"
mv "$CERT_DIR/ca-temp.pem" "$CERT_DIR/ca.pem"

# Права доступа
chmod 600 "$CERT_DIR/key.pem"
chmod 600 "$CERT_DIR/server-key.pem"
chmod 644 "$CERT_DIR/ca.pem" "$CERT_DIR/cert.pem" "$CERT_DIR/server-cert.pem"

# Очистка
rm -f "$CERT_DIR"/*.csr "$CERT_DIR"/*.srl "$CERT_DIR"/*.cnf

echo ""
echo "=== Готово ==="
ls -la "$CERT_DIR"/*.pem
