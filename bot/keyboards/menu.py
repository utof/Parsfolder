"""Клавиатуры и inline-кнопки для бота."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    """Главное меню бота."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🚀 Запустить парсинг")],
            [KeyboardButton(text="📊 Статус"), KeyboardButton(text="📂 Файлы")],
            [KeyboardButton(text="📋 Логи"), KeyboardButton(text="📅 Расписание")],
            [KeyboardButton(text="⛔ Прервать процесс")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие из меню",
    )
    return keyboard


def get_step_selection_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для выбора шага старта парсинга."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="1️⃣ Сбор компаний и ИНН",
                    callback_data="start_step_1"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="2️⃣ Фильтрация юрлиц",
                    callback_data="start_step_2"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="3️⃣ Парсинг долгов",
                    callback_data="start_step_3"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="4️⃣ Формирование итогового файла",
                    callback_data="start_step_4"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="5️⃣ Парсинг финансовых данных",
                    callback_data="start_step_5"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="cancel_start"
                ),
            ],
        ]
    )
    return keyboard


def get_error_action_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для действий при ошибке."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="▶️ Продолжить",
                    callback_data="continue_pipeline"
                ),
                InlineKeyboardButton(
                    text="🔄 Начать заново",
                    callback_data="restart_pipeline"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⛔ Прервать",
                    callback_data="stop_pipeline"
                ),
            ],
        ]
    )
    return keyboard

