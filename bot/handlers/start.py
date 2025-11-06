"""Handler для команды /start."""

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from loguru import logger

from bot.handlers.auth import AuthStates
from bot.keyboards.menu import get_main_menu_keyboard
from storage.user_repository import UserRepository


def create_start_router(user_repository: UserRepository) -> Router:
    """Создание router для команды /start."""
    router_instance = Router(name="start")

    @router_instance.message(CommandStart())
    @router_instance.message(Command("start"))
    async def cmd_start(message: Message, state: FSMContext) -> None:
        """Обработчик команды /start."""
        user = message.from_user
        user_id = user.id
        logger.info(f"Команда /start от user_id={user_id} (@{user.username})")

        # Проверяем, авторизован ли пользователь
        is_authenticated = await user_repository.is_authenticated(user_id)
        
        if is_authenticated:
            # Пользователь уже авторизован - показываем главное меню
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
        else:
            # Пользователь не авторизован - запрашиваем пароль
            await state.set_state(AuthStates.waiting_for_password)
            await message.answer(
                "🔐 <b>Требуется авторизация</b>\n\n"
                "Введите пароль для доступа к боту:"
            )
            logger.info(f"Запрос пароля для user_id={user_id}")

    return router_instance

