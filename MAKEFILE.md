# 📋 Makefile - Краткая справка

## 🎯 5 основных команд

### 1. `make help` 
Показать все доступные команды с описанием.

```bash
make help
```

**Вывод:**
```
Доступные команды:
  help       Показать справку по командам
  install    Установить зависимости и создать venv
  run        Запустить бота
  test       Запустить тесты
  clean      Очистить временные файлы и кэш
```

---

### 2. `make install`
Создать виртуальное окружение и установить все зависимости (включая dev).

```bash
make install
```

**Что происходит:**
- ✅ Создаёт виртуальное окружение `venv/`
- ✅ Обновляет pip
- ✅ Устанавливает зависимости из `requirements.txt`
- ✅ Устанавливает dev зависимости из `tests/requirements.txt`

**После завершения:**
```
✅ Готово! Для активации: source venv/bin/activate
```

---

### 3. `make run`
Запустить Telegram бота.

```bash
make run
```

**Предварительные условия:**
- ✅ Виртуальное окружение создано (`make install`)
- ✅ Файл `.env` с конфигурацией (копируем из `.env.example`)

**Если venv не найден:**
```
❌ Виртуальное окружение не найдено. Выполните: make install
```

**Если .env не найден:**
```
⚠️  Предупреждение: файл .env не найден
```

---

### 4. `make test`
Запустить все тесты с подробным выводом.

```bash
make test
```

**Что запускается:**
- ✅ Все тесты в директории `tests/`
- ✅ Режим: вербоз (`-v` флаг)

**Фильтрация тестов (вручную):**
```bash
# Только тесты сервисов
source venv/bin/activate
pytest tests/ -k "test_services" -v

# Только тесты handlers
pytest tests/ -k "test_handlers" -v

# Тесты с покрытием
pytest tests/ --cov=bot --cov=storage --cov-report=html
```

---

### 5. `make clean`
Очистить временные файлы и кэш.

```bash
make clean
```

**Что удаляется:**
- 🗑️ `__pycache__/` директории
- 🗑️ `.pyc` файлы
- 🗑️ `.pyo` файлы
- 🗑️ `.egg-info/` директории
- 🗑️ `.pytest_cache/` директория
- 🗑️ `htmlcov/` директория (отчёты покрытия)
- 🗑️ `.mypy_cache/` директория

**⚠️ Важно:**
- Не удаляет venv (чтобы удалить: `rm -rf venv`)
- Не удаляет логи и результаты работы
- Не удаляет файлы проекта

---

## 🔄 Типичные сценарии

### Сценарий 1: Первая установка проекта

```bash
# 1. Клонируем репо
git clone <repo-url>
cd Parsfolder

# 2. Копируем конфиг
cp .env.example .env
# Редактируем .env с реальными значениями

# 3. Устанавливаем зависимости
make install

# 4. Активируем окружение
source venv/bin/activate

# 5. Запускаем бота
make run
```

---

### Сценарий 2: Разработка и тестирование

```bash
# Активируем окружение
source venv/bin/activate

# Запускаем тесты
make test

# Очищаем кэш перед commit
make clean

# Запускаем бота
make run
```

---

### Сценарий 3: Переустановка проекта

```bash
# Полная очистка и переустановка
rm -rf venv
make install
make run
```

---

## 📊 Что было убрано и почему

| Команда | Была | Причина удаления |
|---------|------|-------------------|
| `venv` | ✅ | Объединена в `install` |
| `activate` | ✅ | Info выводится в `install` |
| `install-dev` | ✅ | Объединена в `install` |
| `lint` | ✅ | Используй: `ruff check bot/` |
| `format` | ✅ | Используй: `black bot/` или `ruff format bot/` |
| `test-verbose` | ✅ | `make test` уже verbose |
| `test-coverage` | ✅ | Используй: `pytest tests/ --cov=bot --cov-report=html` |
| `test-services` | ✅ | Используй: `pytest tests/ -k "test_services" -v` |
| `test-handlers` | ✅ | Используй: `pytest tests/ -k "test_handlers" -v` |
| `test-pipeline` | ✅ | Используй: `pytest tests/test_pipeline_handlers.py -v` |
| `test-status` | ✅ | Используй: `pytest tests/test_status_handlers.py -v` |
| `test-download` | ✅ | Используй: `pytest tests/test_download_handlers.py -v` |
| `test-fast` | ✅ | Используй: `pytest tests/ -m "not integration" -v` |
| `setup` | ✅ | Используй: `make install` |
| `check` | ✅ | Используй: `make test` |
| `clean-all` | ✅ | Используй: `rm -rf venv && make clean` |
| `clean-outputs` | ✅ | Используй: `rm -rf outputs/*.xlsx` |
| `clean-logs` | ✅ | Используй: `rm -rf logs/*.log` |

---

## ✨ Преимущества нового Makefile

✅ **Минималистичный** — только 5 самых необходимых команд  
✅ **Быстро загружается** — меньше кода = быстрее парсится  
✅ **Легко запомнить** — `install`, `run`, `test`, `clean`  
✅ **Гибкий** — можно использовать pytest напрямую для сложных фильтраций  
✅ **Чистый** — нет дублирующихся команд  

---

## 🚀 Дополнительные команды pytest

Если нужна более сложная фильтрация, используй pytest напрямую:

```bash
source venv/bin/activate

# Запустить конкретный тест
pytest tests/test_services.py::TestMyService::test_method -v

# Запустить тесты по маске
pytest tests/ -k "scheduler" -v

# Запустить с покрытием
pytest tests/ --cov=bot --cov=storage --cov-report=html

# Запустить с подробным выводом
pytest tests/ -vv --tb=short

# Запустить с дебугом (pdb)
pytest tests/ -v --pdb
```

---

## 📝 Версия

- **Версия:** 2.0 (рефакторинг)
- **Дата:** 06.11.2025
- **Статус:** ✅ Минималистичный, Production Ready
