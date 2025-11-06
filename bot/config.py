"""Конфигурация бота."""

from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings


class BotConfig(BaseSettings):
    """Конфигурация Telegram-бота."""

    # Telegram
    BOT_TOKEN: str = Field(..., env="BOT_TOKEN", description="Токен Telegram бота")
    ALLOWED_USERS: str = Field(
        default="",
        env="ALLOWED_USERS",
        description="Список разрешенных user_id через запятую (например: 123456789,987654321). Если пусто - доступ открыт для всех",
    )

    # Пути
    OUTPUT_DIR: Path = Field(
        default=Path("outputs"),
        env="OUTPUT_DIR",
        description="Директория для Excel-файлов",
    )
    LOG_DIR: Path = Field(
        default=Path("logs"),
        env="LOG_DIR",
        description="Директория для лог-файлов",
    )

    # Storage
    SQLITE_PATH: Path = Field(
        default=Path("bot_state.db"),
        env="SQLITE_PATH",
        description="Путь к SQLite базе данных",
    )

    # Настройки пайплайна
    PARSER_BASE_PATH: Path = Field(
        default=Path("."),
        env="PARSER_BASE_PATH",
        description="Базовый путь для парсера",
    )
    MAX_LOG_FILE_SIZE_MB: int = Field(
        default=50,
        env="MAX_LOG_FILE_SIZE_MB",
        description="Максимальный размер лог-файла в МБ",
    )

    # Настройки планировщика
    TIMEZONE: str = Field(
        default="Europe/Moscow",
        env="TIMEZONE",
        description="Часовой пояс для планировщика",
    )
    MAX_SCHEDULES_PER_USER: int = Field(
        default=10,
        env="MAX_SCHEDULES_PER_USER",
        description="Максимальное количество расписаний на пользователя",
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

    def get_allowed_users_list(self) -> List[int]:
        """Получает список разрешенных пользователей."""
        if not self.ALLOWED_USERS or not self.ALLOWED_USERS.strip():
            return []
        return [
            int(uid.strip())
            for uid in self.ALLOWED_USERS.split(",")
            if uid.strip().isdigit()
        ]

    def is_user_allowed(self, user_id: int) -> bool:
        """Проверяет, разрешен ли доступ пользователю."""
        allowed = self.get_allowed_users_list()
        if not allowed:
            return True
        return user_id in allowed

