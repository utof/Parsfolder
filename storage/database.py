"""Инициализация и управление SQLite базой данных."""

import aiosqlite
from loguru import logger
from pathlib import Path


class Database:
    """Класс для работы с SQLite базой данных."""

    def __init__(self, db_path: Path):
        """Инициализация базы данных."""
        self.db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Подключение к базе данных."""
        self._connection = await aiosqlite.connect(self.db_path)
        self._connection.row_factory = aiosqlite.Row
        logger.info(f"Подключение к базе данных: {self.db_path}")

    async def disconnect(self) -> None:
        """Отключение от базы данных."""
        if self._connection:
            await self._connection.close()
            logger.info("Отключение от базы данных")

    async def execute(self, query: str, parameters: tuple = ()) -> aiosqlite.Cursor:
        """Выполнение SQL запроса."""
        if not self._connection:
            await self.connect()
        return await self._connection.execute(query, parameters)

    async def executemany(self, query: str, parameters: list) -> aiosqlite.Cursor:
        """Выполнение SQL запроса с множественными параметрами."""
        if not self._connection:
            await self.connect()
        return await self._connection.executemany(query, parameters)

    async def commit(self) -> None:
        """Подтверждение транзакции."""
        if self._connection:
            await self._connection.commit()

    async def create_tables(self) -> None:
        """Создание таблиц в базе данных."""
        if not self._connection:
            await self.connect()

        # Таблица для состояний пайплайна
        await self.execute("""
            CREATE TABLE IF NOT EXISTS pipeline_states (
                user_id INTEGER PRIMARY KEY,
                state_data TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Таблица для расписаний
        await self.execute("""
            CREATE TABLE IF NOT EXISTS schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT,
                next_run_at TIMESTAMP NOT NULL,
                start_from_step INTEGER DEFAULT 1,
                repeat TEXT NOT NULL DEFAULT 'once',
                repeat_config TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_run_at TIMESTAMP
            )
        """)

        # Индекс для быстрого поиска активных расписаний
        await self.execute("""
            CREATE INDEX IF NOT EXISTS idx_schedules_active 
            ON schedules(is_active, next_run_at)
        """)

        # Индекс для поиска расписаний пользователя
        await self.execute("""
            CREATE INDEX IF NOT EXISTS idx_schedules_user 
            ON schedules(user_id, is_active)
        """)

        # Таблица для авторизованных пользователей
        await self.execute("""
            CREATE TABLE IF NOT EXISTS authenticated_users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                authenticated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await self.commit()
        logger.info("Таблицы базы данных созданы/проверены")

    async def __aenter__(self):
        """Асинхронный контекстный менеджер - вход."""
        await self.connect()
        await self.create_tables()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Асинхронный контекстный менеджер - выход."""
        await self.disconnect()

