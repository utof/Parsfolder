"""Модели для состояния пайплайна."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class PipelineStatus(Enum):
    """Статус пайплайна."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class StepStatus(Enum):
    """Статус шага."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class StepInfo:
    """Информация о шаге пайплайна."""

    number: int
    name: str
    description: str
    expected_output: str
    status: StepStatus = StepStatus.PENDING
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        """Преобразование в словарь для сериализации."""
        return {
            "number": self.number,
            "name": self.name,
            "description": self.description,
            "expected_output": self.expected_output,
            "status": self.status.value,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "StepInfo":
        """Создание из словаря."""
        step = cls(
            number=data["number"],
            name=data["name"],
            description=data["description"],
            expected_output=data["expected_output"],
            status=StepStatus(data.get("status", "pending")),
            error_message=data.get("error_message"),
        )
        if data.get("started_at"):
            step.started_at = datetime.fromisoformat(data["started_at"])
        if data.get("completed_at"):
            step.completed_at = datetime.fromisoformat(data["completed_at"])
        return step


@dataclass
class PipelineState:
    """Состояние пайплайна."""

    user_id: int
    status: PipelineStatus
    current_step: int
    total_steps: int
    steps: List[StepInfo]
    started_at: datetime
    completed_at: Optional[datetime] = None
    log_file: Optional[str] = None

    def get_progress_percentage(self) -> float:
        """Получение процента выполнения."""
        completed = sum(1 for s in self.steps if s.status == StepStatus.SUCCESS)
        return (completed / self.total_steps) * 100 if self.total_steps > 0 else 0.0

    def get_eta_minutes(self) -> Optional[int]:
        """Оценка времени до завершения в минутах."""
        completed_steps = [
            s for s in self.steps if s.status == StepStatus.SUCCESS and s.started_at and s.completed_at
        ]
        if not completed_steps:
            return None

        total_time = sum(
            (s.completed_at - s.started_at).total_seconds() for s in completed_steps
        )
        avg_time_per_step = total_time / len(completed_steps)
        remaining_steps = self.total_steps - self.current_step + 1

        return int((avg_time_per_step * remaining_steps) / 60)

    def get_current_step_info(self) -> Optional[StepInfo]:
        """Получение информации о текущем шаге."""
        for step in self.steps:
            if step.number == self.current_step:
                return step
        return None

    def to_dict(self) -> dict:
        """Преобразование в словарь для сериализации."""
        return {
            "user_id": self.user_id,
            "status": self.status.value,
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "steps": [step.to_dict() for step in self.steps],
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "log_file": self.log_file,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PipelineState":
        """Создание из словаря."""
        # Обработка steps - может быть список словарей или объектов StepInfo
        steps = []
        for s in data.get("steps", []):
            if isinstance(s, dict):
                steps.append(StepInfo.from_dict(s))
            elif isinstance(s, StepInfo):
                steps.append(s)
            else:
                # Пропускаем неправильные элементы
                continue
        
        return cls(
            user_id=data["user_id"],
            status=PipelineStatus(data.get("status", "idle")),
            current_step=data.get("current_step", 1),
            total_steps=data.get("total_steps", 5),
            steps=steps,
            started_at=datetime.fromisoformat(data["started_at"]),
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            log_file=data.get("log_file"),
        )

