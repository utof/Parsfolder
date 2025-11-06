"""Handler для команды /start."""

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from loguru import logger

from bot.keyboards.menu import get_main_menu_keyboard

router = Router(name="start")


@router.message(CommandStart())
@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    """Обработчик команды /start."""
    user = message.from_user
    logger.info(f"Команда /start от user_id={user.id} (@{user.username})")

    welcome_text = (
        f"👋 Привет, <b>{user.first_name}</b>!\n\n"
        "🤖 Я бот для управления парсингом данных RAU.\n\n"
        "📋 <b>Доступные функции:</b>\n"
        "• 🚀 Запуск парсинга с выбором шага\n"
        "• 📊 Мониторинг статуса выполнения\n"
        "• 📂 Скачивание результатов (Excel-файлы)\n"
        "• 📋 Просмотр и скачивание логов\n"
        "• 📅 Управление расписанием автоматического запуска\n"
        "• ⛔ Прерывание процесса при необходимости\n\n"
        "Используйте меню ниже для навигации или команду /help для справки."
    )

    await message.answer(
        welcome_text,
        reply_markup=get_main_menu_keyboard(),
    )

