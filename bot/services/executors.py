"""Исполнители шагов пайплайна (Strategy/Service Object)."""

from __future__ import annotations

import asyncio
import multiprocessing
import sys
from pathlib import Path
from typing import Dict, Optional

from loguru import logger

from bot.models.execution_result import ExecutionResult


class SubprocessStepExecutor:
    """Исполнение шага в отдельном процессе с поддержкой остановки.

    Ответственность:
    - импорт функции по пути "module.func"
    - запуск в процессе
    - корректная остановка по флагу
    - базовые проверки результата
    """

    def __init__(
        self,
        stop_flags: Dict[int, bool],
        execution_processes: Dict[int, multiprocessing.Process],
        kill_child_processes,
        cleanup_browser_processes,
    ) -> None:
        self._stop_flags = stop_flags
        self._execution_processes = execution_processes
        self._kill_children = kill_child_processes
        self._cleanup_browsers = cleanup_browser_processes

    async def execute(
        self,
        base_path: Path,
        function_path: str,
        expected_output: Optional[str],
        user_id: Optional[int] = None,
    ) -> ExecutionResult:
        try:
            # Импортируем функцию
            module_path, func_name = function_path.rsplit(".", 1)

            if str(base_path) not in sys.path:
                sys.path.insert(0, str(base_path))

            module = __import__(module_path, fromlist=[func_name])
            func = getattr(module, func_name)

            # Очистка браузеров перед запуском (в фоне)
            asyncio.get_running_loop().run_in_executor(
                None, self._cleanup_browsers
            )

            # Проверяем флаг остановки перед стартом
            if user_id and self._stop_flags.get(user_id, False):
                return ExecutionResult(success=False, error_message="Выполнение прервано пользователем")

            # Обёртка для подпроцесса
            base_path_str = str(base_path)

            def run_in_process(func_to_run, base_path_arg):
                if base_path_arg not in sys.path:
                    sys.path.insert(0, base_path_arg)
                return func_to_run(base_path_arg)

            process = multiprocessing.Process(
                target=run_in_process,
                args=(func, base_path_str),
            )

            if user_id:
                self._execution_processes[user_id] = process

            process.start()
            logger.info(f"Процесс запущен (PID: {process.pid}) для user_id={user_id}")

            # Ожидание завершения с проверкой флага остановки
            while process.is_alive():
                if user_id and self._stop_flags.get(user_id, False):
                    logger.warning(
                        f"Принудительное завершение процесса (PID: {process.pid}) для user_id={user_id}"
                    )
                    self._kill_children(process.pid)
                    process.terminate()
                    process.join(timeout=2)
                    if process.is_alive():
                        self._kill_children(process.pid)
                        process.kill()
                        process.join()
                    if user_id and user_id in self._execution_processes:
                        self._execution_processes.pop(user_id, None)
                    return ExecutionResult(success=False, error_message="Выполнение прервано пользователем")
                await asyncio.sleep(0.1)

            process.join()
            exit_code = process.exitcode

            # Завершаем дочерние процессы после завершения
            if process.pid:
                self._kill_children(process.pid)

            if user_id and user_id in self._execution_processes:
                self._execution_processes.pop(user_id, None)

            # Очистка браузеров после завершения (в фоне)
            asyncio.get_running_loop().run_in_executor(None, self._cleanup_browsers)

            if exit_code != 0:
                logger.error(f"Процесс завершился с ошибкой (код: {exit_code})")
                return ExecutionResult(success=False, error_message=f"Процесс завершился с ошибкой (код: {exit_code})")

            # Если ожидается файл результата — проверим его существование и непустоту
            if expected_output:
                output_file = base_path / "outputs" / expected_output
                if not output_file.exists():
                    return ExecutionResult(success=False, error_message=f"Файл {expected_output} не был создан")
                if output_file.stat().st_size == 0:
                    return ExecutionResult(success=False, error_message=f"Файл {expected_output} пуст")
                return ExecutionResult(success=True, output_file=str(output_file.relative_to(base_path)))

            return ExecutionResult(success=True)
        except Exception as e:
            logger.error(f"Ошибка при выполнении шага: {e}")
            return ExecutionResult(success=False, error_message=str(e))


