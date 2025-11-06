"""Модели расписания для автоматического запуска парсинга."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Dict, Any


class ScheduleRepeat(Enum):
    """Типы повторений расписания."""

    ONCE = "once"  # Одноразовый запуск
    DAILY = "daily"  # Ежедневно
    WEEKLY = "weekly"  # Еженедельно
    MONTHLY = "monthly"  # Ежемесячно


@dataclass
class Schedule:
    """Модель расписания."""

    user_id: int
    next_run_at: datetime
    start_from_step: int = 1
    repeat: ScheduleRepeat = ScheduleRepeat.ONCE
    repeat_config: Optional[Dict[str, Any]] = None
    is_active: bool = True
    name: Optional[str] = None
    id: Optional[int] = None
    created_at: Optional[datetime] = field(default_factory=datetime.now)
    last_run_at: Optional[datetime] = None

    def get_next_run_time(self) -> datetime:
        """Вычисляет следующее время запуска на основе типа повторения."""
        if self.repeat == ScheduleRepeat.ONCE:
            return self.next_run_at

        if self.repeat == ScheduleRepeat.DAILY:
            # Ежедневно в то же время
            return self.next_run_at + timedelta(days=1)

        if self.repeat == ScheduleRepeat.WEEKLY:
            # Еженедельно в тот же день недели
            return self.next_run_at + timedelta(weeks=1)

        if self.repeat == ScheduleRepeat.MONTHLY:
            # Ежемесячно в то же число
            next_month = self.next_run_at.month + 1
            next_year = self.next_run_at.year
            if next_month > 12:
                next_month = 1
                next_year += 1
            try:
                return datetime(
                    next_year,
                    next_month,
                    self.next_run_at.day,
                    self.next_run_at.hour,
                    self.next_run_at.minute,
                )
            except ValueError:
                # Если дня не существует в месяце, берем последний день
                import calendar

                last_day = calendar.monthrange(next_year, next_month)[1]
                return datetime(
                    next_year,
                    next_month,
                    last_day,
                    self.next_run_at.hour,
                    self.next_run_at.minute,
                )

        return self.next_run_at

    def to_human_readable(self) -> str:
        """Возвращает человекочитаемое описание расписания."""
        time_str = self.next_run_at.strftime("%H:%M")
        date_str = self.next_run_at.strftime("%d.%m.%Y")

        if self.repeat == ScheduleRepeat.ONCE:
            return f"Одноразово: {date_str} в {time_str}"
        elif self.repeat == ScheduleRepeat.DAILY:
            return f"Ежедневно в {time_str}"
        elif self.repeat == ScheduleRepeat.WEEKLY:
            weekdays = {
                0: "понедельник",
                1: "вторник",
                2: "среду",
                3: "четверг",
                4: "пятницу",
                5: "субботу",
                6: "воскресенье",
            }
            weekday = weekdays.get(self.next_run_at.weekday(), "неизвестный день")
            return f"Каждый {weekday} в {time_str}"
        elif self.repeat == ScheduleRepeat.MONTHLY:
            return f"Ежемесячно {self.next_run_at.day} числа в {time_str}"

        return f"{date_str} в {time_str}"

    def to_dict(self) -> Dict[str, Any]:
        """Преобразование в словарь."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "next_run_at": self.next_run_at.isoformat(),
            "start_from_step": self.start_from_step,
            "repeat": self.repeat.value,
            "repeat_config": self.repeat_config,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_run_at": self.last_run_at.isoformat() if self.last_run_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Schedule":
        """Создание из словаря."""
        # Конвертируем next_run_at если он строка
        next_run_at_raw = data["next_run_at"]
        if isinstance(next_run_at_raw, str):
            next_run_at = datetime.fromisoformat(next_run_at_raw)
        elif isinstance(next_run_at_raw, datetime):
            next_run_at = next_run_at_raw
        else:
            raise ValueError(f"Неожиданный тип для next_run_at: {type(next_run_at_raw)}")
        
        # Конвертируем created_at если он строка
        created_at_raw = data.get("created_at")
        created_at = None
        if created_at_raw:
            if isinstance(created_at_raw, str):
                created_at = datetime.fromisoformat(created_at_raw)
            elif isinstance(created_at_raw, datetime):
                created_at = created_at_raw
        
        # Конвертируем last_run_at если он строка
        last_run_at_raw = data.get("last_run_at")
        last_run_at = None
        if last_run_at_raw:
            if isinstance(last_run_at_raw, str):
                last_run_at = datetime.fromisoformat(last_run_at_raw)
            elif isinstance(last_run_at_raw, datetime):
                last_run_at = last_run_at_raw
        
        return cls(
            id=data.get("id"),
            user_id=data["user_id"],
            name=data.get("name"),
            next_run_at=next_run_at,
            start_from_step=data.get("start_from_step", 1),
            repeat=ScheduleRepeat(data.get("repeat", "once")),
            repeat_config=data.get("repeat_config"),
            is_active=data.get("is_active", True),
            created_at=created_at,
            last_run_at=last_run_at,
        )

