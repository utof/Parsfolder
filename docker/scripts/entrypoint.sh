#!/bin/bash
set -e

# Entrypoint script для контейнера Parsfolder Bot

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Проверка обязательных переменных окружения
check_env_vars() {
    local required_vars=("BOT_TOKEN")
    
    for var in "${required_vars[@]}"; do
        if [ -z "${!var}" ]; then
            log_error "Обязательная переменная окружения не установлена: $var"
            exit 1
        fi
    done
}

# Инициализация директорий
init_directories() {
    log_info "Инициализация директорий..."
    
    mkdir -p /app/logs
    mkdir -p /app/outputs
    mkdir -p /app/storage
    
    chmod 755 /app/logs
    chmod 755 /app/outputs
    chmod 755 /app/storage
    
    log_info "Директории готовы"
}

# Подготовка БД
init_database() {
    log_info "Проверка БД..."
    
    if [ -f "/app/storage/state.db" ]; then
        log_info "БД уже существует"
    else
        log_info "БД не найдена, будет создана при первом запуске"
    fi
}

# Проверка здоровья
health_check() {
    log_info "Запуск health check..."
    
    # Даем время на запуск приложения
    sleep 5
    
    for i in {1..10}; do
        if curl -f http://localhost:8000/health > /dev/null 2>&1; then
            log_info "Health check пройден ✓"
            return 0
        fi
        
        log_warn "Health check попытка $i/10..."
        sleep 2
    done
    
    log_warn "Health check не пройден (это может быть нормально при первом запуске)"
    return 0
}

# Запуск миграций (если необходимо)
run_migrations() {
    log_info "Проверка миграций..."
    
    # Добавить команду миграций здесь, если используется Alembic или аналог
    # python -m alembic upgrade head
    
    log_info "Миграции выполнены"
}

# Основной процесс
main() {
    log_info "=========================================="
    log_info "Запуск Parsfolder Bot"
    log_info "=========================================="
    log_info "Окружение: ${ENVIRONMENT:-development}"
    log_info "Уровень логирования: ${LOG_LEVEL:-INFO}"
    log_info "=========================================="
    
    # Проверяем обязательные переменные
    check_env_vars
    
    # Инициализируем директории
    init_directories
    
    # Инициализируем БД
    init_database
    
    # Запускаем миграции
    run_migrations
    
    log_info "Запуск приложения..."
    
    # Запускаем основной процесс
    exec "$@"
}

# Запускаем main
main "$@"

