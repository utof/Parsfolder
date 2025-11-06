#!/bin/bash
# Скрипт для сборки Docker образов

set -e

# Цвета
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

# Получение аргументов
BUILD_ENV=${1:-production}
TAG=${2:-latest}

log_info "=========================================="
log_info "Docker Build Script"
log_info "=========================================="
log_info "Окружение: $BUILD_ENV"
log_info "Tag: $TAG"
log_info "=========================================="

# Выбор Dockerfile (одинаковый для dev и prod)
DOCKERFILE="Dockerfile"
IMAGE_NAME="parsfolder:$TAG"

if [ "$BUILD_ENV" = "prod" ] || [ "$BUILD_ENV" = "production" ]; then
    log_info "Production образ"
elif [ "$BUILD_ENV" = "dev" ] || [ "$BUILD_ENV" = "development" ]; then
    IMAGE_NAME="parsfolder-dev:$TAG"
    log_info "Development образ"
else
    log_error "Неизвестное окружение: $BUILD_ENV"
    log_info "Используйте: ./build.sh [dev|prod] [tag]"
    exit 1
fi

# Проверка существования Dockerfile
if [ ! -f "$DOCKERFILE" ]; then
    log_error "Dockerfile не найден: $DOCKERFILE"
    exit 1
fi

# Проверка .dockerignore
if [ ! -f ".dockerignore" ]; then
    log_warn ".dockerignore не найден, создаем..."
    cp .gitignore .dockerignore 2>/dev/null || touch .dockerignore
fi

# Сборка образа
log_info "Сборка образа: $IMAGE_NAME"
log_info "Dockerfile: $DOCKERFILE"

docker build \
    --file "$DOCKERFILE" \
    --tag "$IMAGE_NAME" \
    --tag "parsfolder:$BUILD_ENV" \
    --build-arg BUILDKIT_INLINE_CACHE=1 \
    .

if [ $? -eq 0 ]; then
    log_info "✓ Образ успешно собран: $IMAGE_NAME"
    
    # Показываем размер образа
    IMAGE_SIZE=$(docker images "$IMAGE_NAME" --format="{{.Size}}")
    log_info "Размер образа: $IMAGE_SIZE"
    
    # Показываем информацию об образе
    log_info ""
    log_info "Информация об образе:"
    docker images "$IMAGE_NAME"
else
    log_error "✗ Ошибка при сборке образа"
    exit 1
fi

log_info ""
log_info "Следующие шаги:"
if [ "$BUILD_ENV" = "prod" ] || [ "$BUILD_ENV" = "production" ]; then
    log_info "  docker run --rm -it $IMAGE_NAME"
    log_info "  docker-compose up -d"
else
    log_info "  docker-compose -f docker-compose.dev.yml up -d"
fi

log_info ""
log_info "Для отправки на registry:"
log_info "  docker tag $IMAGE_NAME registry.example.com/$IMAGE_NAME"
log_info "  docker push registry.example.com/$IMAGE_NAME"

