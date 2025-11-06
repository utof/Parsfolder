"""Конфигурация и фикстуры для тестов."""

import asyncio
import tempfile
from pathlib import Path
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import BotConfig
from bot.services.file_manager import FileManager
from bot.services.notification_service import NotificationService
from bot.services.pipeline_orchestrator import PipelineOrchestrator
from storage.database import Database


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Создание event loop для тестов."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def temp_db() -> AsyncGenerator[Database, None]:
    """Создание временной базы данных для тестов."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = Path(tmp.name)
    
    async with Database(db_path) as db:
        yield db
    
    # Удаляем временную БД после теста
    if db_path.exists():
        db_path.unlink()


@pytest.fixture
def temp_output_dir() -> Generator[Path, None, None]:
    """Создание временной директории для выходных файлов."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def temp_log_dir() -> Generator[Path, None, None]:
    """Создание временной директории для логов."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def mock_bot() -> MagicMock:
    """Создание мока бота."""
    bot = MagicMock(spec=Bot)
    bot.send_message = AsyncMock(return_value=MagicMock())
    bot.send_document = AsyncMock(return_value=MagicMock())
    bot.answer_document = AsyncMock(return_value=MagicMock())
    bot.session = MagicMock()
    bot.session.close = AsyncMock()
    return bot


@pytest.fixture
def mock_config() -> BotConfig:
    """Создание мока конфигурации."""
    config = BotConfig(
        BOT_TOKEN="test_token",
        ALLOWED_USERS="",
        OUTPUT_DIR=Path("test_outputs"),
        LOG_DIR=Path("test_logs"),
        SQLITE_PATH=Path("test.db"),
        PARSER_BASE_PATH=Path("."),
    )
    return config


@pytest.fixture
def file_manager(temp_output_dir: Path, temp_log_dir: Path) -> FileManager:
    """Создание FileManager для тестов."""
    return FileManager(temp_output_dir, temp_log_dir)


@pytest.fixture
def notification_service(mock_bot: MagicMock) -> NotificationService:
    """Создание NotificationService для тестов."""
    return NotificationService(mock_bot)


@pytest.fixture
async def orchestrator(
    temp_db: Database,
    temp_output_dir: Path,
    temp_log_dir: Path,
    notification_service: NotificationService,
) -> PipelineOrchestrator:
    """Создание PipelineOrchestrator для тестов."""
    base_path = Path(temp_output_dir).parent
    return PipelineOrchestrator(
        database=temp_db,
        base_path=base_path,
        notification_service=notification_service,
        log_dir=temp_log_dir,
        max_log_size_mb=50,
    )


@pytest.fixture
def dispatcher(
    mock_bot: MagicMock,
    orchestrator: PipelineOrchestrator,
    file_manager: FileManager,
    notification_service: NotificationService,
    mock_config: BotConfig,
) -> Dispatcher:
    """Создание Dispatcher для тестов."""
    dp = Dispatcher(storage=MemoryStorage())
    
    # Импортируем handlers и middleware
    from bot.handlers import download, pipeline, status
    from bot.middleware.auth import AuthMiddleware
    
    # Регистрируем middleware (но с конфигурацией, которая разрешает всех)
    dp.message.middleware(AuthMiddleware(mock_config))
    dp.callback_query.middleware(AuthMiddleware(mock_config))
    
    # Регистрируем только динамически создаваемые роутеры
    # Статические роутеры (start, help, common) не нужны для большинства тестов
    # и могут вызывать проблемы с переиспользованием
    dp.include_router(status.create_status_router(orchestrator))
    dp.include_router(
        pipeline.create_pipeline_router(orchestrator, notification_service, file_manager)
    )
    dp.include_router(
        download.create_download_router(file_manager, notification_service)
    )
    
    return dp


@pytest.fixture
def sample_user() -> dict:
    """Создание тестового пользователя."""
    return {
        "id": 123456789,
        "is_bot": False,
        "first_name": "Test",
        "username": "test_user",
    }


@pytest.fixture
def sample_message(sample_user: dict) -> MagicMock:
    """Создание мока сообщения."""
    from unittest.mock import AsyncMock
    message = MagicMock()
    message.from_user = MagicMock()
    message.from_user.id = sample_user["id"]
    message.from_user.first_name = sample_user["first_name"]
    message.from_user.username = sample_user["username"]
    message.text = None
    message.answer = AsyncMock(return_value=MagicMock())
    message.answer_document = AsyncMock(return_value=MagicMock())
    message.edit_text = AsyncMock(return_value=MagicMock())
    message.delete = AsyncMock(return_value=MagicMock())
    return message


@pytest.fixture
def sample_callback_query(sample_user: dict) -> MagicMock:
    """Создание мока callback query."""
    from unittest.mock import AsyncMock
    callback = MagicMock()
    callback.from_user = MagicMock()
    callback.from_user.id = sample_user["id"]
    callback.data = None
    callback.answer = AsyncMock(return_value=MagicMock())
    callback.message = MagicMock()
    callback.message.edit_text = AsyncMock(return_value=MagicMock())
    callback.message.delete = AsyncMock(return_value=MagicMock())
    callback.message.answer = AsyncMock(return_value=MagicMock())
    callback.message.answer_document = AsyncMock(return_value=MagicMock())
    return callback


@pytest.fixture
def sample_excel_file(temp_output_dir: Path) -> Path:
    """Создание тестового Excel файла."""
    import pandas as pd
    
    df = pd.DataFrame({
        "ИНН": ["1234567890", "0987654321"],
        "Наименование": ["Тестовая компания 1", "Тестовая компания 2"],
        "Регион": ["Москва", "Санкт-Петербург"],
    })
    
    filepath = temp_output_dir / "test_file.xlsx"
    df.to_excel(filepath, index=False)
    return filepath

