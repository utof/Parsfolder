"""Handlers для скачивания файлов и логов."""

from pathlib import Path

from aiogram import F, Router
from aiogram.types import CallbackQuery, FSInputFile, Message
from loguru import logger

from bot.keyboards.menu import get_main_menu_keyboard
from bot.services.file_manager import FileManager
from bot.services.notification_service import NotificationService


def create_download_router(
    file_manager: FileManager,
    notification_service: NotificationService,
) -> Router:
    """Создание router для скачивания файлов."""
    router = Router(name="download")

    @router.message(F.text == "📂 Файлы")
    async def handle_files(message: Message) -> None:
        """Обработчик кнопки 'Файлы'."""
        user_id = message.from_user.id
        logger.info(f"Запрос списка файлов от user_id={user_id}")

        files = file_manager.get_output_files()
        
        if not files:
            await message.answer(
                "📂 <b>Файлы не найдены</b>\n\n"
                "Файлы появятся после выполнения парсинга.",
                reply_markup=get_main_menu_keyboard(),
            )
            return

        text = file_manager.format_file_list(files, max_files=10)
        keyboard = file_manager.create_file_download_keyboard(files, max_files=10, show_delete_all=True)
        await message.answer(
            text + "\n\n<i>Нажмите на кнопку для скачивания файла</i>",
            reply_markup=keyboard,
        )

    @router.message(F.text == "📋 Логи")
    async def handle_logs(message: Message) -> None:
        """Обработчик кнопки 'Логи'."""
        user_id = message.from_user.id
        logger.info(f"Запрос списка логов от user_id={user_id}")

        # Получаем логи пайплайна пользователя
        logs = file_manager.get_pipeline_logs(user_id=user_id)
        
        if not logs:
            # Если нет логов пользователя, показываем все логи
            logs = file_manager.get_log_files()

        if not logs:
            await message.answer(
                "📋 <b>Лог-файлы не найдены</b>\n\n"
                "Логи появятся после выполнения парсинга.",
                reply_markup=get_main_menu_keyboard(),
            )
            return

        text = file_manager.format_log_list(logs, max_logs=10)
        keyboard = file_manager.create_log_download_keyboard(logs, max_logs=10, show_delete_all=True)
        await message.answer(
            text + "\n\n<i>Нажмите на кнопку для скачивания лог-файла</i>",
            reply_markup=keyboard,
        )

    @router.message(lambda m: m.text and m.text.startswith("/download"))
    async def handle_download_command(message: Message) -> None:
        """Обработчик команды /download <имя_файла>."""
        user_id = message.from_user.id
        parts = message.text.split(maxsplit=1)
        
        if len(parts) < 2:
            await message.answer(
                "❌ <b>Использование:</b> /download &lt;имя_файла&gt;\n\n"
                "Пример: /download filtered_companies.xlsx",
            )
            return

        filename = parts[1].strip()
        filepath = file_manager.find_file_by_name(filename)

        if not filepath:
            await message.answer(
                f"❌ <b>Файл не найден:</b> {filename}\n\n"
                "Используйте кнопку '📂 Файлы' для просмотра доступных файлов.",
            )
            return

        try:
            # Валидация файла
            is_valid = await file_manager.validate_file(filepath)
            if not is_valid:
                await message.answer(
                    f"⚠️ <b>Файл поврежден или пуст:</b> {filename}",
                )
                return

            # Отправляем файл
            file = FSInputFile(filepath)
            file_info = file_manager.get_file_info(filepath)
            
            caption = (
                f"📎 <b>{filepath.name}</b>\n\n"
                f"📊 Размер: {file_info.get('size_mb', 0)} МБ\n"
            )
            
            if "rows" in file_info:
                caption += f"📋 Строк: {file_info['rows']}\n"
                caption += f"📊 Колонок: {file_info['columns']}"

            await message.answer_document(
                document=file,
                caption=caption,
            )
            logger.info(f"Файл {filename} отправлен user_id={user_id}")
        except Exception as e:
            logger.error(f"Ошибка при отправке файла {filename}: {e}")
            await message.answer(
                f"❌ <b>Ошибка при отправке файла</b>\n\n{str(e)}",
            )

    @router.message(lambda m: m.text and m.text.startswith("/log"))
    async def handle_log_command(message: Message) -> None:
        """Обработчик команды /log <имя_лога>."""
        user_id = message.from_user.id
        parts = message.text.split(maxsplit=1)
        
        if len(parts) < 2:
            await message.answer(
                "❌ <b>Использование:</b> /log &lt;имя_лога&gt;\n\n"
                "Пример: /log pipeline_123456789_20250106_120000.log",
            )
            return

        logname = parts[1].strip()
        logpath = file_manager.log_dir / logname

        if not logpath.exists():
            await message.answer(
                f"❌ <b>Лог-файл не найден:</b> {logname}\n\n"
                "Используйте кнопку '📋 Логи' для просмотра доступных логов.",
            )
            return

        try:
            # Отправляем лог-файл
            file = FSInputFile(logpath)
            file_info = file_manager.get_file_info(logpath)
            
            caption = (
                f"📋 <b>{logpath.name}</b>\n\n"
                f"📊 Размер: {file_info.get('size_mb', 0)} МБ"
            )

            await message.answer_document(
                document=file,
                caption=caption,
            )
            logger.info(f"Лог {logname} отправлен user_id={user_id}")
        except Exception as e:
            logger.error(f"Ошибка при отправке лога {logname}: {e}")
            await message.answer(
                f"❌ <b>Ошибка при отправке лога</b>\n\n{str(e)}",
            )

    @router.callback_query(F.data.startswith("download_file:"))
    async def handle_file_download_callback(callback: CallbackQuery) -> None:
        """Обработчик callback для скачивания Excel-файла."""
        user_id = callback.from_user.id
        filename = callback.data.replace("download_file:", "", 1)
        filepath = file_manager.find_file_by_name(filename)

        await callback.answer()

        if not filepath:
            await callback.message.answer(
                f"❌ <b>Файл не найден:</b> {filename}",
            )
            return

        try:
            # Валидация файла
            is_valid = await file_manager.validate_file(filepath)
            if not is_valid:
                await callback.message.answer(
                    f"⚠️ <b>Файл поврежден или пуст:</b> {filename}",
                )
                return

            # Отправляем файл
            file = FSInputFile(filepath)
            file_info = file_manager.get_file_info(filepath)
            
            caption = (
                f"📎 <b>{filepath.name}</b>\n\n"
                f"📊 Размер: {file_info.get('size_mb', 0)} МБ\n"
            )
            
            if "rows" in file_info:
                caption += f"📋 Строк: {file_info['rows']}\n"
                caption += f"📊 Колонок: {file_info['columns']}"

            await callback.message.answer_document(
                document=file,
                caption=caption,
            )
            logger.info(f"Файл {filename} отправлен user_id={user_id} через callback")
        except Exception as e:
            logger.error(f"Ошибка при отправке файла {filename}: {e}")
            await callback.message.answer(
                f"❌ <b>Ошибка при отправке файла</b>\n\n{str(e)}",
            )

    @router.callback_query(F.data.startswith("download_log:"))
    async def handle_log_download_callback(callback: CallbackQuery) -> None:
        """Обработчик callback для скачивания лог-файла."""
        user_id = callback.from_user.id
        logname = callback.data.replace("download_log:", "", 1)
        logpath = file_manager.log_dir / logname

        await callback.answer()

        if not logpath.exists():
            await callback.message.answer(
                f"❌ <b>Лог-файл не найден:</b> {logname}",
            )
            return

        try:
            # Отправляем лог-файл
            file = FSInputFile(logpath)
            file_info = file_manager.get_file_info(logpath)
            
            caption = (
                f"📋 <b>{logpath.name}</b>\n\n"
                f"📊 Размер: {file_info.get('size_mb', 0)} МБ"
            )

            await callback.message.answer_document(
                document=file,
                caption=caption,
            )
            logger.info(f"Лог {logname} отправлен user_id={user_id} через callback")
        except Exception as e:
            logger.error(f"Ошибка при отправке лога {logname}: {e}")
            await callback.message.answer(
                f"❌ <b>Ошибка при отправке лога</b>\n\n{str(e)}",
            )

    @router.callback_query(F.data == "delete_all_logs_confirm")
    async def handle_delete_all_logs_confirm(callback: CallbackQuery) -> None:
        """Обработчик подтверждения удаления всех логов."""
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
        
        user_id = callback.from_user.id
        logger.info(f"Запрос на удаление всех логов от user_id={user_id}")
        
        # Создаем клавиатуру подтверждения
        confirm_keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Да, удалить все",
                        callback_data="delete_all_logs_execute"
                    ),
                    InlineKeyboardButton(
                        text="❌ Отмена",
                        callback_data="delete_all_logs_cancel"
                    ),
                ],
            ]
        )
        
        await callback.answer()
        await callback.message.edit_text(
            "⚠️ <b>Подтверждение удаления</b>\n\n"
            "Вы уверены, что хотите удалить <b>все</b> лог-файлы?\n\n"
            "Это действие нельзя отменить!",
            reply_markup=confirm_keyboard,
        )

    @router.callback_query(F.data == "delete_all_logs_execute")
    async def handle_delete_all_logs_execute(callback: CallbackQuery) -> None:
        """Обработчик выполнения удаления всех логов."""
        user_id = callback.from_user.id
        logger.info(f"Удаление всех логов от user_id={user_id}")
        
        await callback.answer()
        
        try:
            count = file_manager.delete_all_logs()
            if count > 0:
                await callback.message.edit_text(
                    f"✅ <b>Удалено лог-файлов: {count}</b>\n\n"
                    "Все лог-файлы успешно удалены.",
                    reply_markup=None,
                )
                logger.info(f"Удалено {count} лог-файлов по запросу user_id={user_id}")
            else:
                await callback.message.edit_text(
                    "ℹ️ <b>Лог-файлы не найдены</b>\n\n"
                    "Нечего удалять.",
                    reply_markup=None,
                )
        except Exception as e:
            logger.error(f"Ошибка при удалении всех логов: {e}")
            await callback.message.edit_text(
                f"❌ <b>Ошибка при удалении логов</b>\n\n{str(e)}",
                reply_markup=None,
            )

    @router.callback_query(F.data == "delete_all_logs_cancel")
    async def handle_delete_all_logs_cancel(callback: CallbackQuery) -> None:
        """Обработчик отмены удаления всех логов."""
        user_id = callback.from_user.id
        logger.info(f"Отмена удаления всех логов от user_id={user_id}")
        
        await callback.answer("Отменено", show_alert=False)
        
        # Возвращаемся к списку логов
        logs = file_manager.get_pipeline_logs(user_id=user_id)
        if not logs:
            logs = file_manager.get_log_files()
        
        if logs:
            text = file_manager.format_log_list(logs, max_logs=10)
            keyboard = file_manager.create_log_download_keyboard(logs, max_logs=10, show_delete_all=True)
            await callback.message.edit_text(
                text + "\n\n<i>Нажмите на кнопку для скачивания лог-файла</i>",
                reply_markup=keyboard,
            )
        else:
            await callback.message.edit_text(
                "📋 <b>Лог-файлы не найдены</b>\n\n"
                "Логи появятся после выполнения парсинга.",
                reply_markup=None,
            )

    @router.callback_query(F.data == "delete_all_files_confirm")
    async def handle_delete_all_files_confirm(callback: CallbackQuery) -> None:
        """Обработчик подтверждения удаления всех файлов."""
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
        
        user_id = callback.from_user.id
        logger.info(f"Запрос на удаление всех файлов от user_id={user_id}")
        
        # Создаем клавиатуру подтверждения
        confirm_keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Да, удалить все",
                        callback_data="delete_all_files_execute"
                    ),
                    InlineKeyboardButton(
                        text="❌ Отмена",
                        callback_data="delete_all_files_cancel"
                    ),
                ],
            ]
        )
        
        await callback.answer()
        await callback.message.edit_text(
            "⚠️ <b>Подтверждение удаления</b>\n\n"
            "Вы уверены, что хотите удалить <b>все</b> Excel-файлы?\n\n"
            "Это действие нельзя отменить!",
            reply_markup=confirm_keyboard,
        )

    @router.callback_query(F.data == "delete_all_files_execute")
    async def handle_delete_all_files_execute(callback: CallbackQuery) -> None:
        """Обработчик выполнения удаления всех файлов."""
        user_id = callback.from_user.id
        logger.info(f"Удаление всех файлов от user_id={user_id}")
        
        await callback.answer()
        
        try:
            count = file_manager.delete_all_files()
            if count > 0:
                await callback.message.edit_text(
                    f"✅ <b>Удалено файлов: {count}</b>\n\n"
                    "Все Excel-файлы успешно удалены.",
                    reply_markup=None,
                )
                logger.info(f"Удалено {count} файлов по запросу user_id={user_id}")
            else:
                await callback.message.edit_text(
                    "ℹ️ <b>Файлы не найдены</b>\n\n"
                    "Нечего удалять.",
                    reply_markup=None,
                )
        except Exception as e:
            logger.error(f"Ошибка при удалении всех файлов: {e}")
            await callback.message.edit_text(
                f"❌ <b>Ошибка при удалении файлов</b>\n\n{str(e)}",
                reply_markup=None,
            )

    @router.callback_query(F.data == "delete_all_files_cancel")
    async def handle_delete_all_files_cancel(callback: CallbackQuery) -> None:
        """Обработчик отмены удаления всех файлов."""
        user_id = callback.from_user.id
        logger.info(f"Отмена удаления всех файлов от user_id={user_id}")
        
        await callback.answer("Отменено", show_alert=False)
        
        # Возвращаемся к списку файлов
        files = file_manager.get_output_files()
        
        if files:
            text = file_manager.format_file_list(files, max_files=10)
            keyboard = file_manager.create_file_download_keyboard(files, max_files=10, show_delete_all=True)
            await callback.message.edit_text(
                text + "\n\n<i>Нажмите на кнопку для скачивания файла</i>",
                reply_markup=keyboard,
            )
        else:
            await callback.message.edit_text(
                "📂 <b>Файлы не найдены</b>\n\n"
                "Файлы появятся после выполнения парсинга.",
                reply_markup=None,
            )

    return router

