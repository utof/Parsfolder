"""Репозиторий для хранения расписаний."""

import json
from datetime import datetime
from typing import Dict, List, Optional

from loguru import logger

from bot.models.schedule import Schedule, ScheduleRepeat
from storage.database import Database


class ScheduleRepository:
    """Репозиторий для работы с расписаниями."""

    def __init__(self, database: Database):
        """Инициализация репозитория."""
        self.db = database

    async def create(
        self,
        user_id: int,
        next_run_at: datetime,
        start_from_step: int = 1,
        repeat: str = "once",
        repeat_config: Optional[dict] = None,
        name: Optional[str] = None,
    ) -> int:
        """Создание нового расписания."""
        try:
            repeat_config_json = (
                json.dumps(repeat_config, default=str) if repeat_config else None
            )
            cursor = await self.db.execute(
                """
                INSERT INTO schedules 
                (user_id, name, next_run_at, start_from_step, repeat, repeat_config, is_active)
                VALUES (?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    user_id,
                    name,
                    next_run_at.isoformat(),
                    start_from_step,
                    repeat,
                    repeat_config_json,
                ),
            )
            await self.db.commit()
            schedule_id = cursor.lastrowid
            logger.info(f"Создано расписание id={schedule_id} для user_id={user_id}")
            return schedule_id
        except Exception as e:
            logger.error(f"Ошибка при создании расписания: {e}")
            raise

    async def get_by_id(self, schedule_id: int) -> Optional[dict]:
        """Получение расписания по ID."""
        try:
            cursor = await self.db.execute(
                "SELECT * FROM schedules WHERE id = ?",
                (schedule_id,),
            )
            row = await cursor.fetchone()
            if row:
                return self._row_to_dict(row)
            return None
        except Exception as e:
            logger.error(f"Ошибка при получении расписания: {e}")
            raise

    async def get_user_schedules(self, user_id: int, active_only: bool = True) -> List[dict]:
        """Получение расписаний пользователя."""
        try:
            if active_only:
                cursor = await self.db.execute(
                    "SELECT * FROM schedules WHERE user_id = ? AND is_active = 1 ORDER BY next_run_at",
                    (user_id,),
                )
            else:
                cursor = await self.db.execute(
                    "SELECT * FROM schedules WHERE user_id = ? ORDER BY next_run_at",
                    (user_id,),
                )
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Ошибка при получении расписаний пользователя: {e}")
            raise

    async def get_all_active_schedules(self) -> List[dict]:
        """Получение всех активных расписаний."""
        try:
            cursor = await self.db.execute(
                "SELECT * FROM schedules WHERE is_active = 1 ORDER BY next_run_at"
            )
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Ошибка при получении активных расписаний: {e}")
            raise

    async def get_all_active_schedules_for_user(
        self, user_id: int
    ) -> List[Dict]:
        """Получение всех активных расписаний пользователя."""
        try:
            cursor = await self.db.execute(
                "SELECT * FROM schedules WHERE user_id = ? AND is_active = 1 ORDER BY next_run_at",
                (user_id,),
            )
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
        except Exception as e:
            logger.error(
                f"Ошибка при получении активных расписаний для user_id={user_id}: {e}"
            )
            raise

    async def get_count_for_user(self, user_id: int) -> int:
        """Получение количества расписаний пользователя."""
        try:
            cursor = await self.db.execute(
                "SELECT COUNT(*) as count FROM schedules WHERE user_id = ? AND is_active = 1",
                (user_id,),
            )
            row = await cursor.fetchone()
            return row["count"] if row else 0
        except Exception as e:
            logger.error(f"Ошибка при подсчёте расписаний для user_id={user_id}: {e}")
            raise

    async def update(self, schedule_id: int, **kwargs) -> None:
        """Обновление расписания."""
        try:
            updates = []
            values = []
            for key, value in kwargs.items():
                if key == "repeat_config" and value is not None:
                    updates.append(f"{key} = ?")
                    values.append(json.dumps(value, default=str))
                elif key == "next_run_at" and isinstance(value, datetime):
                    updates.append(f"{key} = ?")
                    values.append(value.isoformat())
                elif key in ["name", "start_from_step", "repeat", "is_active"]:
                    updates.append(f"{key} = ?")
                    values.append(value)

            if not updates:
                return

            values.append(schedule_id)
            query = f"UPDATE schedules SET {', '.join(updates)} WHERE id = ?"
            await self.db.execute(query, tuple(values))
            await self.db.commit()
            logger.debug(f"Расписание id={schedule_id} обновлено")
        except Exception as e:
            logger.error(f"Ошибка при обновлении расписания: {e}")
            raise

    async def delete(self, schedule_id: int) -> None:
        """Удаление расписания."""
        try:
            await self.db.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
            await self.db.commit()
            logger.info(f"Расписание id={schedule_id} удалено")
        except Exception as e:
            logger.error(f"Ошибка при удалении расписания: {e}")
            raise

    async def update_last_run(self, schedule_id: int) -> None:
        """Обновление времени последнего запуска."""
        try:
            await self.db.execute(
                "UPDATE schedules SET last_run_at = CURRENT_TIMESTAMP WHERE id = ?",
                (schedule_id,),
            )
            await self.db.commit()
        except Exception as e:
            logger.error(f"Ошибка при обновлении last_run_at: {e}")
            raise

    def _row_to_dict(self, row) -> dict:
        """Преобразование строки БД в словарь."""
        result = dict(row)
        # Парсинг JSON полей
        if result.get("repeat_config"):
            try:
                result["repeat_config"] = json.loads(result["repeat_config"])
            except (json.JSONDecodeError, TypeError):
                result["repeat_config"] = None
        # Преобразование datetime строк
        for date_field in ["next_run_at", "created_at", "last_run_at"]:
            if result.get(date_field):
                try:
                    result[date_field] = datetime.fromisoformat(result[date_field])
                except (ValueError, TypeError):
                    pass
        # Преобразование is_active в bool
        result["is_active"] = bool(result.get("is_active", 0))
        return result

