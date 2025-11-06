"""Интеграционные тесты для handlers пайплайна."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram.types import Message, User, Chat

from bot.models.pipeline_state import PipelineStatus
from tests.test_helpers import set_message_bot, set_callback_bot


@pytest.mark.asyncio
async def test_start_parsing_handler(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест обработчика запуска парсинга."""
    from aiogram.types import Update
    
    # Мокаем get_status, чтобы вернуть None (нет активного процесса)
    with patch.object(orchestrator, 'get_status', new_callable=AsyncMock, return_value=None):
        # Создаем объект сообщения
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
            text="🚀 Запустить парсинг",
        )
        
        # Устанавливаем бота в сообщение
        set_message_bot(message, mock_bot)
        
        # Создаем Update объект
        update = Update(update_id=1, message=message)
        
        # Обрабатываем update (feed_update возвращает корутину)
        await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено сообщение через бота
    assert mock_bot.send_message.called


@pytest.mark.asyncio
async def test_start_parsing_with_active_pipeline(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест запуска парсинга при активном процессе."""
    from bot.models.pipeline_state import PipelineState, PipelineStatus
    from aiogram.types import Message, User, Chat, Update
    
    # Создаем активное состояние пайплайна
    from bot.models.pipeline_state import StepInfo, StepStatus
    from datetime import datetime
    
    steps = [
        StepInfo(
            number=i,
            name=f"Шаг {i}",
            description=f"Описание шага {i}",
            expected_output=f"file_{i}.xlsx",
            status=StepStatus.PENDING if i > 1 else StepStatus.SUCCESS,
        )
        for i in range(1, 6)
    ]
    
    state = PipelineState(
        user_id=sample_user["id"],
        status=PipelineStatus.RUNNING,
        current_step=1,
        total_steps=5,
        steps=steps,
        started_at=datetime.now(),
    )
    
    # Сохраняем состояние
    from storage.state_repository import StateRepository
    state_repo = StateRepository(orchestrator.db)
    await state_repo.save_state(sample_user["id"], state)
    
    # Создаем объект сообщения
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
        text="🚀 Запустить парсинг",
    )
    
    # Устанавливаем бота в сообщение
    set_message_bot(message, mock_bot)
    
    # Создаем Update объект
    update = Update(update_id=1, message=message)
    
    # Выполняем обработку
    await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что было отправлено предупреждение через бота
    assert mock_bot.send_message.called


@pytest.mark.asyncio
async def test_stop_pipeline_handler(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест обработчика остановки пайплайна."""
    from bot.models.pipeline_state import PipelineState, PipelineStatus
    from storage.state_repository import StateRepository
    from aiogram.types import Message, User, Chat, Update
    
    # Создаем активное состояние
    from bot.models.pipeline_state import StepInfo, StepStatus
    from datetime import datetime
    
    steps = [
        StepInfo(
            number=i,
            name=f"Шаг {i}",
            description=f"Описание шага {i}",
            expected_output=f"file_{i}.xlsx",
            status=StepStatus.PENDING if i > 2 else StepStatus.SUCCESS,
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
    
    # Запускаем пайплайн (мокаем выполнение шагов)
    with patch.object(orchestrator, '_execute_pipeline', new_callable=AsyncMock):
        await orchestrator.start_pipeline(sample_user["id"], start_from_step=1)
    
    # Создаем объект сообщения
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
        text="⛔ Прервать процесс",
    )
    
    # Создаем Update объект
    update = Update(update_id=1, message=message)
    
    # Выполняем обработку остановки
    result = dispatcher.feed_update(mock_bot, update)
    if result is not None:
        await result
    
    # Проверяем, что процесс остановлен
    final_state = await orchestrator.get_status(sample_user["id"])
    assert final_state is None or final_state.status == PipelineStatus.STOPPED


@pytest.mark.asyncio
async def test_step_selection_callback(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест обработчика выбора шага."""
    from aiogram.types import CallbackQuery, User, Chat, Message, Update
    
    # Мокаем выполнение пайплайна
    with patch.object(orchestrator, '_execute_pipeline', new_callable=AsyncMock):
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
            data="start_step_1",
            chat_instance="test",
        )
        
        # Устанавливаем бота в callback
        set_callback_bot(callback, mock_bot)
        
        # Создаем Update объект
        update = Update(update_id=1, callback_query=callback)
        
        await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что пайплайн запущен
    state = await orchestrator.get_status(sample_user["id"])
    assert state is not None


@pytest.mark.asyncio
async def test_continue_pipeline_callback(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест обработчика продолжения пайплайна."""
    from bot.models.pipeline_state import PipelineState, PipelineStatus
    from storage.state_repository import StateRepository
    from aiogram.types import CallbackQuery, User, Chat, Message, Update
    
    # Создаем состояние с ошибкой
    from bot.models.pipeline_state import StepInfo, StepStatus
    from datetime import datetime
    
    steps = [
        StepInfo(
            number=i,
            name=f"Шаг {i}",
            description=f"Описание шага {i}",
            expected_output=f"file_{i}.xlsx",
            status=StepStatus.ERROR if i == 2 else (StepStatus.SUCCESS if i < 2 else StepStatus.PENDING),
        )
        for i in range(1, 6)
    ]
    
    state = PipelineState(
        user_id=sample_user["id"],
        status=PipelineStatus.FAILED,
        current_step=2,
        total_steps=5,
        steps=steps,
        started_at=datetime.now(),
    )
    
    state_repo = StateRepository(orchestrator.db)
    await state_repo.save_state(sample_user["id"], state)
    
    # Мокаем выполнение пайплайна
    with patch.object(orchestrator, '_execute_pipeline', new_callable=AsyncMock):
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
            data="continue_pipeline",
            chat_instance="test",
        )
        
        # Устанавливаем бота в callback
        set_callback_bot(callback, mock_bot)
        
        # Создаем Update объект
        update = Update(update_id=1, callback_query=callback)
        
        await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что состояние обновлено
    updated_state = await orchestrator.get_status(sample_user["id"])
    assert updated_state.status == PipelineStatus.RUNNING


@pytest.mark.asyncio
async def test_restart_pipeline_callback(
    dispatcher,
    mock_bot,
    sample_user,
    orchestrator,
):
    """Тест обработчика перезапуска пайплайна."""
    from bot.models.pipeline_state import PipelineState, PipelineStatus
    from storage.state_repository import StateRepository
    from aiogram.types import CallbackQuery, User, Chat, Message, Update
    
    # Создаем состояние
    from bot.models.pipeline_state import StepInfo, StepStatus
    from datetime import datetime
    
    steps = [
        StepInfo(
            number=i,
            name=f"Шаг {i}",
            description=f"Описание шага {i}",
            expected_output=f"file_{i}.xlsx",
            status=StepStatus.ERROR if i == 3 else (StepStatus.SUCCESS if i < 3 else StepStatus.PENDING),
        )
        for i in range(1, 6)
    ]
    
    state = PipelineState(
        user_id=sample_user["id"],
        status=PipelineStatus.FAILED,
        current_step=3,
        total_steps=5,
        steps=steps,
        started_at=datetime.now(),
    )
    
    state_repo = StateRepository(orchestrator.db)
    await state_repo.save_state(sample_user["id"], state)
    
    # Мокаем выполнение пайплайна
    with patch.object(orchestrator, '_execute_pipeline', new_callable=AsyncMock):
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
            data="restart_pipeline",
            chat_instance="test",
        )
        
        # Устанавливаем бота в callback
        set_callback_bot(callback, mock_bot)
        
        # Создаем Update объект
        update = Update(update_id=1, callback_query=callback)
        
        await dispatcher.feed_update(mock_bot, update)
    
    # Проверяем, что пайплайн перезапущен с шага 1
    updated_state = await orchestrator.get_status(sample_user["id"])
    assert updated_state.current_step == 1
    assert updated_state.status == PipelineStatus.RUNNING

