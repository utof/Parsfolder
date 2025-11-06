"""Handler для команды /help."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from loguru import logger

router = Router(name="help")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """Обработчик команды /help."""
    user = message.from_user
    logger.info(f"Команда /help от user_id={user.id}")

    help_text = (
        "📖 <b>Справка по использованию бота</b>\n\n"
        "<b>Основные команды:</b>\n"
        "/start - Начать работу с ботом\n"
        "/help - Показать эту справку\n"
        "/status - Показать текущий статус парсинга\n\n"
        "<b>Шаги парсинга:</b>\n"
        "1️⃣ Сбор компаний и ИНН с rau.nalog.gov.ru\n"
        "2️⃣ Фильтрация только юрлиц\n"
        "3️⃣ Парсинг долгов\n"
        "4️⃣ Формирование итогового Excel-файла\n"
        "5️⃣ Парсинг финансовых данных\n\n"
        "<b>Управление:</b>\n"
        "• Вы можете запустить парсинг с любого шага\n"
        "• При ошибке можно продолжить с места остановки\n"
        "• Все результаты сохраняются в Excel-файлы\n"
        "• Логи доступны для скачивания\n\n"
        "Используйте кнопки меню для навигации."
    )

    await message.answer(help_text, parse_mode="HTML")

