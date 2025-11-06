"""Интеграционные тесты для сервисов."""

import pytest
from datetime import datetime
from pathlib import Path

from bot.models.pipeline_state import PipelineStatus
from bot.services.file_manager import FileManager
from bot.services.notification_service import NotificationService


@pytest.mark.asyncio
async def test_file_manager_get_output_files(
    file_manager: FileManager,
    sample_excel_file: Path,
):
    """Тест получения списка выходных файлов."""
    files = file_manager.get_output_files()
    assert len(files) > 0
    assert any(f.name == "test_file.xlsx" for f in files)


@pytest.mark.asyncio
async def test_file_manager_validate_file(
    file_manager: FileManager,
    sample_excel_file: Path,
):
    """Тест валидации файла."""
    is_valid = await file_manager.validate_file(sample_excel_file)
    assert is_valid is True


@pytest.mark.asyncio
async def test_file_manager_get_file_info(
    file_manager: FileManager,
    sample_excel_file: Path,
):
    """Тест получения информации о файле."""
    info = file_manager.get_file_info(sample_excel_file)
    assert "name" in info
    assert "size" in info
    assert "rows" in info
    assert info["rows"] == 2  # Две строки в тестовом файле


@pytest.mark.asyncio
async def test_file_manager_find_file_by_name(
    file_manager: FileManager,
    sample_excel_file: Path,
):
    """Тест поиска файла по имени."""
    found_file = file_manager.find_file_by_name("test_file.xlsx")
    assert found_file is not None
    assert found_file.name == "test_file.xlsx"


@pytest.mark.asyncio
async def test_file_manager_delete_all_files(
    file_manager: FileManager,
    sample_excel_file: Path,
):
    """Тест удаления всех файлов."""
    count = file_manager.delete_all_files()
    assert count > 0
    
    files = file_manager.get_output_files()
    assert len(files) == 0


@pytest.mark.asyncio
async def test_notification_service_notify_start(
    notification_service: NotificationService,
    mock_bot,
    sample_user: dict,
):
    """Тест уведомления о запуске."""
    await notification_service.notify_start(
        user_id=sample_user["id"],
        total_steps=5,
        start_from_step=1,
    )
    
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    assert call_args.kwargs["chat_id"] == sample_user["id"]
    assert "запущен" in call_args.kwargs["text"].lower() or "started" in call_args.kwargs["text"].lower()


@pytest.mark.asyncio
async def test_notification_service_notify_step_success(
    notification_service: NotificationService,
    mock_bot,
    sample_user: dict,
):
    """Тест уведомления об успешном завершении шага."""
    await notification_service.notify_step_success(
        user_id=sample_user["id"],
        step=1,
        total=5,
        filename="test.xlsx",
    )
    
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    assert "завершён" in call_args.kwargs["text"].lower() or "completed" in call_args.kwargs["text"].lower()


@pytest.mark.asyncio
async def test_notification_service_notify_step_error(
    notification_service: NotificationService,
    mock_bot,
    sample_user: dict,
):
    """Тест уведомления об ошибке."""
    await notification_service.notify_step_error(
        user_id=sample_user["id"],
        step=1,
        total=5,
        error="Test error",
        can_continue=True,
    )
    
    assert mock_bot.send_message.called
    call_args = mock_bot.send_message.call_args
    assert "ошибка" in call_args.kwargs["text"].lower() or "error" in call_args.kwargs["text"].lower()


@pytest.mark.asyncio
async def test_notification_service_send_file(
    notification_service: NotificationService,
    mock_bot,
    sample_user: dict,
    sample_excel_file: Path,
):
    """Тест отправки файла."""
    await notification_service.send_file(
        user_id=sample_user["id"],
        file_path=str(sample_excel_file),
    )
    
    assert mock_bot.send_document.called


@pytest.mark.asyncio
async def test_orchestrator_start_pipeline(
    orchestrator,
    sample_user: dict,
):
    """Тест запуска пайплайна."""
    from unittest.mock import patch, AsyncMock
    
    with patch.object(orchestrator, '_execute_pipeline', new_callable=AsyncMock):
        state = await orchestrator.start_pipeline(
            user_id=sample_user["id"],
            start_from_step=1,
        )
        
        assert state is not None
        assert state.user_id == sample_user["id"]
        assert state.current_step == 1
        assert state.total_steps == 5
        assert state.status == PipelineStatus.RUNNING


@pytest.mark.asyncio
async def test_orchestrator_get_status(
    orchestrator,
    sample_user: dict,
):
    """Тест получения статуса пайплайна."""
    from storage.state_repository import StateRepository
    from bot.models.pipeline_state import PipelineState, StepInfo, StepStatus
    from datetime import datetime
    
    # Создаем состояние с правильными параметрами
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
    
    # Получаем статус
    retrieved_state = await orchestrator.get_status(sample_user["id"])
    assert retrieved_state is not None
    assert retrieved_state.user_id == sample_user["id"]
    assert retrieved_state.current_step == 2


@pytest.mark.asyncio
async def test_orchestrator_stop_pipeline(
    orchestrator,
    sample_user: dict,
):
    """Тест остановки пайплайна."""
    from unittest.mock import patch, AsyncMock
    from storage.state_repository import StateRepository
    from bot.models.pipeline_state import PipelineState
    
    # Создаем и запускаем пайплайн
    with patch.object(orchestrator, '_execute_pipeline', new_callable=AsyncMock):
        await orchestrator.start_pipeline(sample_user["id"], start_from_step=1)
    
    # Останавливаем пайплайн
    await orchestrator.stop_pipeline(sample_user["id"])
    
    # Проверяем статус
    state = await orchestrator.get_status(sample_user["id"])
    assert state is None or state.status == PipelineStatus.STOPPED

