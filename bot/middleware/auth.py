"""Middleware для аутентификации пользователей."""

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject, User
from loguru import logger

from bot.config import BotConfig


class AuthMiddleware(BaseMiddleware):
    """Middleware для проверки доступа пользователей."""

    def __init__(self, config: BotConfig):
        """Инициализация middleware."""
        self.config = config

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

        # Проверяем доступ
        if not self.config.is_user_allowed(user.id):
            logger.warning(f"Доступ запрещен для user_id={user.id} (@{user.username})")
            # Для сообщений отправляем уведомление, для остальных событий — игнорируем
            if isinstance(event, Message):
                try:
                    await event.answer("⛔ Доступ запрещен")
                except Exception:
                    pass
            return None

        logger.debug(f"Доступ разрешен для user_id={user.id} (@{user.username})")
        return await handler(event, data)

