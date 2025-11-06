"""Перехват stdout/stderr и запись в лог-файл."""

import io
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

from loguru import logger


class LogCapturer:
    """Класс для перехвата stdout/stderr и записи в файл."""

    def __init__(self, log_file: Path, max_size_mb: int = 50):
        """Инициализация перехватчика логов."""
        self.log_file = Path(log_file)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr
        self.log_buffer = io.StringIO()
        self.file_handle: Optional[io.TextIOWrapper] = None
        self._is_capturing = False

    def start(self) -> None:
        """Начало перехвата логов."""
        if self._is_capturing:
            logger.warning("LogCapturer уже активен")
            return

        # Создаем директорию, если её нет
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

        # Проверяем размер файла и ротируем при необходимости
        self._rotate_if_needed()

        # Открываем файл для записи (append mode)
        self.file_handle = open(self.log_file, "a", encoding="utf-8")

        # Создаем класс-обертку для stdout/stderr
        class TeeOutput:
            def __init__(self, original, file_handle, buffer):
                self.original = original
                self.file_handle = file_handle
                self.buffer = buffer

            def write(self, text):
                # Записываем в оригинальный поток
                self.original.write(text)
                self.original.flush()
                # Записываем в файл
                if self.file_handle:
                    self.file_handle.write(text)
                    self.file_handle.flush()
                # Сохраняем в буфер
                self.buffer.write(text)

            def flush(self):
                self.original.flush()
                if self.file_handle:
                    self.file_handle.flush()

        # Заменяем stdout и stderr
        sys.stdout = TeeOutput(
            self.original_stdout, self.file_handle, self.log_buffer
        )
        sys.stderr = TeeOutput(
            self.original_stderr, self.file_handle, self.log_buffer
        )

        self._is_capturing = True

        # Записываем маркер начала сессии
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._write_separator(f"=== Начало сессии: {timestamp} ===")

        logger.info(f"Начат перехват логов в файл: {self.log_file}")

    def stop(self) -> None:
        """Остановка перехвата логов."""
        if not self._is_capturing:
            return

        # Записываем маркер окончания сессии
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._write_separator(f"=== Конец сессии: {timestamp} ===")

        # Восстанавливаем оригинальные потоки
        sys.stdout = self.original_stdout
        sys.stderr = self.original_stderr

        # Закрываем файл
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None

        self._is_capturing = False
        logger.info(f"Остановлен перехват логов: {self.log_file}")

    def get_log_content(self) -> str:
        """Получение содержимого лог-файла."""
        try:
            if self.log_file.exists():
                with open(self.log_file, "r", encoding="utf-8") as f:
                    return f.read()
            return ""
        except Exception as e:
            logger.error(f"Ошибка при чтении лог-файла: {e}")
            return ""

    def get_log_tail(self, lines: int = 100) -> str:
        """Получение последних N строк лог-файла."""
        try:
            if not self.log_file.exists():
                return ""

            with open(self.log_file, "r", encoding="utf-8") as f:
                all_lines = f.readlines()
                return "".join(all_lines[-lines:])
        except Exception as e:
            logger.error(f"Ошибка при чтении tail лог-файла: {e}")
            return ""

    def get_buffer_content(self) -> str:
        """Получение содержимого буфера (текущей сессии)."""
        return self.log_buffer.getvalue()

    def _write_separator(self, text: str) -> None:
        """Запись разделителя в лог."""
        if self.file_handle:
            separator = "\n" + "=" * 80 + "\n"
            self.file_handle.write(separator)
            self.file_handle.write(f"{text}\n")
            self.file_handle.write(separator)
            self.file_handle.flush()

    def _rotate_if_needed(self) -> None:
        """Ротация лог-файла при превышении размера."""
        if not self.log_file.exists():
            return

        try:
            file_size = self.log_file.stat().st_size
            if file_size >= self.max_size_bytes:
                # Создаем резервную копию с timestamp
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_file = self.log_file.parent / f"{self.log_file.stem}_{timestamp}{self.log_file.suffix}"
                self.log_file.rename(backup_file)
                logger.info(f"Лог-файл ротирован: {backup_file}")
        except Exception as e:
            logger.error(f"Ошибка при ротации лог-файла: {e}")

    @contextmanager
    def capture(self):
        """Контекстный менеджер для автоматического управления."""
        try:
            self.start()
            yield self
        finally:
            self.stop()

    def __enter__(self):
        """Вход в контекстный менеджер."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Выход из контекстного менеджера."""
        self.stop()
        return False

