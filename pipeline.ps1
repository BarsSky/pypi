# =============================================================================
# PyPI Mirror Sync & Index Pipeline (PowerShell)
# Автоматизированный конвейер для Windows
# =============================================================================

$ErrorActionPreference = "Stop"

# Цвета для вывода
function Write-Log {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $Message" -ForegroundColor Blue
}

function Write-Success {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] ✅ $Message" -ForegroundColor Green
}

function Write-Warning-Custom {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] ⚠️  $Message" -ForegroundColor Yellow
}

function Write-Error-Custom {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] ❌ $Message" -ForegroundColor Red
}

# Конфигурация
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# Переменные окружения
$env:HOURS_WINDOW = $env:HOURS_WINDOW ?? "24"
$env:DEBUG_MODE = $env:DEBUG_MODE ?? "false"
$env:USE_LOG_PARSER = $env:USE_LOG_PARSER ?? "true"
$env:USE_INDEX_FILES = $env:USE_INDEX_FILES ?? "true"
$env:ARCHIVE_SIMPLE_API = $env:ARCHIVE_SIMPLE_API ?? "true"
$env:LAST_SESSION_ONLY = $env:LAST_SESSION_ONLY ?? "true"
$env:FULL_REINDEX = $env:FULL_REINDEX ?? "false"

# =============================================================================
# Этап 1: Проверка окружения
# =============================================================================
function Check-Environment {
    Write-Log "🔍 Проверка окружения..."
    
    # Проверка Docker
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Write-Error-Custom "Docker не найден. Установите Docker Desktop."
        exit 1
    }
    
    # Проверка Docker Compose
    if (-not (Get-Command "docker compose" -ErrorAction SilentlyContinue)) {
        Write-Error-Custom "Docker Compose не найден."
        exit 1
    }
    
    # Проверка директорий
    if (-not (Test-Path "bandersnatch")) {
        Write-Error-Custom "Директория bandersnatch/ не найдена"
        exit 1
    }
    
    if (-not (Test-Path "packages")) {
        Write-Warning-Custom "Директория packages/ не найдена, будет создана"
        New-Item -ItemType Directory -Path "packages" -Force | Out-Null
    }
    
    if (-not (Test-Path "logs")) {
        Write-Warning-Custom "Директория logs/ не найдена, будет создана"
        New-Item -ItemType Directory -Path "logs" -Force | Out-Null
    }
    
    if (-not (Test-Path "patches")) {
        Write-Warning-Custom "Директория patches/ не найдена, будет создана"
        New-Item -ItemType Directory -Path "patches" -Force | Out-Null
    }
    
    Write-Success "Окружение проверено"
}

# =============================================================================
# Этап 2: Синхронизация зеркала
# =============================================================================
function Sync-Mirror {
    Write-Log "📥 Синхронизация с PyPI..."
    
    if (-not (Test-Path "bandersnatch/bandersnatch.conf")) {
        Write-Error-Custom "Конфигурация bandersnatch.conf не найдена"
        exit 1
    }
    
    # Запуск bandersnatch
    docker compose run --rm bandersnatch `
        bandersnatch -c /conf/bandersnatch.conf mirror
    
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Синхронизация завершена"
    } else {
        Write-Error-Custom "Ошибка синхронизации"
        exit 1
    }
}

# =============================================================================
# Этап 3: Индексация
# =============================================================================
function Run-Indexing {
    if ($env:FULL_REINDEX -eq "true") {
        Write-Log "🔄 Запуск полного переиндексирования..."
        Run-FullReindex
    } else {
        Write-Log "📦 Запуск инкрементальной индексации..."
        Run-IncrementalIndex
    }
}

function Run-IncrementalIndex {
    Set-Location patch
    
    docker compose -f docker-compose-patch.yaml up --build
    
    $result = $LASTEXITCODE
    Set-Location ..
    
    if ($result -eq 0) {
        Write-Success "Инкрементальная индексация завершена"
    } else {
        Write-Error-Custom "Ошибка индексации"
        exit 1
    }
}

function Run-FullReindex {
    Set-Location patch
    
    docker compose -f docker-compose-patch.yaml run --rm python_req `
        python reindex.py
    
    $result = $LASTEXITCODE
    Set-Location ..
    
    if ($result -eq 0) {
        Write-Success "Полное переиндексирование завершено"
    } else {
        Write-Error-Custom "Ошибка переиндексирования"
        exit 1
    }
}

