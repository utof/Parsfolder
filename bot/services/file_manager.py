"""Управление Excel-файлами и логами."""

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
from loguru import logger


class FileManager:
    """Менеджер для работы с файлами результатов и логами."""

    def __init__(self, output_dir: Path, log_dir: Path):
        """Инициализация менеджера файлов."""
        self.output_dir = Path(output_dir)
        self.log_dir = Path(log_dir)
        # Создаем директории, если их нет
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)

    def get_output_files(self) -> List[Path]:
        """Получение списка всех Excel-файлов в директории outputs."""
        try:
            files = list(self.output_dir.glob("*.xlsx"))
            # Сортируем по времени изменения (новые первыми)
            files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
            return files
        except Exception as e:
            logger.error(f"Ошибка при получении списка файлов: {e}")
            return []

    def get_log_files(self) -> List[Path]:
        """Получение списка всех лог-файлов."""
        try:
            files = list(self.log_dir.glob("*.log"))
            # Сортируем по времени изменения (новые первыми)
            files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
            return files
        except Exception as e:
            logger.error(f"Ошибка при получении списка логов: {e}")
            return []

    def get_pipeline_logs(self, user_id: Optional[int] = None) -> List[Path]:
        """Получение лог-файлов пайплайна (с фильтрацией по user_id, если указан)."""
        try:
            if user_id:
                pattern = f"pipeline_{user_id}_*.log"
            else:
                pattern = "pipeline_*.log"
            files = list(self.log_dir.glob(pattern))
            files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
            return files
        except Exception as e:
            logger.error(f"Ошибка при получении логов пайплайна: {e}")
            return []

    async def validate_file(self, filepath: Path) -> bool:
        """Валидация Excel-файла: проверка существования и что файл не пуст."""
        try:
            filepath = Path(filepath)
            
            # Проверка существования
            if not filepath.exists():
                logger.warning(f"Файл не найден: {filepath}")
                return False

            # Проверка размера
            if filepath.stat().st_size == 0:
                logger.warning(f"Файл пуст: {filepath}")
                return False

            # Проверка, что это Excel-файл
            if filepath.suffix.lower() not in [".xlsx", ".xls"]:
                logger.warning(f"Файл не является Excel-файлом: {filepath}")
                return False

            # Попытка открыть файл и проверить структуру
            try:
                df = pd.read_excel(filepath, engine="openpyxl", nrows=1)
                if df.empty:
                    logger.warning(f"Excel-файл не содержит данных: {filepath}")
                    return False
            except Exception as e:
                logger.warning(f"Не удалось прочитать Excel-файл {filepath}: {e}")
                return False

            return True
        except Exception as e:
            logger.error(f"Ошибка при валидации файла {filepath}: {e}")
            return False

    def get_file_info(self, filepath: Path) -> Dict:
        """Получение метаданных файла."""
        try:
            filepath = Path(filepath)
            if not filepath.exists():
                return {"error": "Файл не найден"}

            stat = filepath.stat()
            info = {
                "name": filepath.name,
                "path": str(filepath),
                "size": stat.st_size,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            }

            # Для Excel-файлов добавляем информацию о содержимом
            if filepath.suffix.lower() in [".xlsx", ".xls"]:
                try:
                    df = pd.read_excel(filepath, engine="openpyxl")
                    info["rows"] = len(df)
                    info["columns"] = len(df.columns)
                    info["column_names"] = list(df.columns)[:10]  # Первые 10 колонок
                except Exception as e:
                    logger.warning(f"Не удалось прочитать метаданные Excel-файла: {e}")
                    info["error"] = str(e)

            return info
        except Exception as e:
            logger.error(f"Ошибка при получении информации о файле {filepath}: {e}")
            return {"error": str(e)}

    def get_file_size_mb(self, filepath: Path) -> float:
        """Получение размера файла в МБ."""
        try:
            return round(Path(filepath).stat().st_size / (1024 * 1024), 2)
        except Exception:
            return 0.0

    def format_file_list(self, files: List[Path], max_files: int = 20) -> str:
        """Форматирование списка файлов для отображения."""
        if not files:
            return "Файлы не найдены."

        text = f"📂 <b>Найдено файлов: {len(files)}</b>\n\n"
        
        for i, file in enumerate(files[:max_files], 1):
            size_mb = self.get_file_size_mb(file)
            modified = datetime.fromtimestamp(file.stat().st_mtime)
            text += (
                f"{i}. <code>{file.name}</code>\n"
                f"   📊 {size_mb} МБ | 📅 {modified.strftime('%d.%m.%Y %H:%M')}\n\n"
            )

        if len(files) > max_files:
            text += f"\n<i>... и ещё {len(files) - max_files} файлов</i>"

        return text

    def create_file_download_keyboard(self, files: List[Path], max_files: int = 10, show_delete_all: bool = True):
        """Создание inline-клавиатуры для скачивания Excel-файлов."""
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
        
        buttons = []
        for file in files[:max_files]:
            # Используем имя файла как callback_data (ограничение Telegram - 64 байта)
            callback_data = f"download_file:{file.name}"
            # Ограничиваем длину текста кнопки
            button_text = file.name[:50] + "..." if len(file.name) > 50 else file.name
            buttons.append([InlineKeyboardButton(text=f"📥 {button_text}", callback_data=callback_data)])
        
        # Добавляем кнопку удаления всех файлов
        if show_delete_all and files:
            buttons.append([InlineKeyboardButton(text="🗑️ Удалить все файлы", callback_data="delete_all_files_confirm")])
        
        return InlineKeyboardMarkup(inline_keyboard=buttons)

    def delete_all_files(self) -> int:
        """Удаление всех Excel-файлов. Возвращает количество удаленных файлов."""
        try:
            files = self.get_output_files()
            count = 0
            for file_path in files:
                try:
                    file_path.unlink()
                    count += 1
                    logger.info(f"Удален файл: {file_path}")
                except Exception as e:
                    logger.error(f"Ошибка при удалении файла {file_path}: {e}")
            return count
        except Exception as e:
            logger.error(f"Ошибка при удалении всех файлов: {e}")
            return 0

    def format_log_list(self, logs: List[Path], max_logs: int = 20) -> str:
        """Форматирование списка лог-файлов для отображения."""
        if not logs:
            return "Лог-файлы не найдены."

        text = f"📋 <b>Найдено логов: {len(logs)}</b>\n\n"
        
        for i, log in enumerate(logs[:max_logs], 1):
            size_mb = self.get_file_size_mb(log)
            modified = datetime.fromtimestamp(log.stat().st_mtime)
            text += (
                f"{i}. <code>{log.name}</code>\n"
                f"   📊 {size_mb} МБ | 📅 {modified.strftime('%d.%m.%Y %H:%M')}\n\n"
            )

        if len(logs) > max_logs:
            text += f"\n<i>... и ещё {len(logs) - max_logs} логов</i>"

        return text

    def create_log_download_keyboard(self, logs: List[Path], max_logs: int = 10, show_delete_all: bool = True):
        """Создание inline-клавиатуры для скачивания лог-файлов."""
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
        
        buttons = []
        for log in logs[:max_logs]:
            # Используем имя файла как callback_data (ограничение Telegram - 64 байта)
            callback_data = f"download_log:{log.name}"
            # Ограничиваем длину текста кнопки
            button_text = log.name[:50] + "..." if len(log.name) > 50 else log.name
            buttons.append([InlineKeyboardButton(text=f"📥 {button_text}", callback_data=callback_data)])
        
        # Добавляем кнопку удаления всех логов
        if show_delete_all and logs:
            buttons.append([InlineKeyboardButton(text="🗑️ Удалить все логи", callback_data="delete_all_logs_confirm")])
        
        return InlineKeyboardMarkup(inline_keyboard=buttons)

    def delete_all_logs(self) -> int:
        """Удаление всех лог-файлов. Возвращает количество удаленных файлов."""
        try:
            logs = self.get_log_files()
            count = 0
            for log_file in logs:
                try:
                    log_file.unlink()
                    count += 1
                    logger.info(f"Удален лог-файл: {log_file}")
                except Exception as e:
                    logger.error(f"Ошибка при удалении лог-файла {log_file}: {e}")
            return count
        except Exception as e:
            logger.error(f"Ошибка при удалении всех логов: {e}")
            return 0

    def find_file_by_name(self, filename: str) -> Optional[Path]:
        """Поиск файла по имени в директории outputs."""
        filepath = self.output_dir / filename
        if filepath.exists():
            return filepath
        
        # Поиск без учета регистра
        for file in self.output_dir.glob("*"):
            if file.name.lower() == filename.lower():
                return file
        
        return None

    def get_recent_files(self, days: int = 7, limit: int = 10) -> List[Path]:
        """Получение недавно измененных файлов."""
        try:
            cutoff_time = datetime.now().timestamp() - (days * 24 * 60 * 60)
            files = [
                f for f in self.get_output_files()
                if f.stat().st_mtime >= cutoff_time
            ]
            return files[:limit]
        except Exception as e:
            logger.error(f"Ошибка при получении недавних файлов: {e}")
            return []

