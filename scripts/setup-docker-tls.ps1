# PowerShell скрипт автоматической настройки Docker Daemon для TLS на Windows
# Запуск от имени администратора: .\scripts\setup-docker-tls.ps1

param(
    [switch]$Uninstall,  # Режим удаления настройки
    [switch]$Help        # Показать справку
)

$HelpText = @"
Настройка Docker Daemon для TLS подключения на Windows

Использование:
  .\scripts\setup-docker-tls.ps1              # Настройка TLS
  .\scripts\setup-docker-tls.ps1 -Uninstall   # Удаление настройки
  .\scripts\setup-docker-tls.ps1 -Help        # Показать эту справку

Требования:
  - Запуск от имени администратора
  - Docker Desktop для Windows
  - Сертификаты в certs/docker-tls-files/

После настройки:
  - Docker daemon слушает tcp://0.0.0.0:2376 (TLS)
  - Сохраняется unix socket tcp://0.0.0.0:2375 (без TLS)
  - Требуется перезапуск Docker Desktop
"@

if ($Help) {
    Write-Host $HelpText
    exit 0
}

# Проверка прав администратора
if (-NOT ([Security.Principal.WindowsPrincipal] `
    [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole] "Administrator")) {
    Write-Host "❌ Требуется запуск от имени администратора!" -ForegroundColor Red
    Write-Host "Запустите PowerShell как администратор и повт��рите попытку."
    exit 1
}

Write-Host "=== Docker TLS Setup for Windows ===" -ForegroundColor Cyan

# Пути
$CERT_DIR = "certs\docker-tls-files"
$DOCKER_CONFIG_DIR = "C:\ProgramData\docker\config"
$DOCKER_TLS_DIR = "C:\ProgramData\docker\tls"

# Проверка существования сертификатов
Write-Host "`n[1/5] Проверка сертификатов..." -ForegroundColor Yellow
if (-not (Test-Path "$CERT_DIR\server-cert.pem")) {
    Write-Host "❌ Серверный сертификат не найден: $CERT_DIR\server-cert.pem" -ForegroundColor Red
    Write-Host "Запустите сначала генерацию сертификатов:" -ForegroundColor Yellow
    Write-Host "  docker compose --profile tls run --rm certgen"
    exit 1
}
Write-Host "✓ Сертификаты найдены" -ForegroundColor Green

# Режим удаления
if ($Uninstall) {
    Write-Host "`n[Режим удаления] Удаление настройки TLS..." -ForegroundColor Yellow
    
    # Восстановление daemon.json
    $daemonJsonPath = "C:\ProgramData\docker\config\daemon.json"
    if (Test-Path $daemonJsonPath) {
        $daemonJson = Get-Content $daemonJsonPath -Raw | ConvertFrom-Json
        $daemonJson.PSObject.Properties.Remove('hosts')
        $daemonJson.PSObject.Properties.Remove('tls')
        $daemonJson.PSObject.Properties.Remove('tlscacert')
        $daemonJson.PSObject.Properties.Remove('tlscert')
        $daemonJson.PSObject.Properties.Remove('tlskey')
        $daemonJson.PSObject.Properties.Remove('tlsverify')
        $daemonJson | ConvertTo-Json -Depth 10 | Set-Content $daemonJsonPath -Force
        Write-Host "✓ daemon.json восстановлен" -ForegroundColor Green
    }
    
    # Удаление TLS директории
    if (Test-Path $DOCKER_TLS_DIR) {
        Remove-Item -Path $DOCKER_TLS_DIR -Recurse -Force
        Write-Host "✓ TLS директория удалена" -ForegroundColor Green
    }
    
    Write-Host "`n✅ Настройка TLS удалена!" -ForegroundColor Green
    Write-Host "Перезапустите Docker Desktop для применения изменений." -ForegroundColor Yellow
    exit 0
}

# Создание директорий
Write-Host "`n[2/5] Создание директорий..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path $DOCKER_CONFIG_DIR -Force | Out-Null
New-Item -ItemType Directory -Path $DOCKER_TLS_DIR -Force | Out-Null
Write-Host "✓ Директории созданы" -ForegroundColor Green

# Копирование сертификатов
Write-Host "`n[3/5] Копирование сертификатов..." -ForegroundColor Yellow
Copy-Item "$CERT_DIR\ca.pem" "$DOCKER_TLS_DIR\ca.pem" -Force
Copy-Item "$CERT_DIR\server-cert.pem" "$DOCKER_TLS_DIR\cert.pem" -Force
Copy-Item "$CERT_DIR\server-key.pem" "$DOCKER_TLS_DIR\key.pem" -Force

# Установка прав (на Windows это менее критично, но всё же)
# Подавляем вывод ошибок icacls (могут быть проблемы с SID на некоторых системах)
try {
    icacls "$DOCKER_TLS_DIR\key.pem" /inheritance:r /grant:r "Administrators:(R)" /grant:r "SYSTEM:(R)" 2>$null | Out-Null
    icacls "$DOCKER_TLS_DIR\cert.pem" /inheritance:r /grant:r "Administrators:(R)" /grant:r "SYSTEM:(R)" 2>$null | Out-Null
    icacls "$DOCKER_TLS_DIR\ca.pem" /inheritance:r /grant:r "Administrators:(R)" /grant:r "SYSTEM:(R)" 2>$null | Out-Null
} catch {
    # Игнорируем ошибки icacls - это не критично для работы
}

Write-Host "✓ Сертификаты скопированы в $DOCKER_TLS_DIR" -ForegroundColor Green

# Создание/обновление daemon.json
Write-Host "`n[4/5] Настройка daemon.json..." -ForegroundColor Yellow

$daemonJsonPath = "$DOCKER_CONFIG_DIR\daemon.json"
$daemonJson = @{}

if (Test-Path $daemonJsonPath) {
    try {
        $daemonJson = Get-Content $daemonJsonPath -Raw | ConvertFrom-Json
    } catch {
        Write-Host "⚠️  daemon.json повреждён, создаём новый" -ForegroundColor Yellow
        $daemonJson = @{}
    }
}

# Настройка TLS
$daemonJson.hosts = @("tcp://0.0.0.0:2376", "npipe://")
$daemonJson.tls = $true
$daemonJson.tlsverify = $true
$daemonJson.tlscacert = "$DOCKER_TLS_DIR\ca.pem"
$daemonJson.tlscert = "$DOCKER_TLS_DIR\cert.pem"
$daemonJson.tlskey = "$DOCKER_TLS_DIR\key.pem"

# Сохранение
$daemonJson | ConvertTo-Json -Depth 10 | Set-Content $daemonJsonPath -Force
Write-Host "✓ daemon.json настроен" -ForegroundColor Green
Write-Host "  Файл: $daemonJsonPath" -ForegroundColor Gray

# Проверка firewall
Write-Host "`n[5/5] Настройка брандмауэра..." -ForegroundColor Yellow

# Удаление старого правила если существует
Remove-NetFirewallRule -DisplayName "Docker TLS" -ErrorAction SilentlyContinue

# Создание правила для порта 2376
New-NetFirewallRule -DisplayName "Docker TLS" -Direction Inbound -Protocol TCP -LocalPort 2376 -Action Allow -Profile Private,Domain | Out-Null
Write-Host "✓ Брандмауэр настроен (порт 2376)" -ForegroundColor Green

# Итоговое сообщение
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "✅ Настройка Docker TLS завершена!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Следующие шаги:" -ForegroundColor Yellow
Write-Host "1. Перезапустите Docker Desktop" -ForegroundColor White
Write-Host "2. Проверьте подключение:" -ForegroundColor White
Write-Host "   docker -H tcp://localhost:2376 --tlsverify ps" -ForegroundColor Gray
Write-Host ""
Write-Host "Для отключения TLS запустите:" -ForegroundColor Yellow
Write-Host "   .\scripts\setup-docker-tls.ps1 -Uninstall" -ForegroundColor Gray
Write-Host ""

# Предложение перезапуска Docker
$restart = Read-Host "Перезапустить Docker Desktop сейчас? (y/n)"
if ($restart -eq 'y' -or $restart -eq 'Y') {
    Write-Host "Остановка Docker Desktop..." -ForegroundColor Yellow
    Stop-Process -Name "Docker Desktop" -Force -ErrorAction SilentlyContinue
    Stop-Process -Name "com.docker.backend" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
    
    Write-Host "Запуск Docker Desktop..." -ForegroundColor Yellow
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    Write-Host "✓ Docker Desktop перезапускается" -ForegroundColor Green
    
    Write-Host "`nДождитесь полного запуска Docker Desktop (1-2 минуты)" -ForegroundColor Yellow
}
