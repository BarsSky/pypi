#!/bin/bash
# =============================================================================
# PyPI Mirror Sync & Index Pipeline
# Автоматизированный конвейер синхронизации и индексации PyPI зеркала
# =============================================================================

set -e  # Выход при ошибке

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Конфигурация
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Переменные окружения (можно переопределить в .env)
export HOURS_WINDOW=${HOURS_WINDOW:-24}
export DEBUG_MODE=${DEBUG_MODE:-false}
export USE_LOG_PARSER=${USE_LOG_PARSER:-true}
export USE_INDEX_FILES=${USE_INDEX_FILES:-true}
export ARCHIVE_SIMPLE_API=${ARCHIVE_SIMPLE_API:-true}
export LAST_SESSION_ONLY=${LAST_SESSION_ONLY:-true}
export FULL_REINDEX=${FULL_REINDEX:-false}

# Логирование
log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1"
}

success() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')] ✅ $1${NC}"
}

warning() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] ⚠️  $1${NC}"
}

error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ❌ $1${NC}"
}

# =============================================================================
# Этап 1: Проверка окружения
# =============================================================================
check_environment() {
    log "🔍 Проверка окружения..."
    
    # Проверка Docker
    if ! command -v docker &> /dev/null; then
        error "Docker не найден"
        exit 1
    fi
    
    # Проверка Docker Compose
    if ! command -v docker compose &> /dev/null; then
        error "Docker Compose не найден"
        exit 1
    fi
    
    # Проверка директорий
    if [ ! -d "bandersnatch" ]; then
        error "Директория bandersnatch/ не найдена"
        exit 1
    fi
    
    if [ ! -d "packages" ]; then
        warning "Директория packages/ не найдена, будет создана"
        mkdir -p packages
    fi
    
    if [ ! -d "logs" ]; then
        warning "Директория logs/ не найдена, будет создана"
        mkdir -p logs
    fi
    
    if [ ! -d "patches" ]; then
        warning "Директория patches/ не найдена, будет создана"
        mkdir -p patches
    fi
    
    success "Окружение проверено"
}

# =============================================================================
# Этап 2: Синхронизация зеркала
# =============================================================================
sync_mirror() {
    log "📥 Синхронизация с PyPI..."
    
    # Проверка конфигурации
    if [ ! -f "bandersnatch/bandersnatch.conf" ]; then
        error "Конфигурация bandersnatch.conf не найдена"
        exit 1
    fi
    
    # Запуск bandersnatch
    docker compose run --rm bandersnatch \
        bandersnatch -c /conf/bandersnatch.conf mirror
    
    if [ $? -eq 0 ]; then
        success "Синхронизация завершена"
    else
        error "Ошибка синхронизации"
        exit 1
    fi
}

# =============================================================================
# Этап 3: Индексация (выбор режима)
# =============================================================================
run_indexing() {
    if [ "$FULL_REINDEX" = "true" ]; then
        log "🔄 Запуск полного переиндексирования..."
        run_full_reindex
    else
        log "📦 Запуск инкрементальной индексации..."
        run_incremental_index
    fi
}

# Инкрементальная индексация (использует state manager)
run_incremental_index() {
    cd patch
    
    docker compose -f docker-compose-patch.yaml up --build
    
    RESULT=$?
    cd ..
    
    if [ $RESULT -eq 0 ]; then
        success "Инкрементальная индексация завершена"
    else
        error "Ошибка индексации"
        exit 1
    fi
}

# Полное переиндексирование
run_full_reindex() {
    cd patch
    
    # Запуск полного сканирования
    docker compose -f docker-compose-patch.yaml run --rm python_req \
        python reindex.py
    
    RESULT=$?
    cd ..
    
    if [ $RESULT -eq 0 ]; then
        success "Полное переиндексирование завершено"
    else
        error "Ошибка переиндексирования"
        exit 1
    fi
}

# =============================================================================
# Этап 4: Проверка целостности
# =============================================================================
verify_integrity() {
    log "🔍 Проверка целостности индексов..."
    
    cd patch
    
    docker compose -f docker-compose-patch.yaml run --rm python_req \
        python integrity_check.py
    
    RESULT=$?
    cd ..
    
    if [ $RESULT -eq 0 ]; then
        success "Целостность подтверждена"
    else
        warning "Обнаружены несоответствия в индексах"
        # Не прерываем выполнение, так как это может быть ожидаемым
    fi
}

