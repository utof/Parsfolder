.PHONY: help install install-dev run test test-verbose test-coverage test-services test-handlers clean lint format check venv activate

# Переменные
PYTHON := python3
VENV := venv
VENV_BIN := $(VENV)/bin
PIP := $(VENV_BIN)/pip
PYTEST := $(VENV_BIN)/pytest
PYTHON_VENV := $(VENV_BIN)/python
BOT_MODULE := bot.main

# Цвета для вывода
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

help: ## Показать справку по командам
	@echo "$(GREEN)Доступные команды:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-20s$(NC) %s\n", $$1, $$2}'

venv: ## Создать виртуальное окружение
	@echo "$(GREEN)Создание виртуального окружения...$(NC)"
	$(PYTHON) -m venv $(VENV)
	@echo "$(GREEN)Виртуальное окружение создано$(NC)"

install: venv ## Установить зависимости проекта
	@echo "$(GREEN)Установка зависимостей...$(NC)"
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	@echo "$(GREEN)Зависимости установлены$(NC)"

install-dev: install ## Установить зависимости для разработки (включая тесты)
	@echo "$(GREEN)Установка зависимостей для разработки...$(NC)"
	$(PIP) install -r tests/requirements.txt
	@echo "$(GREEN)Зависимости для разработки установлены$(NC)"

activate: ## Показать команду для активации виртуального окружения
	@echo "$(GREEN)Для активации виртуального окружения выполните:$(NC)"
	@echo "  source $(VENV_BIN)/activate"

run: ## Запустить бота
	@echo "$(GREEN)Запуск бота...$(NC)"
	@if [ ! -d "$(VENV)" ]; then \
		echo "$(RED)Виртуальное окружение не найдено. Выполните: make install$(NC)"; \
		exit 1; \
	fi
	@if [ ! -f ".env" ]; then \
		echo "$(YELLOW)Предупреждение: файл .env не найден$(NC)"; \
	fi
	$(PYTHON_VENV) -m $(BOT_MODULE)

run-check: ## Проверить готовность к запуску бота
	@echo "$(GREEN)Проверка готовности...$(NC)"
	$(PYTHON_VENV) check_ready.py

test: ## Запустить все тесты
	@echo "$(GREEN)Запуск всех тестов...$(NC)"
	@if [ ! -d "$(VENV)" ]; then \
		echo "$(RED)Виртуальное окружение не найдено. Выполните: make install-dev$(NC)"; \
		exit 1; \
	fi
	$(PYTEST) tests/ -v

test-verbose: ## Запустить тесты с подробным выводом
	@echo "$(GREEN)Запуск тестов с подробным выводом...$(NC)"
	$(PYTEST) tests/ -vv --tb=short

test-coverage: ## Запустить тесты с покрытием кода
	@echo "$(GREEN)Запуск тестов с покрытием кода...$(NC)"
	$(PYTEST) tests/ --cov=bot --cov=storage --cov-report=term-missing --cov-report=html
	@echo "$(GREEN)Отчет о покрытии сохранен в htmlcov/index.html$(NC)"

test-services: ## Запустить только тесты сервисов
	@echo "$(GREEN)Запуск тестов сервисов...$(NC)"
	$(PYTEST) tests/test_services.py -v

test-handlers: ## Запустить только тесты handlers
	@echo "$(GREEN)Запуск тестов handlers...$(NC)"
	$(PYTEST) tests/test_*_handlers.py -v

test-pipeline: ## Запустить тесты пайплайна
	@echo "$(GREEN)Запуск тестов пайплайна...$(NC)"
	$(PYTEST) tests/test_pipeline_handlers.py -v

test-status: ## Запустить тесты статуса
	@echo "$(GREEN)Запуск тестов статуса...$(NC)"
	$(PYTEST) tests/test_status_handlers.py -v

test-download: ## Запустить тесты скачивания
	@echo "$(GREEN)Запуск тестов скачивания...$(NC)"
	$(PYTEST) tests/test_download_handlers.py -v

test-fast: ## Запустить только быстрые тесты (без интеграционных)
	@echo "$(GREEN)Запуск быстрых тестов...$(NC)"
	$(PYTEST) tests/test_services.py -v -m "not integration"

lint: ## Проверить код линтером
	@echo "$(GREEN)Проверка кода линтером...$(NC)"
	@if command -v ruff > /dev/null; then \
		ruff check bot/ storage/ tests/; \
	elif command -v flake8 > /dev/null; then \
		flake8 bot/ storage/ tests/; \
	else \
		echo "$(YELLOW)Линтер не установлен. Установите ruff или flake8$(NC)"; \
	fi

format: ## Форматировать код
	@echo "$(GREEN)Форматирование кода...$(NC)"
	@if command -v black > /dev/null; then \
		black bot/ storage/ tests/; \
	elif command -v ruff > /dev/null; then \
		ruff format bot/ storage/ tests/; \
	else \
		echo "$(YELLOW)Форматтер не установлен. Установите black или ruff$(NC)"; \
	fi

check: run-check test ## Выполнить проверку готовности и тесты

clean: ## Очистить временные файлы и кэш
	@echo "$(GREEN)Очистка временных файлов...$(NC)"
	find . -type d -name "__pycache__" -exec rm -r {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.pyo" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name ".coverage" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -r {} + 2>/dev/null || true
	@echo "$(GREEN)Очистка завершена$(NC)"

clean-all: clean ## Очистить все, включая виртуальное окружение
	@echo "$(GREEN)Удаление виртуального окружения...$(NC)"
	rm -rf $(VENV)
	@echo "$(GREEN)Полная очистка завершена$(NC)"

clean-outputs: ## Очистить директорию outputs
	@echo "$(GREEN)Очистка директории outputs...$(NC)"
	rm -rf outputs/*.xlsx
	@echo "$(GREEN)Директория outputs очищена$(NC)"

clean-logs: ## Очистить логи
	@echo "$(GREEN)Очистка логов...$(NC)"
	rm -rf logs/*.log
	@echo "$(GREEN)Логи очищены$(NC)"

setup: install-dev ## Полная настройка проекта (создание venv и установка зависимостей)
	@echo "$(GREEN)Настройка проекта завершена$(NC)"
	@echo "$(YELLOW)Не забудьте создать файл .env с настройками бота$(NC)"

.DEFAULT_GOAL := help


