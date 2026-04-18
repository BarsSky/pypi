# PowerShell скрипт для восстановления Docker Desktop после неудачной настройки TLS
# Запуск от имени администратора: .\scripts\restore-docker.ps1

# Проверка прав администратора
if (-NOT ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")) {
    Write-Host "Требуется запуск от имени администратора!" -ForegroundColor Red
    Write-Host "Нажмите правой кнопкой на PowerShell и выберите 'Запуск от имени администратора'" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Нажмите любую клавишу для выхода..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

Write-Host "=== Docker Desktop Recovery ===" -ForegroundColor Cyan

# Остановка Docker процессов
Write-Host "`nОстановка Docker Desktop..." -ForegroundColor Yellow
Get-Process -Name "Docker*" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 5

# Восстановление daemon.json
Write-Host "`nВосстановление daemon.json..." -ForegroundColor Yellow
$daemonJsonPath = "C:\ProgramData\docker\config\daemon.json"
$daemonJson = @{
    hosts = @("npipe://")
}

try {
    $daemonJson | ConvertTo-Json -Depth 10 | Set-Content $daemonJsonPath -Force
    Write-Host "✓ daemon.json восстановлен (без TLS)" -ForegroundColor Green
} catch {
    Write-Host "Ошибка при записи daemon.json: $_" -ForegroundColor Red
}

# Удаление TLS директории (опционально)
$DOCKER_TLS_DIR = "C:\ProgramData\docker\tls"
if (Test-Path $DOCKER_TLS_DIR) {
    Write-Host "`nУдаление TLS директории..." -ForegroundColor Yellow
    try {
        Remove-Item -Path $DOCKER_TLS_DIR -Recurse -Force
        Write-Host "✓ TLS директория удалена" -ForegroundColor Green
    } catch {
        Write-Host "Ошибка при удалении TLS директории: $_" -ForegroundColor Yellow
    }
}

# Запуск Docker Desktop
Write-Host "`nЗапуск Docker Desktop..." -ForegroundColor Yellow
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Docker Desktop ��апускается" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Дождитесь полного запуска (1-2 минуты) и проверьте:" -ForegroundColor Yellow
Write-Host "  docker ps" -ForegroundColor Gray
Write-Host ""
Write-Host "После успешного запуска можно повторить настройку TLS:" -ForegroundColor Yellow
Write-Host "  .\scripts\setup-docker-tls.ps1" -ForegroundColor Gray
Write-Host ""

Write-Host "Ожидание запуска Docker (30 секунд)..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

Write-Host "`nПроверка подключения..." -ForegroundColor Cyan
try {
    $result = docker ps 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Docker Desktop успешно запущен!" -ForegroundColor Green
    } else {
        Write-Host "⚠️  Docker ещё запускается, подождите ещё немного" -ForegroundColor Yellow
    }
} catch {
    Write-Host "Docker ещё недоступен, подождите..." -ForegroundColor Yellow
}
