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


# Обработчик "📅 Расписание" перенесен в scheduler.py


# Обработчик "⛔ Прервать процесс" перенесен в pipeline.py

