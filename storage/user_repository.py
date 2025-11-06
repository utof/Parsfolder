"""Репозиторий для работы с авторизованными пользователями."""

from typing import Optional

from loguru import logger

from storage.database import Database


class UserRepository:
    """Репозиторий для работы с авторизованными пользователями."""

    def __init__(self, database: Database):
        """Инициализация репозитория."""
        self.db = database

    async def is_authenticated(self, user_id: int) -> bool:
        """Проверка, авторизован ли пользователь."""
        try:
            cursor = await self.db.execute(
                "SELECT user_id FROM authenticated_users WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
            return row is not None
        except Exception as e:
            logger.error(f"Ошибка при проверке авторизации пользователя {user_id}: {e}")
            return False

    async def authenticate_user(
        self, user_id: int, username: Optional[str], first_name: Optional[str]
    ) -> None:
        """Сохранение авторизованного пользователя в БД."""
        try:
            await self.db.execute(
                """
                INSERT OR REPLACE INTO authenticated_users 
                (user_id, username, first_name, authenticated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (user_id, username, first_name),
            )
            await self.db.commit()
            logger.info(f"Пользователь {user_id} авторизован")
        except Exception as e:
            logger.error(f"Ошибка при сохранении пользователя {user_id}: {e}")
            raise

    async def get_user(self, user_id: int) -> Optional[dict]:
        """Получение информации о пользователе."""
        try:
            cursor = await self.db.execute(
                "SELECT user_id, username, first_name, authenticated_at FROM authenticated_users WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
            if row:
                return {
                    "user_id": row["user_id"],
                    "username": row["username"],
                    "first_name": row["first_name"],
                    "authenticated_at": row["authenticated_at"],
                }
            return None
        except Exception as e:
            logger.error(f"Ошибка при получении пользователя {user_id}: {e}")
            return None

