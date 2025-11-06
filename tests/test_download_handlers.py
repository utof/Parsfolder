"""Интеграционные тесты для handlers скачивания файлов."""

import pytest
from pathlib import Path
from aiogram.types import Message, User, Chat, Update

from tests.test_helpers import set_message_bot, set_callback_bot


@pytest.mark.asyncio
async def test_files_button_empty(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
):
    """Тест кнопки 'Файлы' при отсутствии файлов."""
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
        text="📂 Файлы",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение о пустом списке
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    assert "не найдены" in call_args.kwargs["text"].lower() or "не найдены" in call_args.kwargs["text"]


@pytest.mark.asyncio
async def test_files_button_with_files(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
    sample_excel_file,
):
    """Тест кнопки 'Файлы' при наличии файлов."""
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
        text="📂 Файлы",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение со списком файлов
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    assert "test_file.xlsx" in call_args.kwargs["text"] or "файлов" in call_args.kwargs["text"].lower()


@pytest.mark.asyncio
async def test_download_command_success(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
    sample_excel_file,
):
    """Тест команды /download при успешном скачивании."""
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
        text=f"/download {sample_excel_file.name}",
    )
    
    update = Update(update_id=1, message=message)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что был отправлен файл
    assert mock_bot.send_document.called or mock_bot.answer_document.called


@pytest.mark.asyncio
async def test_download_command_file_not_found(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
):
    """Тест команды /download при отсутствии файла."""
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
        text="/download nonexistent_file.xlsx",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение об ошибке
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    assert "не найден" in call_args.kwargs["text"].lower() or "not found" in call_args.kwargs["text"].lower()


@pytest.mark.asyncio
async def test_download_file_callback(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
    sample_excel_file,
):
    """Тест callback для скачивания файла."""
    from aiogram.types import CallbackQuery, User, Chat, Message, Update
    
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
    )
    callback = CallbackQuery(
        id="1",
        from_user=user,
        message=message,
        data=f"download_file:{sample_excel_file.name}",
        chat_instance="test",
    )
    
    # Устанавливаем бота в callback
    set_callback_bot(callback, mock_bot)
    
    update = Update(update_id=1, callback_query=callback)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что был отправлен файл
    assert mock_bot.send_document.called or mock_bot.answer_document.called


@pytest.mark.asyncio
async def test_logs_button(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
):
    """Тест кнопки 'Логи'."""
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
        text="📋 Логи",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение
    assert mock_bot.send_message.called


@pytest.mark.asyncio
async def test_delete_all_files_callback(
    dispatcher,
    mock_bot,
    sample_user,
    file_manager,
    sample_excel_file,
):
    """Тест callback для удаления всех файлов."""
    from aiogram.types import CallbackQuery, User, Chat, Message, Update
    
    user = User(
        id=sample_user["id"],
        is_bot=False,
        first_name=sample_user["first_name"],
        username=sample_user.get("username"),
    )
    chat = Chat(id=sample_user["id"], type="private")
    message = Message(
        message_id=1,
        date=1234567890,
        chat=chat,
        from_user=user,
    )
    
    # Сначала подтверждение
    callback = CallbackQuery(
        id="1",
        from_user=user,
        message=message,
        data="delete_all_files_confirm",
        chat_instance="test",
    )
    set_callback_bot(callback, mock_bot)
    update = Update(update_id=1, callback_query=callback)
    await dispatcher.feed_update(mock_bot, update)
    
    # Затем выполнение
    callback = CallbackQuery(
        id="2",
        from_user=user,
        message=message,
        data="delete_all_files_execute",
        chat_instance="test",
    )
    set_callback_bot(callback, mock_bot)
    update = Update(update_id=2, callback_query=callback)
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что файлы удалены
    files = file_manager.get_output_files()
    assert len(files) == 0

