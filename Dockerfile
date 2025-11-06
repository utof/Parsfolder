# Multi-stage build для оптимизации размера образа
FROM python:3.12-slim as builder

WORKDIR /build

# Установим зависимости для сборки
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Копируем файлы зависимостей
COPY pyproject.toml uv.lock* ./

# Используем uv для установки зависимостей (более быстро)
RUN pip install --no-cache-dir uv && \
    uv pip install --system -r <(uv pip compile pyproject.toml 2>/dev/null || echo "requests") || true

# === Основной stage ===
FROM python:3.12-slim

WORKDIR /app

# Установим рабочие зависимости для Selenium и Playwright
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    chromium-driver \
    firefox-esr \
    firefox-geckodriver \
    fonts-liberation \
    libappindicator3-1 \
    libasound2 \
    libatk1.0-0 \
    libcups2 \
    libxss1 \
    xdg-utils \
    ca-certificates \
    curl \
    git \
    wget \
    xvfb \
    x11-utils \
    dbus \
    libdbus-1-3 \
    && rm -rf /var/lib/apt/lists/*

# Копируем установленные пакеты из builder stage
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Копируем исходный код
COPY . .

# Создаем необходимые директории
RUN mkdir -p logs outputs storage

# Установим Python зависимости (включая пatchright и playwright)
RUN pip install --no-cache-dir -r requirements.txt && \
    python -m patchright install --with-deps

# Переменные окружения для Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/usr/local/bin:$PATH" \
    TZ=UTC

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Запуск бота
CMD ["python", "-m", "bot.main"]