# =============================================================================
# Этап 4: Проверка целостности
# =============================================================================
function Verify-Integrity {
    Write-Log "🔍 Проверка целостности индексов..."
    
    Set-Location patch
    
    docker compose -f docker-compose-patch.yaml run --rm python_req `
        python integrity_check.py
    
    $result = $LASTEXITCODE
    Set-Location ..
    
    if ($result -eq 0) {
        Write-Success "Целостность подтверждена"
    } else {
        Write-Warning-Custom "Обнаружены несоответствия в индексах"
    }
}

# =============================================================================
# Этап 5: Генерация отчёта
# =============================================================================
function Generate-Report {
    Write-Log "📊 Генерация отчёта..."
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $reportFile = "patches/pipeline_report_$timestamp.txt"
    
    $report = @"
=============================================================
  Отчёт о выполнении конвейера PyPI Mirror
=============================================================

Дата выполнения: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
Режим: $(if ($env:FULL_REINDEX -eq "true") { "Полное переиндексирование" } else { "Инкрементальное обновление" })

-------------------------------------------------------------
  Статистика зеркала
-------------------------------------------------------------
"@
    
    if (Test-Path "packages/web/simple") {
        $simpleCount = (Get-ChildItem "packages/web/simple" -Directory).Count
        $report += "`nПакетов в Simple API: $simpleCount"
    }
    
    if (Test-Path "packages/web/packages") {
        $fileCount = (Get-ChildItem "packages/web/packages" -Recurse -File).Count
        $report += "`nФайлов в хранилище: $fileCount"
    }
    
    $report += @"

-------------------------------------------------------------
  Последние патчи
-------------------------------------------------------------
"@
    
    if (Test-Path "patches") {
        $patches = Get-ChildItem "patches/*.tar.gz" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 5
        if ($patches) {
            foreach ($patch in $patches) {
                $sizeMB = [math]::Round($patch.Length / 1MB, 2)
                $report += "`n  $($patch.Name) - $($sizeMB) MB"
            }
        } else {
            $report += "`nПатчи не найдены"
        }
    }
    
    $report += @"

-------------------------------------------------------------
  Статус состояния
-------------------------------------------------------------
"@
    
    if (Test-Path "patches/state.json") {
        $report += "`nФайл состояния: patches/state.json"
        try {
            $state = Get-Content "patches/state.json" -Raw | ConvertFrom-Json
            $report += "`nОбработано строк лога: $($state.processed_log_lines)"
            $report += "`nПоследний запуск: $($state.last_run)"
        } catch {
            $report += "`n(не удалось прочитать state.json)"
        }
    } else {
        $report += "`nФайл состояния не найден"
    }
    
    $report += @"

=============================================================
  Конец отчёта
=============================================================
"@
    
    $report | Out-File -FilePath $reportFile -Encoding utf8
    Write-Success "Отчёт сохранён: $reportFile"
}

# =============================================================================
# Этап 6: Очистка
# =============================================================================
function Invoke-Cleanup {
    if ($env:CLEANUP_OLD_PATCHES -eq "true") {
        Write-Log "🧹 Очистка старых патчей..."
        
        $cutoffDate = (Get-Date).AddDays(-7)
        
        Get-ChildItem "patches/*.tar.gz" -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -lt $cutoffDate } |
            Remove-Item -Force
        
        Get-ChildItem "patches/*_manifest.json" -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -lt $cutoffDate } |
            Remove-Item -Force
        
        Get-ChildItem "patches/*_requirements.txt" -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -lt $cutoffDate } |
            Remove-Item -Force
        
        Get-ChildItem "patches/*_details.csv" -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -lt $cutoffDate } |
            Remove-Item -Force
        
        Write-Success "Очистка завершена"
    }
}

# =============================================================================
# Основная функция
# =============================================================================
function Main {
    Write-Host "============================================================="
    Write-Host "  PyPI Mirror Sync & Index Pipeline (PowerShell)"
    Write-Host "============================================================="
    Write-Host ""
    
    # Парсинг аргументов
    $argsList = $args
    foreach ($arg in $argsList) {
        switch ($arg) {
            "--full-reindex" { $env:FULL_REINDEX = "true" }
            "--sync-only" { $env:SYNC_ONLY = "true" }
            "--index-only" { $env:INDEX_ONLY = "true" }
            "--cleanup" { $env:CLEANUP_OLD_PATCHES = "true" }
            "--help" { 
                Write-Host @"
Использование: .\pipeline.ps1 [опции]

Опции:
  --full-reindex    Запустить полное переиндексирование
  --sync-only       Только синхронизация зеркала
  --index-only      Только индексация (без синхронизации)
  --cleanup         Очистить старые патчи
  --help            Показать эту справку
"@
                exit 0
            }
            default {
                Write-Error-Custom "Неизвестная опция: $arg"
                exit 1
            }
        }
    }
    
    # Выполнение этапов
    Check-Environment
    
    if ($env:INDEX_ONLY -ne "true") {
        Sync-Mirror
    }
    
    if ($env:SYNC_ONLY -ne "true") {
        Run-Indexing
        Verify-Integrity
    }
    
    Generate-Report
    Invoke-Cleanup
    
    Write-Host ""
    Write-Success "🎉 Конвейер завершён успешно!"
    Write-Host ""
}

# Запуск
Main @args
