"""Модель результата выполнения шага."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ExecutionResult:
    """Результат выполнения шага пайплайна."""

    success: bool
    output_file: Optional[str] = None
    error_message: Optional[str] = None
    traceback: Optional[str] = None

    def to_dict(self) -> dict:
        """Преобразование в словарь."""
        return {
            "success": self.success,
            "output_file": self.output_file,
            "error_message": self.error_message,
            "traceback": self.traceback,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ExecutionResult":
        """Создание из словаря."""
        return cls(
            success=data.get("success", False),
            output_file=data.get("output_file"),
            error_message=data.get("error_message"),
            traceback=data.get("traceback"),
        )

