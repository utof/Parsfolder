"""Обработчики для общих действий и кнопок меню."""

from aiogram import F, Router
from aiogram.types import Message
from loguru import logger

from bot.keyboards.menu import get_main_menu_keyboard

router = Router(name="common")


# Обработчик "🚀 Запустить парсинг" перенесен в pipeline.py


# Обработчик "📊 Статус" перенесен в status.py


# Обработчик "📂 Файлы" перенесен в download.py


# Обработчик "📋 Логи" перенесен в download.py


@router.message(F.text == "📅 Расписание")
async def handle_schedule(message: Message) -> None:
    """Обработчик кнопки 'Расписание'."""
    user = message.from_user
    logger.info(f"Запрос расписания от user_id={user.id}")

    # TODO: Реализовать управление расписанием (Этап 10-11)
    text = (
        "📅 <b>Управление расписанием</b>\n\n"
        "Здесь вы сможете создавать и управлять автоматическими запусками парсинга.\n\n"
        "<i>Функция планировщика будет реализована в следующих этапах.</i>"
    )

    await message.answer(text, reply_markup=get_main_menu_keyboard())


# Обработчик "⛔ Прервать процесс" перенесен в pipeline.py

