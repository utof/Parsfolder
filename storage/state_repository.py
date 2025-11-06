"""Репозиторий для хранения состояния пайплайна."""

import json
from typing import List, Optional

from loguru import logger

from bot.models.pipeline_state import PipelineState
from storage.database import Database


class StateRepository:
    """Репозиторий для работы с состояниями пайплайна."""

    def __init__(self, database: Database):
        """Инициализация репозитория."""
        self.db = database

    async def save_state(self, user_id: int, state: PipelineState) -> None:
        """Сохранение состояния пайплайна."""
        try:
            state_json = json.dumps(state.to_dict(), default=str, ensure_ascii=False)
            await self.db.execute(
                """
                INSERT OR REPLACE INTO pipeline_states (user_id, state_data, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                """,
                (user_id, state_json),
            )
            await self.db.commit()
            logger.debug(f"Состояние сохранено для user_id={user_id}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении состояния: {e}")
            raise

    async def load_state(self, user_id: int) -> Optional[PipelineState]:
        """Загрузка состояния пайплайна."""
        try:
            cursor = await self.db.execute(
                "SELECT state_data FROM pipeline_states WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
            if row:
                state_data = json.loads(row["state_data"])
                state = PipelineState.from_dict(state_data)
                logger.debug(f"Состояние загружено для user_id={user_id}")
                return state
            return None
        except Exception as e:
            logger.error(f"Ошибка при загрузке состояния: {e}")
            raise

    async def delete_state(self, user_id: int) -> None:
        """Удаление состояния пайплайна."""
        try:
            await self.db.execute(
                "DELETE FROM pipeline_states WHERE user_id = ?",
                (user_id,),
            )
            await self.db.commit()
            logger.debug(f"Состояние удалено для user_id={user_id}")
        except Exception as e:
            logger.error(f"Ошибка при удалении состояния: {e}")
            raise

    async def get_all_active_pipelines(self) -> List[PipelineState]:
        """Получение всех активных пайплайнов."""
        try:
            cursor = await self.db.execute(
                "SELECT user_id, state_data FROM pipeline_states"
            )
            rows = await cursor.fetchall()
            pipelines = []
            for row in rows:
                try:
                    state_data = json.loads(row["state_data"])
                    state = PipelineState.from_dict(state_data)
                    # Проверяем, что статус активный (running или paused)
                    if state.status.value in ["running", "paused"]:
                        pipelines.append(state)
                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    logger.warning(f"Ошибка декодирования состояния для user_id={row['user_id']}: {e}")
            return pipelines
        except Exception as e:
            logger.error(f"Ошибка при получении активных пайплайнов: {e}")
            raise