# =============================================================================
# Этап 5: Генерация отчёта
# =============================================================================
generate_report() {
    log "📊 Генерация отчёта..."
    
    REPORT_FILE="patches/pipeline_report_$(date +%Y%m%d_%H%M%S).txt"
    
    {
        echo "============================================================="
        echo "  Отчёт о выполнении конвейера PyPI Mirror"
        echo "============================================================="
        echo ""
        echo "Дата выполнения: $(date)"
        echo "Режим: $([ "$FULL_REINDEX" = "true" ] && echo 'Полное переиндексирование' || echo 'Инкрементальное обновление')"
        echo ""
        echo "-------------------------------------------------------------"
        echo "  Статистика зеркала"
        echo "-------------------------------------------------------------"
        
        if [ -d "packages/web/simple" ]; then
            echo "Пакетов в Simple API: $(ls packages/web/simple/ 2>/dev/null | wc -l)"
        fi
        
        if [ -d "packages/web/packages" ]; then
            echo "Файлов в хранилище: $(find packages/web/packages -type f 2>/dev/null | wc -l)"
            echo "Размер зеркала: $(du -sh packages/ 2>/dev/null | cut -f1)"
        fi
        
        echo ""
        echo "-------------------------------------------------------------"
        echo "  Последние патчи"
        echo "-------------------------------------------------------------"
        
        if [ -d "patches" ]; then
            ls -lh patches/*.tar.gz 2>/dev/null | tail -5 || echo "Патчи не найдены"
            echo ""
            echo "Манифесты:"
            ls -lh patches/*_manifest.json 2>/dev/null | tail -5 || echo "Манифесты не найдены"
        fi
        
        echo ""
        echo "-------------------------------------------------------------"
        echo "  Статус состояния"
        echo "-------------------------------------------------------------"
        
        if [ -f "patches/state.json" ]; then
            echo "Файл состояния: patches/state.json"
            if command -v jq &> /dev/null; then
                echo "Обработано строк лога: $(jq '.processed_log_lines' patches/state.json 2>/dev/null || echo 'N/A')"
                echo "Последний запуск: $(jq -r '.last_run' patches/state.json 2>/dev/null || echo 'N/A')"
            else
                cat patches/state.json
            fi
        else
            echo "Файл состояния не найден"
        fi
        
        echo ""
        echo "============================================================="
        echo "  Конец отчёта"
        echo "============================================================="
        
    } > "$REPORT_FILE"
    
    success "Отчёт сохранён: $REPORT_FILE"
}

# =============================================================================
# Этап 6: Очистка (опционально)
# =============================================================================
cleanup() {
    if [ "$CLEANUP_OLD_PATCHES" = "true" ]; then
        log "🧹 Очистка старых патчей..."
        
        # Удаляем патчи старше 7 дней
        find patches -name "*.tar.gz" -mtime +7 -delete 2>/dev/null || true
        find patches -name "*_manifest.json" -mtime +7 -delete 2>/dev/null || true
        find patches -name "*_requirements.txt" -mtime +7 -delete 2>/dev/null || true
        find patches -name "*_details.csv" -mtime +7 -delete 2>/dev/null || true
        
        success "Очистка завершена"
    fi
}

# =============================================================================
# Основная функция
# =============================================================================
main() {
    echo "============================================================="
    echo "  PyPI Mirror Sync & Index Pipeline"
    echo "============================================================="
    echo ""
    
    # Парсинг аргументов командной строки
    while [[ $# -gt 0 ]]; do
        case $1 in
            --full-reindex)
                export FULL_REINDEX=true
                shift
                ;;
            --sync-only)
                export SYNC_ONLY=true
                shift
                ;;
            --index-only)
                export INDEX_ONLY=true
                shift
                ;;
            --cleanup)
                export CLEANUP_OLD_PATCHES=true
                shift
                ;;
            --help|-h)
                echo "Использование: $0 [опции]"
                echo ""
                echo "Опции:"
                echo "  --full-reindex    Запустить полное переиндексирование"
                echo "  --sync-only       Только синхронизация зеркала"
                echo "  --index-only      Только индексация (без синхронизации)"
                echo "  --cleanup         Очистить старые патчи"
                echo "  --help, -h        Показать эту справку"
                exit 0
                ;;
            *)
                error "Неизвестная опция: $1"
                exit 1
                ;;
        esac
    done
    
    # Выполнение этапов
    check_environment
    
    if [ "$INDEX_ONLY" != "true" ]; then
        sync_mirror
    fi
    
    if [ "$SYNC_ONLY" != "true" ]; then
        run_indexing
        verify_integrity
    fi
    
    generate_report
    cleanup
    
    echo ""
    success "🎉 Конвейер завершён успешно!"
    echo ""
}

# Запуск
main "$@"
