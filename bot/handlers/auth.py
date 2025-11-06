"""Handlers для аутентификации пользователей."""

from datetime import datetime, timedelta
from typing import Dict

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from loguru import logger

from bot.config import BotConfig
from bot.keyboards.menu import get_main_menu_keyboard
from storage.user_repository import UserRepository


class AuthStates(StatesGroup):
    """Состояния FSM для аутентификации."""

    waiting_for_password = State()


# In-memory хранилище для отслеживания неудачных попыток
_failed_attempts: Dict[int, datetime] = {}


def create_auth_router(
    config: BotConfig, user_repository: UserRepository
) -> Router:
    """Создание router для аутентификации."""
    router_instance = Router(name="auth")

    @router_instance.message(AuthStates.waiting_for_password)
    async def handle_password_input(message: Message, state: FSMContext) -> None:
        """Обработчик ввода пароля."""
        user = message.from_user
        user_id = user.id

        # Проверка rate limit
        if user_id in _failed_attempts:
            last_attempt = _failed_attempts[user_id]
            time_since_attempt = datetime.now() - last_attempt
            if time_since_attempt < timedelta(seconds=60):
                remaining_seconds = 60 - int(time_since_attempt.total_seconds())
                await message.answer(
                    f"⏳ Неверный пароль. Попробуйте снова через {remaining_seconds} секунд."
                )
                logger.warning(
                    f"Попытка ввода пароля заблокирована для user_id={user_id} "
                    f"(прошло {int(time_since_attempt.total_seconds())} сек)"
                )
                return

        # Проверка пароля
        password = message.text.strip()
        if password == config.BOT_PASSWORD:
            # Успешная аутентификация
            await user_repository.authenticate_user(
                user_id=user_id,
                username=user.username,
                first_name=user.first_name,
            )
            # Очищаем rate limit
            _failed_attempts.pop(user_id, None)
            # Сбрасываем состояние FSM
            await state.clear()

            welcome_text = (
                f"✅ <b>Добро пожаловать, {user.first_name}!</b>\n\n"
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
            logger.info(f"Пользователь {user_id} успешно авторизован")
        else:
            # Неверный пароль
            _failed_attempts[user_id] = datetime.now()
            await message.answer(
                "❌ Неверный пароль. Попробуйте снова через минуту."
            )
            logger.warning(f"Неверный пароль от user_id={user_id}")

    return router_instance

