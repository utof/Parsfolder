# Интеграционные тесты для бота

Этот каталог содержит интеграционные тесты для функционала Telegram-бота.

## Текущий статус тестов

✅ **Тесты сервисов (12 тестов)** - все проходят успешно
- `FileManager` - управление файлами
- `NotificationService` - отправка уведомлений
- `PipelineOrchestrator` - оркестрация пайплайна

⚠️ **Тесты handlers (16 тестов)** - требуют доработки
- Проблема с мокированием объектов aiogram 3.x (frozen objects)
- Требуется использование специальных библиотек для тестирования (например, `aiogram-test`)
- Основная функциональность handlers проверяется через тесты сервисов

## Запуск тестов через Makefile (рекомендуется)

```bash
# Запуск всех тестов
make test

# Запуск только тестов сервисов (работают стабильно)
make test-services

# Запуск тестов с покрытием кода
make test-coverage

# Запуск тестов handlers (требуют доработки)
make test-handlers
```

## Структура тестов

- `conftest.py` - конфигурация pytest и фикстуры
- `test_pipeline_handlers.py` - тесты для handlers управления пайплайном
- `test_status_handlers.py` - тесты для handlers статуса
- `test_download_handlers.py` - тесты для handlers скачивания файлов
- `test_services.py` - тесты для сервисов (FileManager, NotificationService, PipelineOrchestrator)

## Установка зависимостей

```bash
pip install -r tests/requirements.txt
```

Или используя uv:

```bash
uv pip install -r tests/requirements.txt
```

## Запуск тестов через pytest

### Все тесты

```bash
pytest tests/ -v
```

### Конкретный файл тестов

```bash
pytest tests/test_pipeline_handlers.py
```

### Конкретный тест

```bash
pytest tests/test_pipeline_handlers.py::test_start_parsing_handler
```

### С покрытием кода

```bash
pytest --cov=bot --cov=storage --cov-report=html
```

Отчет о покрытии будет создан в `htmlcov/index.html`.

### Только интеграционные тесты

```bash
pytest -m integration
```

## Фикстуры

### Основные фикстуры

- `temp_db` - временная база данных SQLite
- `temp_output_dir` - временная директория для выходных файлов
- `temp_log_dir` - временная директория для логов
- `mock_bot` - мок Telegram бота
- `mock_config` - мок конфигурации
- `file_manager` - экземпляр FileManager
- `notification_service` - экземпляр NotificationService
- `orchestrator` - экземпляр PipelineOrchestrator
- `dispatcher` - настроенный Dispatcher с зарегистрированными handlers
- `sample_user` - тестовый пользователь
- `sample_message` - мок сообщения
- `sample_callback_query` - мок callback query
- `sample_excel_file` - тестовый Excel файл

## Написание новых тестов

### Пример теста handler

```python
@pytest.mark.asyncio
async def test_my_handler(
    dispatcher,
    mock_bot,
    sample_message,
    sample_user,
):
    """Описание теста."""
    sample_message.text = "Текст команды"
    
    await dispatcher.feed_update(
        mock_bot,
        {
            "update_id": 1,
            "message": {
                "message_id": 1,
                "from": sample_user,
                "chat": {"id": sample_user["id"], "type": "private"},
                "date": 1234567890,
                "text": sample_message.text,
            },
        },
    )
    
    assert mock_bot.send_message.called
```

### Пример теста сервиса

```python
@pytest.mark.asyncio
async def test_my_service(
    my_service,
    sample_user,
):
    """Описание теста."""
    result = await my_service.some_method(sample_user["id"])
    assert result is not None
```

## Примечания

- Все тесты используют временные директории и базы данных
- Тесты не требуют реального Telegram бота
- Все внешние зависимости замокированы
- Тесты изолированы друг от друга

