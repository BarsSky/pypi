# PowerShell скрипт для перезапуска Docker Desktop после настройки TLS
# Использование: .\scripts\restart-docker.ps1

Write-Host "=== Docker Desktop Restart ===" -ForegroundColor Cyan

# Проверка наличия Docker Desktop
$dockerPath = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
if (-not (Test-Path $dockerPath)) {
    Write-Host "❌ Docker Desktop не найден по пути: $dockerPath" -ForegroundColor Red
    exit 1
}

# Остановка Docker процессов
Write-Host "`nОстановка Docker Desktop..." -ForegroundColor Yellow
$processes = @("Docker Desktop", "com.docker.backend", "com.docker.frontend", "com.docker.proxy", "Docker Desktop Helper")

foreach ($proc in $processes) {
    Get-Process -Name $proc -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}

# Ожидание завершения остановки
Write-Host "Ожидание завершения остановки (10 секунд)..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Проверка что процессы остановлены
$running = Get-Process -Name "Docker Desktop" -ErrorAction SilentlyContinue
if ($running) {
    Write-Host "⚠️  Некоторые процессы всё ещё работают, принудительная остановка..." -ForegroundColor Yellow
    Get-Process -Name "Docker*" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 5
}

# Запуск Docker Desktop
Write-Host "Запуск Docker Desktop..." -ForegroundColor Yellow
Start-Process $dockerPath

Write-Host "`n✓ Docker Desktop запускается" -ForegroundColor Green
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Ожидание полного запуска Docker Desktop" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Docker Desktop обычно запускается 30-60 секунд." -ForegroundColor Yellow
Write-Host "Следите за иконкой Docker в системном трее." -ForegroundColor Yellow
Write-Host ""
Write-Host "После запуска проверьте подключение:" -ForegroundColor Green
Write-Host "  docker ps" -ForegroundColor Gray
Write-Host ""
Write-Host "Или с TLS:" -ForegroundColor Green
Write-Host "  docker -H tcp://localhost:2376 --tlsverify ps" -ForegroundColor Gray
Write-Host ""

# Предложение подождать
$wait = Read-Host "Подождать 30 секунд и проверить подключение? (y/n)"
if ($wait -eq 'y' -or $wait -eq 'Y') {
    Write-Host "`nОжидание 30 секунд..." -ForegroundColor Yellow
    $progress = 0
    while ($progress -lt 30) {
        Start-Sleep -Seconds 1
        $progress++
        Write-Host "`rОжидание: $progress сек..." -NoNewline -ForegroundColor Gray
    }
    Write-Host ""
    
    Write-Host "`nПроверка подключения..." -ForegroundColor Cyan
    
    # Проверка обычного подключения
    Write-Host "`n[1/2] Проверка обычного подключения..." -ForegroundColor Yellow
    try {
        $result = docker ps 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✓ Docker доступен (обычное подключение)" -ForegroundColor Green
        } else {
            Write-Host "⚠️  Docker недоступен (обычное подключение)" -ForegroundColor Yellow
            Write-Host "  Ошибка: $result" -ForegroundColor Gray
        }
    } catch {
        Write-Host "✗ Docker недоступен" -ForegroundColor Red
    }
    
    # Проверка TLS подключения
    Write-Host "`n[2/2] Проверка TLS подключения..." -ForegroundColor Yellow
    $env:DOCKER_HOST = "tcp://localhost:2376"
    $env:DOCKER_TLS_VERIFY = "1"
    $env:DOCKER_CERT_PATH = (Resolve-Path "certs\docker-tls-files").Path
    
    try {
        $result = docker ps 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✓ Docker TLS подключение работает!" -ForegroundColor Green
        } else {
            Write-Host "⚠️  Docker TLS подключение не работает" -ForegroundColor Yellow
            Write-Host "  Ошибка: $result" -ForegroundColor Gray
            Write-Host ""
            Write-Host "Возможные причины:" -ForegroundColor Yellow
            Write-Host "  1. Docker daemon ещё не полностью запустился" -ForegroundColor Gray
            Write-Host "  2. daemon.json содержит ошибки" -ForegroundColor Gray
            Write-Host "  3. Брандмауэр блокирует порт 2376" -ForegroundColor Gray
        }
    } catch {
        Write-Host "✗ Docker TLS подключение не работает" -ForegroundColor Red
    } finally {
        # Очистка переменных окружения
        Remove-Item Env:\DOCKER_HOST -ErrorAction SilentlyContinue
        Remove-Item Env:\DOCKER_TLS_VERIFY -ErrorAction SilentlyContinue
        Remove-Item Env:\DOCKER_CERT_PATH -ErrorAction SilentlyContinue
    }
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Готово!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
