"""Интеграционные тесты для handlers статуса."""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock
from aiogram.types import Message, User, Chat, Update

from bot.models.pipeline_state import PipelineStatus
from tests.test_helpers import set_message_bot


@pytest.mark.asyncio
async def test_status_command_no_pipeline(
    dispatcher,
    mock_bot,
    sample_user,
):
    """Тест команды /status при отсутствии активного пайплайна."""
    from unittest.mock import AsyncMock
    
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
        text="/status",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    # feed_update возвращает корутину, которую нужно await'ить
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение о статусе через бота
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    text = call_args.kwargs.get("text", "") or str(call_args.args[1] if len(call_args.args) > 1 else "")
    assert "Не запущен" in text or "статус" in text.lower()


@pytest.mark.asyncio
async def test_status_command_with_pipeline(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест команды /status при активном пайплайне."""
    from bot.models.pipeline_state import PipelineState
    from storage.state_repository import StateRepository
    
    # Создаем активное состояние
    from bot.models.pipeline_state import StepInfo, StepStatus
    
    steps = [
        StepInfo(
            number=i,
            name=f"Шаг {i}",
            description=f"Описание шага {i}",
            expected_output=f"file_{i}.xlsx",
            status=StepStatus.RUNNING if i == 2 else (StepStatus.SUCCESS if i < 2 else StepStatus.PENDING),
        )
        for i in range(1, 6)
    ]
    
    state = PipelineState(
        user_id=sample_user["id"],
        status=PipelineStatus.RUNNING,
        current_step=2,
        total_steps=5,
        steps=steps,
        started_at=datetime.now(),
    )
    
    state_repo = StateRepository(orchestrator.db)
    await state_repo.save_state(sample_user["id"], state)
    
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
        text="/status",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    # feed_update возвращает корутину, которую нужно await'ить
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение со статусом через бота
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    text = call_args.kwargs.get("text", "") or str(call_args.args[1] if len(call_args.args) > 1 else "")
    assert "Выполняется" in text or "running" in text.lower()


@pytest.mark.asyncio
async def test_status_button(
    dispatcher,
    mock_bot,
    sample_user,
):
    """Тест кнопки 'Статус'."""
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
        text="📊 Статус",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    update = Update(update_id=1, message=message)
    # feed_update возвращает корутину, которую нужно await'ить
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение через бота
    assert mock_bot.send_message.called

