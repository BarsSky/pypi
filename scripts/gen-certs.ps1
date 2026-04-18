# PowerShell скрипт для генерации самоподписанных TLS сертификатов
# Использование: .\scripts\gen-certs.ps1

$CERT_DIR = "certs\docker-tls"
$CA_DIR = "$CERT_DIR\ca"

Write-Host "=== Генерация самоподписанных TLS сертификатов ==="

# Очистка директории
Write-Host "Очистка директории..."
if (Test-Path $CERT_DIR) {
    Get-ChildItem -Path $CERT_DIR -File -Include *.pem,*.csr,*.srl,*.cnf | Remove-Item -Force
    # Удаляем проблемные директории если они существуют
    @("key.pem", "cert.pem", "ca.pem") | ForEach-Object {
        $path = Join-Path $CERT_DIR $_
        if (Test-Path $path -PathType Container) {
            Remove-Item -Path $path -Recurse -Force
        }
    }
}

# Создание директорий
New-Item -ItemType Directory -Path $CA_DIR -Force | Out-Null
Write-Host "Директория: $CERT_DIR"

# Запуск Docker контейнера для генерации
Write-Host "Генерация сертификатов..."

$dockerCommand = @"
docker run --rm -v "$(Convert-Path $CERT_DIR):/certs" -w /certs alpine:latest sh -c "
    apk add --no-cache openssl &&
    
    # Настройка прав
    chmod 700 /certs &&
    mkdir -p /certs/ca &&
    chmod 700 /certs/ca &&
    
    # Генерация CA ключа
    echo 'Генерация CA ключа...' &&
    openssl genrsa -out /certs/ca/ca-key.pem 4096 2>/dev/null &&
    chmod 600 /certs/ca/ca-key.pem &&
    
    # Генерация CA сертификата
    echo 'Генерация CA сертификата...' &&
    openssl req -new -x509 -days 365 -key /certs/ca/ca-key.pem -out /certs/ca/ca.pem `
        -subj '/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=Docker CA' &&
    
    # Генерация серверного ключа
    echo 'Генерация серверного ключа...' &&
    openssl genrsa -out /certs/server-key.pem 4096 2>/dev/null &&
    chmod 600 /certs/server-key.pem &&
    
    # Генерация CSR для сервера
    echo 'Генерация серверного CSR...' &&
    openssl req -new -key /certs/server-key.pem -out /certs/server.csr `
        -subj '/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=pypi.skynas.ru' &&
    
    # Создан��е конфига для server extension
    echo 'Создание server-ext.cnf...' &&
    echo 'authorityKeyIdentifier=keyid,issuer' > /certs/server-ext.cnf &&
    echo 'basicConstraints=CA:FALSE' >> /certs/server-ext.cnf &&
    echo 'keyUsage=digitalSignature,keyEncipherment' >> /certs/server-ext.cnf &&
    echo 'extendedKeyUsage=serverAuth' >> /certs/server-ext.cnf &&
    
    # Подписание серверного сертификата
    echo 'Подписание серверного сертификата...' &&
    openssl x509 -req -days 365 -in /certs/server.csr -CA /certs/ca/ca.pem `
        -CAkey /certs/ca/ca-key.pem -CAcreateserial -out /certs/server-cert.pem `
        -extfile /certs/server-ext.cnf 2>/dev/null &&
    
    # Генерация клиентского ключа
    echo 'Генерация клиентского ключа...' &&
    openssl genrsa -out /certs/key.pem 4096 2>/dev/null &&
    chmod 600 /certs/key.pem &&
    
    # Генерация CSR для клиента
    echo 'Генерация клиентского CSR...' &&
    openssl req -new -key /certs/key.pem -out /certs/client.csr `
        -subj '/C=RU/ST=Moscow/L=Moscow/O=PyPI Mirror Manager/OU=IT Security/CN=pypi.skynas.ru' &&
    
    # Создание конфига для client extension
    echo 'Создание client-ext.cnf...' &&
    echo 'authorityKeyIdentifier=keyid,issuer' > /certs/client-ext.cnf &&
    echo 'basicConstraints=CA:FALSE' >> /certs/client-ext.cnf &&
    echo 'keyUsage=digitalSignature,keyEncipherment' >> /certs/client-ext.cnf &&
    echo 'extendedKeyUsage=clientAuth' >> /certs/client-ext.cnf &&
    
    # Подписание клиентского сертификата
    echo 'Подписание клиентского сертификата...' &&
    openssl x509 -req -days 365 -in /certs/client.csr -CA /certs/ca/ca.pem `
        -CAkey /certs/ca/ca-key.pem -CAcreateserial -out /certs/cert.pem `
        -extfile /certs/client-ext.cnf 2>/dev/null &&
    
    # Копирование CA сертификата
    echo 'Копирование CA сертификата...' &&
    cp /certs/ca/ca.pem /certs/ca.pem &&
    
    # Установка прав
    chmod 600 /certs/*.pem &&
    chmod 644 /certs/ca.pem /certs/cert.pem /certs/server-cert.pem &&
    
    # Очистка временных файлов
    rm -f /certs/*.csr /certs/*.srl /certs/*.cnf &&
    
    echo '=== Генерация завершена ===' &&
    ls -la /certs/
"
"@

Invoke-Expression $dockerCommand

Write-Host ""
Write-Host "=== Проверка сертификатов ==="
if (Test-Path "$CERT_DIR\ca.pem") { Write-Host "✓ CA сертификат: $CERT_DIR\ca.pem" }
if (Test-Path "$CERT_DIR\cert.pem") { Write-Host "✓ Клиентский сертификат: $CERT_DIR\cert.pem" }
if (Test-Path "$CERT_DIR\key.pem") { Write-Host "✓ Клиентский ключ: $CERT_DIR\key.pem" }
if (Test-Path "$CERT_DIR\server-cert.pem") { Write-Host "✓ Серверный сертификат: $CERT_DIR\server-cert.pem" }
if (Test-Path "$CERT_DIR\server-key.pem") { Write-Host "✓ Серверный ключ: $CERT_DIR\server-key.pem" }
