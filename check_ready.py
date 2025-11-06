#!/usr/bin/env python3
"""Проверка готовности бота к запуску."""

import sys
from pathlib import Path

def check_env_file():
    """Проверка наличия .env файла."""
    env_file = Path(".env")
    if not env_file.exists():
        print("❌ Файл .env не найден")
        print("   Создайте его: cp .env.example .env")
        return False
    
    # Проверяем наличие BOT_TOKEN
    try:
        with open(env_file, "r") as f:
            content = f.read()
            if "BOT_TOKEN" not in content or "your_telegram_bot_token_here" in content:
                print("⚠️  BOT_TOKEN не настроен в .env")
                print("   Укажите реальный токен бота в .env")
                return False
    except Exception as e:
        print(f"❌ Ошибка при чтении .env: {e}")
        return False
    
    print("✅ Файл .env настроен")
    return True

def check_directories():
    """Проверка наличия необходимых директорий."""
    dirs = ["logs", "outputs"]
    all_ok = True
    
    for dir_name in dirs:
        dir_path = Path(dir_name)
        if not dir_path.exists():
            print(f"⚠️  Директория {dir_name} не найдена (создастся автоматически)")
        else:
            print(f"✅ Директория {dir_name} существует")
    
    return True

def check_imports():
    """Проверка импортов."""
    import sys
    import os
    
    # Проверяем, активировано ли виртуальное окружение
    in_venv = (
        hasattr(sys, 'real_prefix') or 
        (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix) or
        os.environ.get('VIRTUAL_ENV') is not None
    )
    
    if not in_venv:
        print("⚠️  Виртуальное окружение не активировано")
        print("   Активируйте: source venv/bin/activate")
        print("   Или установите зависимости глобально")
    
    try:
        from bot.config import BotConfig
        print("✅ bot.config импортируется")
        
        from bot.models import PipelineState
        print("✅ bot.models импортируется")
        
        from storage.database import Database
        print("✅ storage.database импортируется")
        
        return True
    except ImportError as e:
        print(f"❌ Ошибка импорта: {e}")
        if not in_venv:
            print("   Активируйте виртуальное окружение: source venv/bin/activate")
        print("   Затем установите зависимости: pip install aiogram aiosqlite pydantic-settings loguru pandas")
        return False
    except Exception as e:
        print(f"⚠️  Предупреждение: {e}")
        return True

def check_config():
    """Проверка загрузки конфигурации."""
    try:
        from bot.config import BotConfig
        config = BotConfig()
        if not config.BOT_TOKEN or config.BOT_TOKEN == "your_telegram_bot_token_here":
            print("❌ BOT_TOKEN не настроен")
            return False
        print("✅ Конфигурация загружается корректно")
        return True
    except Exception as e:
        print(f"❌ Ошибка загрузки конфигурации: {e}")
        return False

def main():
    """Основная функция проверки."""
    print("🔍 Проверка готовности бота к запуску")
    print("=" * 50)
    
    checks = [
        ("Директории", check_directories),
        ("Импорты", check_imports),
        (".env файл", check_env_file),
        ("Конфигурация", check_config),
    ]
    
    results = []
    for name, check_func in checks:
        print(f"\n📋 {name}:")
        try:
            result = check_func()
            results.append(result)
        except Exception as e:
            print(f"❌ Ошибка при проверке {name}: {e}")
            results.append(False)
    
    print("\n" + "=" * 50)
    if all(results):
        print("✅ Все проверки пройдены! Бот готов к запуску.")
        print("\n🚀 Запустите бота: python3 -m bot.main")
        return 0
    else:
        print("❌ Некоторые проверки не пройдены.")
        print("\n📝 Смотрите инструкции в QUICK_START.md")
        return 1

if __name__ == "__main__":
    sys.exit(main())

