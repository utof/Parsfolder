.PHONY: help install run test clean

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
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-15s$(NC) %s\n", $$1, $$2}'

install: ## Установить зависимости и создать venv
	@echo "$(GREEN)Создание виртуального окружения...$(NC)"
	$(PYTHON) -m venv $(VENV)
	@echo "$(GREEN)Установка зависимостей...$(NC)"
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	$(PIP) install -r tests/requirements.txt
	@echo "$(GREEN)✅ Готово! Для активации: source $(VENV_BIN)/activate$(NC)"

run: ## Запустить бота
	@echo "$(GREEN)Запуск бота...$(NC)"
	@if [ ! -d "$(VENV)" ]; then \
		echo "$(RED)❌ Виртуальное окружение не найдено. Выполните: make install$(NC)"; \
		exit 1; \
	fi
	@if [ ! -f ".env" ]; then \
		echo "$(YELLOW)⚠️  Предупреждение: файл .env не найден$(NC)"; \
	fi
	$(PYTHON_VENV) -m $(BOT_MODULE)

test: ## Запустить тесты
	@echo "$(GREEN)Запуск тестов...$(NC)"
	@if [ ! -d "$(VENV)" ]; then \
		echo "$(RED)❌ Виртуальное окружение не найдено. Выполните: make install$(NC)"; \
		exit 1; \
	fi
	$(PYTEST) tests/ -v

clean: ## Очистить временные файлы и кэш
	@echo "$(GREEN)Очистка временных файлов...$(NC)"
	find . -type d -name "__pycache__" -exec rm -r {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.pyo" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -r {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -r {} + 2>/dev/null || true
	@echo "$(GREEN)✅ Очистка завершена$(NC)"

.DEFAULT_GOAL := help
