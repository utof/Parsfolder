"""Сервис управления расписанием автоматического запуска парсинга."""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from loguru import logger

from bot.models.schedule import Schedule, ScheduleRepeat
from bot.services.notification_service import NotificationService
from bot.services.pipeline_orchestrator import PipelineOrchestrator
from storage.database import Database
from storage.schedule_repository import ScheduleRepository


class SchedulerService:
    """Сервис для управления расписаниями парсинга."""

    def __init__(
        self,
        database: Database,
        orchestrator: PipelineOrchestrator,
        notification_service: NotificationService,
        max_schedules_per_user: int = 10,
    ):
        """Инициализация сервиса планировщика."""
        self.db = database
        self.repository = ScheduleRepository(database)
        self.orchestrator = orchestrator
        self.notification_service = notification_service
        self.max_schedules_per_user = max_schedules_per_user
        self._scheduler_running = False
        self._scheduler_task: Optional[asyncio.Task] = None

    async def create_schedule(
        self,
        user_id: int,
        next_run_at: datetime,
        start_from_step: int = 1,
        repeat: ScheduleRepeat = ScheduleRepeat.ONCE,
        repeat_config: Optional[Dict] = None,
        name: Optional[str] = None,
    ) -> Schedule:
        """Создание нового расписания."""
        # Проверяем количество расписаний пользователя
        count = await self.repository.get_count_for_user(user_id)
        if count >= self.max_schedules_per_user:
            raise ValueError(
                f"Достигнут лимит расписаний ({self.max_schedules_per_user})"
            )

        # Проверяем, что время не в прошлом
        if next_run_at <= datetime.now():
            raise ValueError("Время запуска не может быть в прошлом")

        schedule_id = await self.repository.create(
            user_id=user_id,
            next_run_at=next_run_at,
            start_from_step=start_from_step,
            repeat=repeat.value,
            repeat_config=repeat_config,
            name=name,
        )

        logger.info(
            f"Расписание id={schedule_id} создано для user_id={user_id}: {name or 'Без имени'}"
        )

        schedule = await self.get_schedule(schedule_id)
        if schedule:
            await self.notification_service.notify_schedule_created(
                user_id, schedule
            )
        return schedule

    async def delete_schedule(self, user_id: int, schedule_id: int) -> bool:
        """Удаление расписания."""
        schedule = await self.get_schedule(schedule_id)
        if not schedule:
            return False

        if schedule.user_id != user_id:
            raise PermissionError("Нет прав на удаление этого расписания")

        await self.repository.delete(schedule_id)
        logger.info(f"Расписание id={schedule_id} удалено для user_id={user_id}")
        await self.notification_service.notify_schedule_deleted(user_id, schedule_id)
        return True

    async def update_schedule(
        self, user_id: int, schedule_id: int, **kwargs
    ) -> Optional[Schedule]:
        """Обновление параметров расписания."""
        schedule = await self.get_schedule(schedule_id)
        if not schedule:
            return None

        if schedule.user_id != user_id:
            raise PermissionError("Нет прав на изменение этого расписания")

        await self.repository.update(schedule_id, **kwargs)
        logger.info(f"Расписание id={schedule_id} обновлено для user_id={user_id}")
        return await self.get_schedule(schedule_id)

    async def get_schedule(self, schedule_id: int) -> Optional[Schedule]:
        """Получение расписания по ID."""
        schedule_dict = await self.repository.get_by_id(schedule_id)
        if not schedule_dict:
            return None
        return Schedule.from_dict(schedule_dict)

    async def get_user_schedules(
        self, user_id: int, active_only: bool = True
    ) -> List[Schedule]:
        """Получение расписаний пользователя."""
        schedules_dict = await self.repository.get_user_schedules(
            user_id, active_only=active_only
        )
        return [Schedule.from_dict(s) for s in schedules_dict]

    async def get_all_active_schedules(self) -> List[Schedule]:
        """Получение всех активных расписаний."""
        schedules_dict = await self.repository.get_all_active_schedules()
        return [Schedule.from_dict(s) for s in schedules_dict]

    async def trigger_schedule(self, schedule_id: int) -> bool:
        """Запуск расписания."""
        schedule = await self.get_schedule(schedule_id)
        if not schedule or not schedule.is_active:
            return False

        try:
            # Проверяем, есть ли уже активный процесс
            if await self.orchestrator.is_pipeline_active(schedule.user_id):
                state = await self.state_repo.load_state(schedule.user_id)
                logger.warning(
                    f"ПРОПУСК РАСПИСАНИЯ: Расписание id={schedule_id} для user_id={schedule.user_id} "
                    f"({schedule.to_human_readable()}, шаг {schedule.start_from_step}) "
                    f"пропущено т.к. уже выполняется активный парсинг. "
                    f"Статус активного парсинга: {state.status.value if state else 'unknown'}, "
                    f"текущий шаг: {state.current_step}/{state.total_steps if state else 'unknown'}. "
                    f"Следующий запуск: {schedule.get_next_run_time().strftime('%d.%m.%Y %H:%M')}"
                )
                await self.notification_service.notify_schedule_skipped(
                    schedule.user_id, schedule
                )
                return False

            logger.info(
                f"Запуск расписания id={schedule_id} для user_id={schedule.user_id}"
            )

            # Отправляем уведомление о запуске
            await self.notification_service.notify_schedule_triggered(
                schedule.user_id, schedule
            )

            # Запускаем пайплайн
            await self.orchestrator.start_pipeline(
                schedule.user_id, start_from_step=schedule.start_from_step
            )

            # Обновляем last_run_at
            await self.repository.update_last_run(schedule_id)

            # Если расписание повторяющееся, вычисляем следующее время
            if schedule.repeat != ScheduleRepeat.ONCE:
                next_run_at = schedule.get_next_run_time()
                await self.repository.update(schedule_id, next_run_at=next_run_at)
                logger.info(
                    f"Расписание id={schedule_id} обновлено на {next_run_at}"
                )
            else:
                # Одноразовое расписание — деактивируем
                await self.repository.update(schedule_id, is_active=0)
                logger.info(f"Расписание id={schedule_id} деактивировано (одноразовое)")

            return True
        except Exception as e:
            logger.error(f"Ошибка при запуске расписания id={schedule_id}: {e}")
            return False

    async def start_scheduler(self) -> None:
        """Запуск планировщика."""
        if self._scheduler_running:
            logger.warning("Планировщик уже запущен")
            return

        self._scheduler_running = True
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        logger.info("Планировщик запущен")

    async def stop_scheduler(self) -> None:
        """Остановка планировщика."""
        self._scheduler_running = False
        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass
        logger.info("Планировщик остановлен")

    async def _scheduler_loop(self) -> None:
        """Главный цикл планировщика."""
        while self._scheduler_running:
            try:
                now = datetime.now()
                schedules = await self.get_all_active_schedules()

                for schedule in schedules:
                    try:
                        # Проверяем что next_run_at это datetime объект
                        if not schedule.next_run_at:
                            continue
                        
                        # Если это строка, пытаемся конвертировать
                        next_run_at = schedule.next_run_at
                        if isinstance(next_run_at, str):
                            next_run_at = datetime.fromisoformat(next_run_at)
                        
                        if isinstance(next_run_at, datetime) and next_run_at <= now:
                            await self.trigger_schedule(schedule.id)
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Ошибка при обработке расписания id={schedule.id}: {e}")
                        continue

                # Проверяем расписания каждую минуту
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Ошибка в цикле планировщика: {e}")
                await asyncio.sleep(60)

    async def get_schedules_for_display(
        self, user_id: int
    ) -> List[Dict[str, str]]:
        """Получение расписаний для отображения пользователю."""
        schedules = await self.get_user_schedules(user_id, active_only=True)
        result = []
        for i, schedule in enumerate(schedules, 1):
            step_desc = f"Шаг {schedule.start_from_step}"
            result.append(
                {
                    "id": str(schedule.id),
                    "number": str(i),
                    "name": schedule.name or f"Расписание {i}",
                    "description": schedule.to_human_readable(),
                    "step": step_desc,
                }
            )
        return result

