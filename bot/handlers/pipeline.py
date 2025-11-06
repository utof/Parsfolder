"""Handlers для управления пайплайном парсинга."""

from aiogram import F, Router
from aiogram.exceptions import TelegramNetworkError
from aiogram.types import CallbackQuery, Message
from loguru import logger

from bot.keyboards.menu import get_error_action_keyboard, get_main_menu_keyboard, get_step_selection_keyboard
from bot.services.file_manager import FileManager
from bot.services.notification_service import NotificationService
from bot.services.pipeline_orchestrator import PipelineOrchestrator
from storage.database import Database


def create_pipeline_router(
    orchestrator: PipelineOrchestrator,
    notification_service: NotificationService,
    file_manager: FileManager,
) -> Router:
    """Создание router для управления пайплайном."""
    router = Router(name="pipeline")

    @router.message(F.text == "🚀 Запустить парсинг")
    async def handle_start_parsing(message: Message) -> None:
        """Обработчик кнопки 'Запустить парсинг'."""
        user_id = message.from_user.id
        logger.info(f"Запрос на запуск парсинга от user_id={user_id}")

        # Проверяем, нет ли уже активного процесса
        try:
            # Проверяем статус в БД и реальной активности
            is_active = await orchestrator.is_pipeline_active(user_id)
            if is_active:
                state = await orchestrator.get_status(user_id)
                logger.warning(
                    f"Попытка запустить парсинг для user_id={user_id}, "
                    f"но процесс уже выполняется: статус={state.status.value if state else 'unknown'}, "
                    f"шаг={state.current_step}/{state.total_steps if state else 'unknown'}"
                )
                try:
                    await message.answer(
                        "⚠️ <b>У вас уже есть активный процесс парсинга</b>\n\n"
                        f"Текущий статус: {state.status.value if state else 'выполняется'}\n"
                        f"Текущий шаг: {state.current_step}/{state.total_steps if state else '?'}",
                        reply_markup=get_main_menu_keyboard(),
                    )
                except TelegramNetworkError:
                    logger.warning(f"Ошибка сети при отправке сообщения user_id={user_id}")
                return
        except Exception as e:
            logger.error(f"Ошибка при проверке активности парсинга для user_id={user_id}: {e}")

        # Показываем выбор шага
        text = (
            "🚀 <b>Запуск парсинга</b>\n\n"
            "Выберите шаг, с которого начать парсинг:\n\n"
            "1️⃣ Сбор компаний и ИНН\n"
            "2️⃣ Фильтрация юрлиц\n"
            "3️⃣ Парсинг долгов\n"
            "4️⃣ Формирование итогового файла\n"
            "5️⃣ Парсинг финансовых данных"
        )

        try:
            await message.answer(
                text,
                reply_markup=get_step_selection_keyboard(),
            )
        except TelegramNetworkError as e:
            logger.warning(f"Ошибка сети при отправке сообщения user_id={user_id}: {e}")
            # Игнорируем ошибки сети, так как они могут быть временными
        except Exception as e:
            logger.error(f"Неожиданная ошибка при отправке сообщения user_id={user_id}: {e}")

    @router.callback_query(lambda c: c.data and c.data.startswith("start_step_"))
    async def handle_step_selection(callback: CallbackQuery) -> None:
        """Обработчик выбора шага для запуска."""
        user_id = callback.from_user.id
        step_number = int(callback.data.split("_")[-1])

        await callback.answer()

        try:
            # Запускаем пайплайн
            # Уведомление о запуске отправляется автоматически из start_pipeline через notify_start
            await orchestrator.start_pipeline(user_id, start_from_step=step_number)
            
            # Удаляем сообщение с выбором шага, так как уведомление уже отправлено
            await callback.message.delete()
        except ValueError as e:
            await callback.message.edit_text(
                f"❌ <b>Ошибка запуска</b>\n\n{str(e)}",
            )
        except Exception as e:
            logger.error(f"Ошибка при запуске пайплайна: {e}")
            await callback.message.edit_text(
                f"❌ <b>Произошла ошибка при запуске</b>\n\n{str(e)}",
            )

    @router.callback_query(lambda c: c.data == "cancel_start")
    async def handle_cancel_start(callback: CallbackQuery) -> None:
        """Обработчик отмены запуска."""
        await callback.answer("Запуск отменён")
        await callback.message.edit_text(
            "❌ Запуск парсинга отменён",
        )

    @router.message(F.text == "⛔ Прервать процесс")
    async def handle_stop(message: Message) -> None:
        """Обработчик кнопки 'Прервать процесс'."""
        user_id = message.from_user.id
        logger.info(f"Запрос на остановку процесса от user_id={user_id}")

        try:
            state = await orchestrator.get_status(user_id)
            if not state or state.status.value not in ["running", "paused"]:
                try:
                    await message.answer(
                        "ℹ️ <b>Нет активного процесса для остановки</b>",
                        reply_markup=get_main_menu_keyboard(),
                    )
                except TelegramNetworkError:
                    logger.warning(f"Ошибка сети при отправке сообщения user_id={user_id}")
                return

            await orchestrator.stop_pipeline(user_id)
            try:
                await message.answer(
                    "✅ <b>Процесс остановлен</b>\n\nВы можете запустить парсинг заново.",
                    reply_markup=get_main_menu_keyboard(),
                )
            except TelegramNetworkError:
                logger.warning(f"Ошибка сети при отправке сообщения об остановке user_id={user_id}")
        except Exception as e:
            logger.error(f"Ошибка при остановке процесса: {e}")
            await message.answer(
                f"❌ <b>Ошибка при остановке процесса</b>\n\n{str(e)}",
                reply_markup=get_main_menu_keyboard(),
            )

    @router.callback_query(lambda c: c.data == "continue_pipeline")
    async def handle_continue(callback: CallbackQuery) -> None:
        """Обработчик продолжения пайплайна после ошибки."""
        user_id = callback.from_user.id
        await callback.answer()

        try:
            state = await orchestrator.get_status(user_id)
            if not state:
                await callback.message.edit_text(
                    "❌ Нет сохраненного состояния для продолжения",
                )
                return

            # Продолжаем с текущего шага
            state = await orchestrator.continue_from_step(user_id, state.current_step)
            
            await callback.message.edit_text(
                f"✅ <b>Пайплайн продолжен</b>\n\n"
                f"Продолжение с шага: {state.current_step}\n"
                f"Вы будете получать уведомления о прогрессе.",
            )
        except Exception as e:
            logger.error(f"Ошибка при продолжении пайплайна: {e}")
            await callback.message.edit_text(
                f"❌ <b>Ошибка при продолжении</b>\n\n{str(e)}",
            )

    @router.callback_query(lambda c: c.data == "restart_pipeline")
    async def handle_restart(callback: CallbackQuery) -> None:
        """Обработчик перезапуска пайплайна."""
        user_id = callback.from_user.id
        await callback.answer()

        try:
            state = await orchestrator.restart_pipeline(user_id)
            
            await callback.message.edit_text(
                f"🔄 <b>Пайплайн перезапущен</b>\n\n"
                f"Запуск с шага: 1\n"
                f"Всего шагов: {state.total_steps}\n\n"
                f"Вы будете получать уведомления о прогрессе.",
            )
        except Exception as e:
            logger.error(f"Ошибка при перезапуске пайплайна: {e}")
            await callback.message.edit_text(
                f"❌ <b>Ошибка при перезапуске</b>\n\n{str(e)}",
            )

    @router.callback_query(lambda c: c.data == "stop_pipeline")
    async def handle_stop_callback(callback: CallbackQuery) -> None:
        """Обработчик остановки через callback."""
        user_id = callback.from_user.id
        await callback.answer()

        try:
            await orchestrator.stop_pipeline(user_id)
            await callback.message.edit_text(
                "⛔ <b>Процесс остановлен</b>\n\nВы можете запустить парсинг заново.",
            )
        except Exception as e:
            logger.error(f"Ошибка при остановке процесса: {e}")
            await callback.message.edit_text(
                f"❌ <b>Ошибка при остановке</b>\n\n{str(e)}",
            )

    return router

