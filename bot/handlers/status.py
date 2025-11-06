"""Handler для команды /status и проверки статуса."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from loguru import logger

from bot.keyboards.menu import get_main_menu_keyboard
from bot.services.pipeline_orchestrator import PipelineOrchestrator


def create_status_router(orchestrator: PipelineOrchestrator) -> Router:
    """Создание router для статуса."""
    router = Router(name="status")

    async def _format_status_message(user_id: int) -> str:
        """Форматирование сообщения о статусе."""
        state = await orchestrator.get_status(user_id)
        
        if not state:
            return (
                "📊 <b>Текущий статус парсинга</b>\n\n"
                "Статус: <b>Не запущен</b>\n"
                "Активных процессов: 0\n\n"
                "Используйте кнопку '🚀 Запустить парсинг' для начала работы."
            )

        status_map = {
            "idle": "Ожидание",
            "running": "Выполняется",
            "paused": "Приостановлен",
            "completed": "Завершён",
            "failed": "Ошибка",
            "stopped": "Остановлен",
        }

        current_step_info = state.get_current_step_info()
        progress = state.get_progress_percentage()
        eta = state.get_eta_minutes()

        text = f"📊 <b>Текущий статус парсинга</b>\n\n"
        text += f"Статус: <b>{status_map.get(state.status.value, state.status.value)}</b>\n"
        text += f"Прогресс: {progress:.1f}%\n"
        text += f"Текущий шаг: {state.current_step}/{state.total_steps}\n"

        if current_step_info:
            text += f"Шаг: {current_step_info.description}\n"

        if eta:
            text += f"⏱ Осталось примерно: {eta} мин.\n"

        if state.started_at:
            text += f"\n🕐 Запущен: {state.started_at.strftime('%d.%m.%Y %H:%M')}"

        if state.completed_at:
            text += f"\n✅ Завершён: {state.completed_at.strftime('%d.%m.%Y %H:%M')}"

        return text

    @router.message(Command("status"))
    @router.message(F.text == "📊 Статус")
    async def cmd_status(message: Message) -> None:
        """Обработчик команды /status и кнопки 'Статус'."""
        user_id = message.from_user.id
        logger.info(f"Запрос статуса от user_id={user_id}")

        try:
            status_text = await _format_status_message(user_id)
            await message.answer(
                status_text,
                reply_markup=get_main_menu_keyboard(),
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Ошибка при получении статуса: {e}")
            await message.answer(
                f"❌ <b>Ошибка при получении статуса</b>\n\n{str(e)}",
                reply_markup=get_main_menu_keyboard(),
            )

    return router

