"""Точка входа для Telegram-бота."""

import asyncio
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from loguru import logger

from bot.config import BotConfig
from bot.handlers import auth, common, download, help, pipeline, scheduler, start, status
from bot.middleware.auth import AuthMiddleware
from bot.services.file_manager import FileManager
from bot.services.notification_service import NotificationService
from bot.services.pipeline_orchestrator import PipelineOrchestrator
from bot.services.scheduler_service import SchedulerService
from storage.database import Database
from storage.user_repository import UserRepository

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, str(Path(__file__).parent.parent))


def _create_app(config: BotConfig, db: Database) -> tuple[Bot, Dispatcher, PipelineOrchestrator, SchedulerService]:
    """Фабрика компонентов бота (простая DI).

    Возвращает кортеж (bot, dp, orchestrator, scheduler_service).
    """
    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Репозитории
    user_repository = UserRepository(db)

    # Сервисы
    notification_service = NotificationService(bot)
    file_manager = FileManager(config.OUTPUT_DIR, config.LOG_DIR)
    orchestrator = PipelineOrchestrator(
        database=db,
        base_path=config.PARSER_BASE_PATH,
        notification_service=notification_service,
        log_dir=config.LOG_DIR,
        max_log_size_mb=config.MAX_LOG_FILE_SIZE_MB,
    )
    scheduler_service = SchedulerService(
        database=db,
        orchestrator=orchestrator,
        notification_service=notification_service,
        max_schedules_per_user=config.MAX_SCHEDULES_PER_USER,
    )

    # Middleware
    auth_mw = AuthMiddleware(user_repository)
    dp.message.middleware(auth_mw)
    dp.callback_query.middleware(auth_mw)

    # Routers
    dp.include_router(start.create_start_router(user_repository))
    dp.include_router(auth.create_auth_router(config, user_repository))
    dp.include_router(help.router)
    dp.include_router(status.create_status_router(orchestrator))
    dp.include_router(common.router)
    dp.include_router(
        pipeline.create_pipeline_router(orchestrator, notification_service, file_manager)
    )
    dp.include_router(
        download.create_download_router(file_manager, notification_service)
    )
    dp.include_router(scheduler.create_scheduler_router(scheduler_service))

    # Хуки старта/остановки
    @dp.startup()
    async def _on_startup() -> None:
        logger.info("Инициализация: восстановление состояний пайплайнов")
        await orchestrator.recover_pipeline_states()
        logger.info("Запуск планировщика")
        await scheduler_service.start_scheduler()
        logger.info("Инициализация завершена")

    @dp.shutdown()
    async def _on_shutdown() -> None:
        logger.info("Остановка планировщика")
        await scheduler_service.stop_scheduler()
        logger.info("Остановка бота: освобождение ресурсов")

    return bot, dp, orchestrator, scheduler_service


async def main():
    """Запуск бота."""
    # Загрузка конфигурации
    config = BotConfig()

    # Создание директорий, если их нет
    config.LOG_DIR.mkdir(exist_ok=True)
    config.OUTPUT_DIR.mkdir(exist_ok=True)

    # Настройка логирования
    logger.add(
        config.LOG_DIR / "bot_{time:YYYY-MM-DD}.log",
        rotation="00:00",
        retention="30 days",
        level="INFO",
        encoding="utf-8",
    )

    logger.info("Запуск Telegram-бота...")

    # Инициализация базы данных и компонентов
    async with Database(config.SQLITE_PATH) as db:
        logger.info("База данных инициализирована")

        bot, dp, _, _ = _create_app(config, db)

        try:
            logger.info("Бот запущен и готов к работе")
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        except KeyboardInterrupt:
            logger.info("Получен сигнал остановки")
        finally:
            await bot.session.close()
            logger.info("Бот остановлен")


if __name__ == "__main__":
    asyncio.run(main())

