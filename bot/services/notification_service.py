"""Сервис для отправки уведомлений пользователю."""

import asyncio
from datetime import datetime
from typing import List, Optional

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, FSInputFile
from loguru import logger

from bot.keyboards.menu import get_error_action_keyboard, get_step_selection_keyboard
from bot.models import PipelineState, StepInfo


class NotificationService:
    """Сервис для отправки уведомлений пользователю."""

    def __init__(self, bot: Bot):
        """Инициализация сервиса уведомлений."""
        self.bot = bot
        self._last_notification_time = {}  # Для debounce
        self._debounce_interval = 2.0  # Минимальный интервал между уведомлениями (секунды)

    async def _send_with_debounce(
        self,
        user_id: int,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup] = None,
        force: bool = False,
    ) -> None:
        """Отправка сообщения с защитой от спама."""
        current_time = datetime.now().timestamp()

        if not force:
            last_time = self._last_notification_time.get(user_id, 0)
            if current_time - last_time < self._debounce_interval:
                logger.debug(
                    f"Пропущено уведомление для user_id={user_id} (debounce)"
                )
                return

        try:
            logger.debug(f"Отправка уведомления user_id={user_id}, force={force}, text_length={len(text)}")
            await self.bot.send_message(
                chat_id=user_id, text=text, reply_markup=reply_markup, parse_mode="HTML"
            )
            self._last_notification_time[user_id] = current_time
            logger.debug(f"Уведомление успешно отправлено user_id={user_id}")
        except Exception as e:
            logger.error(
                f"Ошибка при отправке уведомления user_id={user_id}: {e}",
                exc_info=True,
            )

    async def notify_start(
        self, user_id: int, total_steps: int, start_from_step: int = 1
    ) -> None:
        """Уведомление о запуске пайплайна."""
        text = (
            f"🚀 <b>Парсинг запущен!</b>\n\n"
            f"Всего шагов: {total_steps}\n"
            f"Старт с шага: {start_from_step}\n\n"
            f"Вы будете получать уведомления о прогрессе выполнения."
        )
        await self._send_with_debounce(user_id, text, force=True)

    async def notify_step_start(
        self,
        user_id: int,
        step: int,
        total: int,
        description: str,
        remaining: Optional[int] = None,
    ) -> None:
        """Уведомление о начале выполнения шага."""
        if remaining is None:
            remaining = total - step + 1

        text = (
            f"▶️ <b>Шаг {step}/{total}: {description}</b>\n\n"
            f"Осталось шагов: {remaining}\n"
            f"⏳ Выполняется..."
        )
        await self._send_with_debounce(user_id, text)

    async def notify_step_success(
        self, user_id: int, step: int, total: int, filename: str
    ) -> None:
        """Уведомление об успешном завершении шага."""
        remaining = total - step
        text = (
            f"✅ <b>Шаг {step}/{total} завершён</b>\n\n"
            f"📎 Файл: <code>{filename}</code>\n"
        )
        if remaining > 0:
            text += f"\nОсталось шагов: {remaining}"
        # Убрано "🎉 Все шаги выполнены!" - это отправляется отдельно через notify_completion

        await self._send_with_debounce(user_id, text)

    async def notify_step_error(
        self,
        user_id: int,
        step: int,
        total: int,
        error: str,
        can_continue: bool = True,
    ) -> None:
        """Уведомление об ошибке на шаге."""
        text = (
            f"❌ <b>Ошибка на шаге {step}/{total}</b>\n\n"
            f"Причина: <code>{error[:200]}</code>\n\n"
        )

        if can_continue:
            text += "Вы можете продолжить выполнение или начать заново."
            keyboard = get_error_action_keyboard()
        else:
            text += "Процесс остановлен."
            keyboard = None

        await self._send_with_debounce(user_id, text, reply_markup=keyboard, force=True)

    async def notify_warning(
        self, user_id: int, message: str, step: Optional[int] = None
    ) -> None:
        """Уведомление-предупреждение."""
        if step:
            text = f"⚠️ <b>Предупреждение (шаг {step})</b>\n\n{message}"
        else:
            text = f"⚠️ <b>Предупреждение</b>\n\n{message}"

        await self._send_with_debounce(user_id, text)

    async def notify_completion(
        self, user_id: int, files: List[str], total_time: Optional[float] = None
    ) -> None:
        """Уведомление о завершении всех шагов."""
        text = (
            f"🎉 <b>Все шаги завершены успешно!</b>\n\n"
            f"📎 <b>Созданные файлы:</b>\n"
        )

        for i, filename in enumerate(files, 1):
            text += f"{i}. <code>{filename}</code>\n"

        if total_time:
            minutes = int(total_time / 60)
            seconds = int(total_time % 60)
            text += f"\n⏱ Время выполнения: {minutes} мин. {seconds} сек."

        text += "\n\nФайлы будут отправлены отдельными сообщениями."

        await self._send_with_debounce(user_id, text, force=True)

    async def notify_file_empty(
        self, user_id: int, step: int, filename: str
    ) -> None:
        """Уведомление о том, что файл пуст или не найден."""
        text = (
            f"⚠️ <b>Шаг {step} завершён, но файл пуст или не найден</b>\n\n"
            f"Файл: <code>{filename}</code>\n\n"
            f"Вы можете продолжить выполнение следующих шагов."
        )
        await self._send_with_debounce(user_id, text)

    async def notify_stopped(self, user_id: int) -> None:
        """Уведомление об остановке процесса."""
        text = "⛔ <b>Процесс остановлен</b>\n\nВы можете запустить парсинг заново."
        await self._send_with_debounce(user_id, text, force=True)

    async def notify_status_update(
        self, user_id: int, state: PipelineState
    ) -> None:
        """Уведомление об обновлении статуса."""
        current_step_info = state.get_current_step_info()
        progress = state.get_progress_percentage()
        eta = state.get_eta_minutes()

        text = f"📊 <b>Статус парсинга</b>\n\n"
        text += f"Статус: <b>{self._format_status(state.status.value)}</b>\n"
        text += f"Прогресс: {progress:.1f}%\n"
        text += f"Текущий шаг: {state.current_step}/{state.total_steps}\n"

        if current_step_info:
            text += f"Шаг: {current_step_info.description}\n"

        if eta:
            text += f"⏱ Осталось примерно: {eta} мин."

        await self._send_with_debounce(user_id, text)

    async def send_file(self, user_id: int, file_path: str, caption: Optional[str] = None) -> None:
        """Отправка файла пользователю."""
        try:
            from pathlib import Path
            file = Path(file_path)
            if not file.exists():
                await self.notify_warning(
                    user_id, f"Файл {file_path} не найден"
                )
                return

            # Используем FSInputFile для отправки файла через aiogram
            input_file = FSInputFile(file_path)
            await self.bot.send_document(
                chat_id=user_id,
                document=input_file,
                caption=caption or f"📎 {file.name}",
            )
            logger.info(f"Файл {file_path} отправлен user_id={user_id}")
        except Exception as e:
            logger.error(f"Ошибка при отправке файла {file_path} user_id={user_id}: {e}")
            await self.notify_warning(
                user_id, f"Не удалось отправить файл {file_path}: {str(e)}"
            )

    def _format_status(self, status: str) -> str:
        """Форматирование статуса для отображения."""
        status_map = {
            "idle": "Ожидание",
            "running": "Выполняется",
            "paused": "Приостановлен",
            "completed": "Завершён",
            "failed": "Ошибка",
            "stopped": "Остановлен",
        }
        return status_map.get(status, status)

    async def notify_schedule_created(self, user_id: int, schedule) -> None:
        """Уведомление о создании расписания."""
        from bot.models.schedule import Schedule

        if not isinstance(schedule, Schedule):
            return

        text = (
            f"📅 <b>Расписание создано</b>\n\n"
            f"Имя: {schedule.name or 'Без имени'}\n"
            f"Описание: {schedule.to_human_readable()}\n"
            f"Шаг старта: {schedule.start_from_step}/5\n\n"
            f"✅ Расписание активно и будет автоматически запускать парсинг."
        )
        await self._send_with_debounce(user_id, text, force=True)

    async def notify_schedule_deleted(self, user_id: int, schedule_id: int) -> None:
        """Уведомление об удалении расписания."""
        text = (
            f"🗑️ <b>Расписание удалено</b>\n\n"
            f"ID: {schedule_id}\n\n"
            f"Расписание больше не будет запускать парсинг."
        )
        await self._send_with_debounce(user_id, text, force=True)

    async def notify_schedule_triggered(self, user_id: int, schedule) -> None:
        """Уведомление о запуске по расписанию."""
        from bot.models.schedule import Schedule

        if not isinstance(schedule, Schedule):
            return

        text = (
            f"⏰ <b>Автозапуск парсинга по расписанию</b>\n\n"
            f"Имя: {schedule.name or 'Без имени'}\n"
            f"Шаг старта: {schedule.start_from_step}/5\n\n"
            f"🚀 Парсинг запущен автоматически."
        )
        await self._send_with_debounce(user_id, text, force=True)

    async def notify_schedule_skipped(self, user_id: int, schedule) -> None:
        """Уведомление о пропуске расписания."""
        from bot.models.schedule import Schedule

        if not isinstance(schedule, Schedule):
            return

        text = (
            f"⚠️ <b>Автозапуск пропущен</b>\n\n"
            f"Причина: активный процесс парсинга\n\n"
            f"Следующий запуск: {schedule.get_next_run_time().strftime('%d.%m.%Y %H:%M')}"
        )
        await self._send_with_debounce(user_id, text)

