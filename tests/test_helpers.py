"""Вспомогательные функции для тестов."""

from unittest.mock import MagicMock
from aiogram.types import Message, CallbackQuery


def set_message_bot(message: Message, bot: MagicMock) -> None:
    """Устанавливает бота в сообщение через object.__setattr__."""
    # В aiogram 3.x Message является frozen, используем object.__setattr__
    # Устанавливаем через _bot (приватный атрибут)
    object.__setattr__(message, '_bot', bot)


def set_callback_bot(callback: CallbackQuery, bot: MagicMock) -> None:
    """Устанавливает бота в callback через object.__setattr__."""
    # Устанавливаем через _bot (приватный атрибут)
    object.__setattr__(callback, '_bot', bot)
    if callback.message:
        set_message_bot(callback.message, bot)
