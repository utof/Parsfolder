"""Middleware для аутентификации пользователей."""

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject, User
from loguru import logger

from bot.handlers.auth import AuthStates
from storage.user_repository import UserRepository


class AuthMiddleware(BaseMiddleware):
    """Middleware для проверки доступа пользователей."""

    def __init__(self, user_repository: UserRepository):
        """Инициализация middleware."""
        self.user_repository = user_repository

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Проверка доступа пользователя."""
        # Получаем пользователя из события
        user: User | None = data.get("event_from_user")
        
        if not user:
            # Если нет пользователя (например, для системных событий), пропускаем
            return await handler(event, data)

        # Пропускаем проверку для команды /start и ввода пароля (FSM состояние)
        if isinstance(event, Message):
            # Проверяем, является ли это командой /start
            if event.text and (event.text.startswith("/start") or event.text == "/start"):
                return await handler(event, data)
            
            # Проверяем FSM состояние для ввода пароля
            from aiogram.fsm.context import FSMContext
            state: FSMContext | None = data.get("state")
            if state:
                current_state = await state.get_state()
                if current_state and current_state == AuthStates.waiting_for_password:
                    return await handler(event, data)

        # Проверяем авторизацию через БД
        is_authenticated = await self.user_repository.is_authenticated(user.id)
        if not is_authenticated:
            logger.warning(f"Доступ запрещен для user_id={user.id} (@{user.username})")
            # Для сообщений отправляем уведомление, для остальных событий — игнорируем
            if isinstance(event, Message):
                try:
                    await event.answer(
                        "⛔ Доступ запрещен. Используйте команду /start для авторизации."
                    )
                except Exception:
                    pass
            return None

        logger.debug(f"Доступ разрешен для user_id={user.id} (@{user.username})")
        return await handler(event, data)

