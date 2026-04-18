# PowerShell скрипт проверки TLS подключения к Docker
# Использование: .\scripts\verify-docker-tls.ps1

Write-Host "=== Docker TLS Verification ===" -ForegroundColor Cyan

$CERT_DIR = "certs\docker-tls-files"
$DOCKER_TLS_HOSTNAME = if ($env:DOCKER_TLS_HOSTNAME) { $env:DOCKER_TLS_HOSTNAME } else { "localhost" }

# [1/5] Проверка файлов сертификатов
Write-Host "`n[1/5] Проверка файлов сертификатов..." -ForegroundColor Yellow
$certFiles = @("ca.pem", "cert.pem", "key.pem", "server-cert.pem", "server-key.pem")
$allFilesExist = $true

foreach ($file in $certFiles) {
    $path = "$CERT_DIR\$file"
    if (Test-Path $path) {
        Write-Host "  ✓ $file" -ForegroundColor Green
    } else {
        Write-Host "  ✗ $file - НЕ НАЙДЕН" -ForegroundColor Red
        $allFilesExist = $false
    }
}

if (-not $allFilesExist) {
    Write-Host "`n❌ Отсутствуют файлы сертификатов!" -ForegroundColor Red
    Write-Host "Запустите генерацию: docker compose --profile tls run --rm certgen"
    exit 1
}

# [2/5] Проверка срока действия сертификатов
Write-Host "`n[2/5] Проверка срока действия сертификатов..." -ForegroundColor Yellow

try {
    $serverCert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2
    $serverCert.Import("$CERT_DIR\server-cert.pem")
    
    $now = Get-Date
    $notBefore = $serverCert.NotBefore
    $notAfter = $serverCert.NotAfter
    
    Write-Host "  Серверный сертификат:" -ForegroundColor White
    Write-Host "    Действует с: $notBefore" -ForegroundColor Gray
    Write-Host "    Действует до: $notAfter" -ForegroundColor Gray
    
    if ($now -lt $notBefore) {
        Write-Host "    ⚠️  Сертификат ещё не действителен!" -ForegroundColor Yellow
    } elseif ($now -gt $notAfter) {
        Write-Host "    ❌ Сертификат истёк!" -ForegroundColor Red
    } else {
        $daysLeft = ($notAfter - $now).Days
        Write-Host "    ✓ Действителен (осталось дней: $daysLeft)" -ForegroundColor Green
    }
} catch {
    Write-Host "  ⚠️  Не удалось прочитать сертификат" -ForegroundColor Yellow
}

# [3/5] Проверка цепочки сертификатов
Write-Host "`n[3/5] Проверка цепочки сертификатов..." -ForegroundColor Yellow

try {
    $caCert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2
    $caCert.Import("$CERT_DIR\ca.pem")
    
    $chain = New-Object System.Security.Cryptography.X509Certificates.X509Chain
    $chain.ChainPolicy.RevocationMode = [System.Security.Cryptography.X509Certificates.X509RevocationMode]::NoCheck
    $chain.ChainPolicy.RevocationFlag = [System.Security.Cryptography.X509Certificates.X509RevocationFlag]::ExcludeRoot
    
    $valid = $chain.Build($serverCert)
    
    if ($valid) {
        Write-Host "  ✓ Цепочка сертификатов действительна" -ForegroundColor Green
    } else {
        Write-Host "  ⚠️  Цепочка сертификатов не проверена (ожидаемо для самоподписных)" -ForegroundColor Yellow
    }
    
    $chain.Dispose()
    $caCert.Dispose()
    $serverCert.Dispose()
} catch {
    Write-Host "  ⚠️  Не удалось проверить цепочку" -ForegroundColor Yellow
}

# [4/5] Проверка Docker подключения
Write-Host "`n[4/5] Проверка Docker подключения..." -ForegroundColor Yellow

# Проверка без TLS (порт 2375)
Write-Host "  Проверка TCP:2375 (без TLS)..." -ForegroundColor Gray
try {
    $tcpClient = New-Object System.Net.Sockets.TcpClient
    $tcpClient.ConnectAsync("localhost", 2375).Wait(2000) | Out-Null
    if ($tcpClient.Connected) {
        Write-Host "  ✓ Порт 2375 открыт" -ForegroundColor Green
        $tcpClient.Close()
    }
} catch {
    Write-Host "  ✗ Порт 2375 недоступен" -ForegroundColor Red
}

# Проверка с TLS (порт 2376)
Write-Host "  Проверка TCP:2376 (TLS)..." -ForegroundColor Gray
try {
    $tcpClient = New-Object System.Net.Sockets.TcpClient
    $connectResult = $tcpClient.ConnectAsync("localhost", 2376).Wait(2000)
    if ($connectResult -and $tcpClient.Connected) {
        Write-Host "  ✓ Порт 2376 открыт" -ForegroundColor Green
        $tcpClient.Close()
    } else {
        Write-Host "  ✗ Порт 2376 недоступен" -ForegroundColor Red
    }
} catch {
    Write-Host "  ✗ Порт 2376 недоступен" -ForegroundColor Red
}

# Проверка через docker CLI
Write-Host "`n  Проверка docker CLI..." -ForegroundColor Gray
if (Get-Command docker -ErrorAction SilentlyContinue) {
    # Без TLS
    try {
        $result = docker -H tcp://localhost:2375 ps --format "{{.Names}}" 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  ✓ Docker (без TLS): подключено" -ForegroundColor Green
        } else {
            Write-Host "  ⚠️  Docker (без TLS): ошибка" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "  ✗ Docker (без TLS): недоступен" -ForegroundColor Red
    }
    
    # С TLS
    try {
        $env:DOCKER_HOST = "tcp://localhost:2376"
        $env:DOCKER_TLS_VERIFY = "1"
        $env:DOCKER_CERT_PATH = (Resolve-Path $CERT_DIR).Path
        $result = docker ps --format "{{.Names}}" 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  ✓ Docker (с TLS): подключено" -ForegroundColor Green
        } else {
            Write-Host "  ⚠️  Docker (с TLS): ошибка - $result" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "  ✗ Docker (с TLS): недоступен" -ForegroundColor Red
    } finally {
        Remove-Item Env:\DOCKER_HOST -ErrorAction SilentlyContinue
        Remove-Item Env:\DOCKER_TLS_VERIFY -ErrorAction SilentlyContinue
        Remove-Item Env:\DOCKER_CERT_PATH -ErrorAction SilentlyContinue
    }
} else {
    Write-Host "  ⚠️  Docker CLI не найден" -ForegroundColor Yellow
}

# [5/5] Проверка HTTPS (frontend)
Write-Host "`n[5/5] Проверка HTTPS (frontend)..." -ForegroundColor Yellow

try {
    $response = Invoke-WebRequest -Uri "https://localhost" -UseBasicParsing -SkipCertificateCheck -TimeoutSec 5
    if ($response.StatusCode -eq 200) {
        Write-Host "  ✓ HTTPS доступен (статус: $($response.StatusCode))" -ForegroundColor Green
    }
} catch {
    Write-Host "  ✗ HTTPS недоступен" -ForegroundColor Red
}

# Итог
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Проверка завершена!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
