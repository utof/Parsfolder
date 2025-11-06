"""Handlers для управления расписанием автоматического запуска парсинга."""

from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from loguru import logger

from bot.keyboards.menu import get_main_menu_keyboard
from bot.models.schedule import ScheduleRepeat
from bot.services.scheduler_service import SchedulerService


class ScheduleStates(StatesGroup):
    """Состояния FSM для создания расписания."""

    waiting_for_datetime = State()
    waiting_for_step = State()
    waiting_for_repeat = State()
    waiting_for_name = State()
    confirming = State()


def create_scheduler_router(scheduler_service: SchedulerService) -> Router:
    """Создание router для управления расписанием."""
    router = Router(name="scheduler")

    @router.message(F.text == "📅 Расписание")
    async def handle_schedule_menu(message: Message) -> None:
        """Обработчик кнопки 'Расписание'."""
        user_id = message.from_user.id
        logger.info(f"Открыто меню расписания для user_id={user_id}")

        # Получаем активные расписания пользователя
        schedules = await scheduler_service.get_user_schedules(user_id, active_only=True)

        text = "📅 <b>Управление расписанием</b>\n\n"
        if schedules:
            text += f"📋 <b>Активные расписания ({len(schedules)}):</b>\n"
            for i, sched in enumerate(schedules, 1):
                text += f"\n{i}. {sched.to_human_readable()}\n"
                text += f"   Шаг: {sched.start_from_step}/5\n"
        else:
            text += "📭 <b>Активные расписания не найдены</b>\n"

        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        buttons = [
            [InlineKeyboardButton(text="➕ Создать", callback_data="schedule:create")],
            [
                InlineKeyboardButton(text="📋 Список", callback_data="schedule:list"),
                InlineKeyboardButton(text="🗑️ Удалить", callback_data="schedule:delete"),
            ],
            [InlineKeyboardButton(text="❌ Закрыть", callback_data="schedule:close")],
        ]
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

        await message.answer(text, reply_markup=keyboard)

    @router.callback_query(F.data == "schedule:create")
    async def handle_create_schedule(callback: CallbackQuery, state: FSMContext) -> None:
        """Обработчик начала создания расписания."""
        user_id = callback.from_user.id
        logger.info(f"Начало создания расписания для user_id={user_id}")

        # Проверяем лимит
        count = await scheduler_service.repository.get_count_for_user(user_id)
        if count >= scheduler_service.max_schedules_per_user:
            await callback.answer(
                f"❌ Достигнут лимит расписаний ({scheduler_service.max_schedules_per_user})",
                show_alert=True,
            )
            return

        await callback.answer()

        text = (
            "📅 <b>Создание расписания</b>\n\n"
            "Введите дату и время запуска в формате:\n"
            "<code>ДД.ММ.YYYY ЧЧ:МММ</code>\n\n"
            "Пример: <code>15.11.2025 10:30</code>"
        )

        await callback.message.edit_text(text)
        await state.set_state(ScheduleStates.waiting_for_datetime)
        await state.update_data(user_id=user_id)

    @router.message(ScheduleStates.waiting_for_datetime)
    async def handle_datetime_input(message: Message, state: FSMContext) -> None:
        """Обработчик ввода даты и времени."""
        user_id = message.from_user.id

        try:
            # Парсим дату и время
            date_time_str = message.text.strip()
            next_run_at = datetime.strptime(date_time_str, "%d.%m.%Y %H:%M")

            # Проверяем, что время не в прошлом
            if next_run_at <= datetime.now():
                await message.answer(
                    "⚠️ Время запуска не может быть в прошлом.\n\n"
                    "Введите будущее время в формате <code>ДД.ММ.YYYY ЧЧ:МММ</code>"
                )
                return

            # Сохраняем datetime как ISO string для FSMContext
            await state.update_data(next_run_at=next_run_at.isoformat())

            # Показываем выбор шага
            from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

            buttons = [
                [InlineKeyboardButton(text="1️⃣ Шаг 1", callback_data="schedule_step:1")],
                [InlineKeyboardButton(text="2️⃣ Шаг 2", callback_data="schedule_step:2")],
                [InlineKeyboardButton(text="3️⃣ Шаг 3", callback_data="schedule_step:3")],
                [InlineKeyboardButton(text="4️⃣ Шаг 4", callback_data="schedule_step:4")],
                [InlineKeyboardButton(text="5️⃣ Шаг 5", callback_data="schedule_step:5")],
            ]
            keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

            text = (
                f"✅ Дата/время установлено: {next_run_at.strftime('%d.%m.%Y %H:%M')}\n\n"
                "🚀 <b>Выберите шаг старта парсинга:</b>"
            )

            await message.answer(text, reply_markup=keyboard)
            await state.set_state(ScheduleStates.waiting_for_step)
        except ValueError:
            await message.answer(
                "❌ Неверный формат даты/времени.\n\n"
                "Используйте формат: <code>ДД.ММ.YYYY ЧЧ:МММ</code>\n"
                "Пример: <code>15.11.2025 10:30</code>"
            )

    @router.callback_query(F.data.startswith("schedule_step:"))
    async def handle_step_selection(callback: CallbackQuery, state: FSMContext) -> None:
        """Обработчик выбора шага."""
        step = int(callback.data.split(":")[1])

        await callback.answer()
        await state.update_data(start_from_step=step)

        # Показываем выбор типа повторения
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        buttons = [
            [
                InlineKeyboardButton(
                    text="1️⃣ Одноразово", callback_data="schedule_repeat:once"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📅 Ежедневно", callback_data="schedule_repeat:daily"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📆 Еженедельно", callback_data="schedule_repeat:weekly"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📋 Ежемесячно", callback_data="schedule_repeat:monthly"
                )
            ],
        ]
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

        text = (
            f"✅ Шаг {step} выбран\n\n"
            "<b>Тип повторения:</b>"
        )

        await callback.message.edit_text(text, reply_markup=keyboard)
        await state.set_state(ScheduleStates.waiting_for_repeat)

    @router.callback_query(F.data.startswith("schedule_repeat:"))
    async def handle_repeat_selection(callback: CallbackQuery, state: FSMContext) -> None:
        """Обработчик выбора типа повторения."""
        repeat_type = callback.data.split(":")[1]

        await callback.answer()
        await state.update_data(repeat=repeat_type)

        text = (
            f"✅ Тип повторения: {repeat_type}\n\n"
            "<b>Введите имя для этого расписания</b> (опционально):\n"
            "<code>Ежедневный запуск с шага 2</code>\n\n"
            "Или введите <code>-</code> для пропуска."
        )

        await callback.message.edit_text(text)
        await state.set_state(ScheduleStates.waiting_for_name)

    @router.message(ScheduleStates.waiting_for_name)
    async def handle_name_input(message: Message, state: FSMContext) -> None:
        """Обработчик ввода имени расписания."""
        name = message.text.strip() if message.text.strip() != "-" else None

        data = await state.get_data()

        # Формируем описание расписания
        next_run_at = data["next_run_at"]
        step = data["start_from_step"]
        repeat = data["repeat"]

        repeat_desc_map = {
            "once": "Одноразово",
            "daily": "Ежедневно",
            "weekly": "Еженедельно",
            "monthly": "Ежемесячно",
        }

        text = (
            f"📅 <b>Подтверждение расписания</b>\n\n"
            f"Имя: {name or '(без имени)'}\n"
            f"Первый запуск: {next_run_at.strftime('%d.%m.%Y %H:%M')}\n"
            f"Шаг старта: {step}/5\n"
            f"Тип повторения: {repeat_desc_map.get(repeat, repeat)}\n\n"
            f"✅ <b>Все верно?</b>"
        )

        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        buttons = [
            [
                InlineKeyboardButton(
                    text="✅ Создать", callback_data="schedule_confirm:yes"
                ),
                InlineKeyboardButton(
                    text="❌ Отмена", callback_data="schedule_confirm:no"
                ),
            ]
        ]
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

        await message.answer(text, reply_markup=keyboard)
        await state.update_data(name=name)
        await state.set_state(ScheduleStates.confirming)

    @router.callback_query(F.data == "schedule_confirm:yes")
    async def handle_schedule_confirm(callback: CallbackQuery, state: FSMContext) -> None:
        """Обработчик подтверждения создания расписания."""
        user_id = callback.from_user.id
        data = await state.get_data()

        try:
            # Проверяем что все необходимые данные есть
            if not data or "next_run_at" not in data:
                logger.error(f"FSMContext data потеряна для user_id={user_id}: {data}")
                await callback.answer(
                    "❌ Ошибка: Данные расписания потеряны. Попробуйте создать заново.",
                    show_alert=True,
                )
                await state.clear()
                return

            # Проверяем каждое обязательное поле
            if not data.get("start_from_step"):
                logger.error(f"start_from_step отсутствует: {data}")
                await callback.answer("❌ Ошибка: шаг старта не выбран", show_alert=True)
                return
            
            if not data.get("repeat"):
                logger.error(f"repeat отсутствует: {data}")
                await callback.answer("❌ Ошибка: тип повторения не выбран", show_alert=True)
                return

            # Конвертируем ISO string обратно в datetime
            next_run_at = datetime.fromisoformat(data["next_run_at"])
            await scheduler_service.create_schedule(
                user_id=user_id,
                next_run_at=next_run_at,
                start_from_step=data["start_from_step"],
                repeat=ScheduleRepeat(data["repeat"]),
                name=data.get("name"),
            )

            await callback.answer("✅ Расписание создано!", show_alert=False)
            await callback.message.delete()
            await state.clear()

        except Exception as e:
            logger.error(f"Ошибка при создании расписания: {e}")
            await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)

    @router.callback_query(F.data == "schedule_confirm:no")
    async def handle_schedule_cancel(callback: CallbackQuery, state: FSMContext) -> None:
        """Обработчик отмены создания расписания."""
        await callback.answer("Отменено")
        await callback.message.delete()
        await state.clear()

    @router.callback_query(F.data == "schedule:list")
    async def handle_list_schedules(callback: CallbackQuery) -> None:
        """Обработчик просмотра списка расписаний."""
        user_id = callback.from_user.id
        logger.info(f"Просмотр расписаний для user_id={user_id}")

        schedules = await scheduler_service.get_user_schedules(user_id, active_only=True)

        await callback.answer()

        if not schedules:
            text = "📭 <b>Активные расписания не найдены</b>"
        else:
            text = f"📋 <b>Активные расписания ({len(schedules)}):</b>\n\n"
            for i, sched in enumerate(schedules, 1):
                text += f"{i}. {sched.to_human_readable()}\n"
                text += f"   Шаг: {sched.start_from_step}/5\n"
                text += f"   ID: <code>{sched.id}</code>\n\n"

        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        buttons = [
            [InlineKeyboardButton(text="← Назад", callback_data="schedule:back")]
        ]
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

        await callback.message.edit_text(text, reply_markup=keyboard)

    @router.callback_query(F.data == "schedule:delete")
    async def handle_delete_menu(callback: CallbackQuery) -> None:
        """Обработчик меню удаления расписания."""
        user_id = callback.from_user.id
        schedules = await scheduler_service.get_user_schedules(user_id, active_only=True)

        await callback.answer()

        if not schedules:
            await callback.message.edit_text(
                "📭 <b>Нет расписаний для удаления</b>"
            )
            return

        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        buttons = []
        for sched in schedules[:5]:  # Максимум 5 кнопок
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"🗑️ {sched.to_human_readable()[:30]}",
                        callback_data=f"schedule_delete:{sched.id}",
                    )
                ]
            )

        buttons.append([InlineKeyboardButton(text="← Назад", callback_data="schedule:back")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

        text = "<b>Выберите расписание для удаления:</b>"
        await callback.message.edit_text(text, reply_markup=keyboard)

    @router.callback_query(F.data.startswith("schedule_delete:"))
    async def handle_delete_confirm(callback: CallbackQuery) -> None:
        """Обработчик подтверждения удаления расписания."""
        user_id = callback.from_user.id
        schedule_id = int(callback.data.split(":")[1])

        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        buttons = [
            [
                InlineKeyboardButton(
                    text="✅ Да, удалить", callback_data=f"schedule_delete_confirm:{schedule_id}"
                ),
                InlineKeyboardButton(
                    text="❌ Отмена", callback_data="schedule:back"
                ),
            ]
        ]
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

        await callback.answer()
        await callback.message.edit_text(
            "⚠️ <b>Вы уверены?</b>\n\nЭто действие нельзя отменить!",
            reply_markup=keyboard,
        )

    @router.callback_query(F.data.startswith("schedule_delete_confirm:"))
    async def handle_delete_execute(callback: CallbackQuery) -> None:
        """Обработчик выполнения удаления расписания."""
        user_id = callback.from_user.id
        schedule_id = int(callback.data.split(":")[1])

        try:
            await scheduler_service.delete_schedule(user_id, schedule_id)
            await callback.answer("✅ Расписание удалено")
            await callback.message.delete()
        except Exception as e:
            await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)

    @router.callback_query(F.data.in_(["schedule:back", "schedule:close"]))
    async def handle_back_or_close(callback: CallbackQuery) -> None:
        """Обработчик возврата в меню или закрытия."""
        await callback.answer()
        if callback.data == "schedule:close":
            await callback.message.delete()
        else:
            # Возвращаемся в главное меню расписания
            await handle_schedule_menu(callback.message)

    return router

