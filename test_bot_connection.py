#!/usr/bin/env python3
"""Тест подключения бота к Telegram API."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from aiogram import Bot
from bot.config import BotConfig
from loguru import logger


async def test_connection():
    """Тест подключения к Telegram API."""
    try:
        config = BotConfig()
        
        if not config.BOT_TOKEN or config.BOT_TOKEN == "your_telegram_bot_token_here":
            print("❌ BOT_TOKEN не настроен в .env")
            print("   Получите токен у @BotFather и укажите в .env")
            return False
        
        print("🔌 Подключение к Telegram API...")
        bot = Bot(token=config.BOT_TOKEN)
        
        # Проверяем подключение
        me = await bot.get_me()
        
        print(f"✅ Бот подключен успешно!")
        print(f"   Имя: {me.first_name}")
        print(f"   Username: @{me.username}")
        print(f"   ID: {me.id}")
        
        # Проверяем список разрешенных пользователей
        allowed = config.get_allowed_users_list()
        if allowed:
            print(f"   Разрешенные пользователи: {allowed}")
        else:
            print(f"   ⚠️  Доступ открыт для всех (ALLOWED_USERS пуст)")
        
        return True
        
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Ошибка подключения: {error_msg}")
        print("\nВозможные причины:")
        if "Unauthorized" in error_msg:
            print("1. ❌ Неверный или истекший BOT_TOKEN")
            print("   Получите новый токен у @BotFather:")
            print("   - Откройте Telegram")
            print("   - Найдите @BotFather")
            print("   - Отправьте /mybots")
            print("   - Выберите вашего бота")
            print("   - Выберите 'API Token'")
            print("   - Скопируйте токен в .env")
        else:
            print("1. Неверный BOT_TOKEN")
            print("2. Проблемы с интернет-соединением")
            print("3. Telegram API недоступен")
        return False
    finally:
        try:
            await bot.session.close()
        except:
            pass


if __name__ == "__main__":
    success = asyncio.run(test_connection())
    sys.exit(0 if success else 1)

