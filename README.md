# RAU Parser с Telegram Bot

Telegram-бот для автоматического парсинга налоговых долгов компаний с rau.nalog.gov.ru.

## Требования

- Python 3.11+
- Telegram Bot Token

## Установка и запуск

### 1. Клонирование репозитория

```bash
git clone <repo-url>
cd Parsfolder
```

### 2. Настройка окружения

```bash
# Создать .env файл
cp .env.example .env
```

Отредактируйте `.env` и укажите:
- `BOT_TOKEN` — токен Telegram бота (обязательно)
- `BOT_PASSWORD` — пароль для доступа к боту (обязательно)
- `ALLOWED_USERS` — список разрешенных user_id через запятую (опционально, если пусто — доступ открыт для всех)

### 3. Установка зависимостей

```bash
make install
```

### 4. Запуск бота

```bash
make run
```

## Команды Makefile

```bash
make help      # Показать справку по командам
make install   # Установить зависимости и создать venv
make run       # Запустить бота
make test      # Запустить тесты
make clean     # Очистить временные файлы и кэш
```

## Структура проекта

```
Parsfolder/
├── bot/              # Telegram-бот
├── storage/          # Работа с БД
├── parse_*.py        # Парсеры (шаги выполнения)
├── requirements.txt  # Python зависимости
├── Makefile         # Команды
└── .env             # Конфигурация (создать из .env.example)
```

## Результаты работы

- **Excel-файлы**: `outputs/`
- **Логи**: `logs/`
- **База данных**: `bot_state.db`

## Технический стек

- Python 3.11+
- aiogram 3.x
- APScheduler
- SQLite + aiosqlite
- Pydantic Settings
- loguru
