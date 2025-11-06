"""Оркестратор пайплайна парсинга."""

import asyncio
import multiprocessing
import os
import signal
import subprocess
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from loguru import logger

from bot.models.execution_result import ExecutionResult
from bot.models.pipeline_state import PipelineState, PipelineStatus, StepInfo, StepStatus
from bot.services.log_capturer import LogCapturer
from bot.services.notification_service import NotificationService
from storage.database import Database
from storage.state_repository import StateRepository


class PipelineOrchestrator:
    """Оркестратор для управления выполнением пайплайна парсинга."""

    # Определение шагов пайплайна
    STEPS = [
        {
            "number": 1,
            "name": "Сбор компаний и ИНН",
            "description": "Сбор компаний и ИНН с rau.nalog.gov.ru",
            "function": "parse_rau.main",
            "expected_output": "filtered_companies.xlsx",
        },
        {
            "number": 2,
            "name": "Фильтрация юрлиц",
            "description": "Фильтрация только юрлиц",
            "function": "filter_jur.main",
            "expected_output": "filtered_companies_jur.xlsx",
        },
        {
            "number": 3,
            "name": "Парсинг долгов",
            "description": "Парсинг долгов",
            "function": "parse_debts.main",
            "expected_output": "filtered_rau_companies_with_debts.xlsx",
        },
        {
            "number": 4,
            "name": "Формирование итогового файла",
            "description": "Формирование итогового Excel-файла",
            "function": "create_filtered_excel.create_filtered_excel",
            "expected_output": "filtered_companies_large_debts.xlsx",
        },
        {
            "number": 5,
            "name": "Парсинг финансовых данных",
            "description": "Парсинг финансовых данных",
            "function": "parse_finances.main.main",
            "expected_output": "filtered_companies_with_financial_data.xlsx",
        },
    ]

    def __init__(
        self,
        database: Database,
        base_path: Path,
        notification_service: Optional[NotificationService] = None,
        log_dir: Optional[Path] = None,
        max_log_size_mb: int = 50,
    ):
        """Инициализация оркестратора."""
        self.db = database
        self.state_repo = StateRepository(database)
        self.base_path = Path(base_path).resolve()
        self.notification_service = notification_service
        self.log_dir = Path(log_dir).resolve() if log_dir else self.base_path / "logs"
        # Создаем директорию для логов, если её нет
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.max_log_size_mb = max_log_size_mb
        self._log_capturer: Optional[LogCapturer] = None
        # Словарь для отслеживания активных задач пайплайна: user_id -> task
        self._active_tasks: Dict[int, asyncio.Task] = {}
        # Словарь флагов остановки для каждого пользователя: user_id -> bool
        self._stop_flags: Dict[int, bool] = {}
        # Словарь процессов выполнения шагов: user_id -> Process
        self._execution_processes: Dict[int, multiprocessing.Process] = {}
        # Словарь событий остановки для каждого пользователя: user_id -> threading.Event
        self._stop_events: Dict[int, threading.Event] = {}

    async def start_pipeline(
        self, user_id: int, start_from_step: int = 1
    ) -> PipelineState:
        """Запуск пайплайна с указанного шага."""
        # Проверяем, нет ли уже активного процесса
        existing_state = await self.state_repo.load_state(user_id)
        if existing_state and existing_state.status in [
            PipelineStatus.RUNNING,
            PipelineStatus.PAUSED,
        ]:
            # Проверяем, действительно ли процесс выполняется
            if await self.is_pipeline_active(user_id):
                raise ValueError(
                    f"У пользователя {user_id} уже есть активный процесс парсинга"
                )
            else:
                # Процесс был прерван, очищаем состояние
                logger.warning(
                    f"Обнаружен зависший пайплайн для user_id={user_id}, очищаем состояние"
                )
                existing_state.status = PipelineStatus.FAILED
                existing_state.completed_at = datetime.now()
                await self.state_repo.save_state(user_id, existing_state)
                # Удаляем задачу, если она есть
                if user_id in self._active_tasks:
                    task = self._active_tasks.pop(user_id)
                    if not task.done():
                        task.cancel()

        # Создаем начальное состояние
        steps = [
            StepInfo(
                number=step["number"],
                name=step["name"],
                description=step["description"],
                expected_output=step["expected_output"],
                status=StepStatus.PENDING
                if step["number"] >= start_from_step
                else StepStatus.SKIPPED,
            )
            for step in self.STEPS
        ]

        state = PipelineState(
            user_id=user_id,
            status=PipelineStatus.RUNNING,
            current_step=start_from_step,
            total_steps=len(self.STEPS),
            steps=steps,
            started_at=datetime.now(),
        )

        # Создаем лог-файл для этой сессии
        log_filename = f"pipeline_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        log_file = self.log_dir / log_filename
        # Сохраняем путь относительно корня проекта или абсолютный путь
        try:
            state.log_file = str(log_file.relative_to(self.base_path))
        except ValueError:
            # Если log_dir не внутри base_path, сохраняем абсолютный путь
            state.log_file = str(log_file)

        await self.state_repo.save_state(user_id, state)
        logger.info(
            f"Пайплайн запущен для user_id={user_id}, старт с шага {start_from_step}"
        )

        # Отправляем уведомление о запуске
        if self.notification_service:
            await self.notification_service.notify_start(
                user_id, state.total_steps, start_from_step
            )

        # Запускаем выполнение в фоне и сохраняем задачу
        task = asyncio.create_task(self._execute_pipeline(user_id, log_file))
        self._active_tasks[user_id] = task

        return state

    async def stop_pipeline(self, user_id: int) -> None:
        """Остановка пайплайна."""
        state = await self.state_repo.load_state(user_id)
        if not state:
            raise ValueError(f"Нет активного процесса для user_id={user_id}")

        # Сначала обновляем статус в базе данных, чтобы цикл мог его проверить
        state.status = PipelineStatus.STOPPED
        state.completed_at = datetime.now()
        await self.state_repo.save_state(user_id, state)
        logger.info(f"Статус пайплайна обновлен на STOPPED для user_id={user_id}")
        
        # Устанавливаем флаг остановки для конкретного пользователя
        self._stop_flags[user_id] = True
        logger.info(f"Установлен флаг остановки для user_id={user_id}")
        
        # Устанавливаем событие остановки
        if user_id in self._stop_events:
            self._stop_events[user_id].set()
        
        # Принудительно завершаем процесс выполнения шага, если он запущен
        if user_id in self._execution_processes:
            process = self._execution_processes.pop(user_id)
            if process.is_alive():
                logger.warning(f"Принудительное завершение процесса выполнения (PID: {process.pid}) для user_id={user_id}")
                # Завершаем дочерние процессы (браузеры) перед завершением основного процесса
                self._kill_child_processes(process.pid)
                process.terminate()  # Отправляем SIGTERM
                process.join(timeout=2)  # Ждем завершения (2 секунды)
                if process.is_alive():
                    logger.warning(f"Процесс не завершился, отправляем SIGKILL для user_id={user_id}")
                    # Еще раз завершаем дочерние процессы перед kill
                    self._kill_child_processes(process.pid)
                    process.kill()  # Принудительное завершение
                    process.join()
                # Финальная очистка браузеров после завершения процесса (в фоне)
                threading.Thread(
                    target=self._cleanup_browser_processes,
                    daemon=True
                ).start()
        
        # Отменяем активную задачу, если она есть
        if user_id in self._active_tasks:
            task = self._active_tasks.pop(user_id)
            if not task.done():
                task.cancel()
                logger.info(f"Задача пайплайна отменена для user_id={user_id}")

        # Отправляем уведомление об остановке
        if self.notification_service:
            await self.notification_service.notify_stopped(user_id)

    async def restart_pipeline(self, user_id: int) -> None:
        """Перезапуск пайплайна с начала."""
        await self.stop_pipeline(user_id)
        await asyncio.sleep(0.5)  # Небольшая задержка для завершения
        return await self.start_pipeline(user_id, start_from_step=1)

    async def continue_from_step(self, user_id: int, step: int) -> PipelineState:
        """Продолжение пайплайна с указанного шага."""
        state = await self.state_repo.load_state(user_id)
        if not state:
            raise ValueError(f"Нет сохраненного состояния для user_id={user_id}")

        state.status = PipelineStatus.RUNNING
        state.current_step = step

        # Обновляем статусы шагов
        for s in state.steps:
            if s.number < step:
                if s.status == StepStatus.ERROR:
                    s.status = StepStatus.PENDING  # Перезапускаем ошибочные шаги
            elif s.number == step:
                s.status = StepStatus.PENDING

        await self.state_repo.save_state(user_id, state)
        logger.info(f"Продолжение пайплайна для user_id={user_id} с шага {step}")

        # Отправляем уведомление о продолжении
        if self.notification_service:
            step_info = state.get_current_step_info()
            if step_info:
                await self.notification_service.notify_step_start(
                    user_id,
                    step,
                    state.total_steps,
                    step_info.description,
                    state.total_steps - step + 1,
                )

        # Определяем лог-файл (используем существующий или создаем новый)
        log_file = None
        if state.log_file:
            # Проверяем, это относительный или абсолютный путь
            log_path = Path(state.log_file)
            if log_path.is_absolute():
                log_file = log_path
            else:
                log_file = self.base_path / state.log_file
        else:
            log_filename = f"pipeline_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
            log_file = self.log_dir / log_filename
            try:
                state.log_file = str(log_file.relative_to(self.base_path))
            except ValueError:
                state.log_file = str(log_file)
            await self.state_repo.save_state(user_id, state)

        # Запускаем выполнение в фоне и сохраняем задачу
        task = asyncio.create_task(self._execute_pipeline(user_id, log_file))
        self._active_tasks[user_id] = task

        return state

    async def is_pipeline_active(self, user_id: int) -> bool:
        """Проверяет, действительно ли пайплайн выполняется."""
        # Проверяем наличие активной задачи
        if user_id in self._active_tasks:
            task = self._active_tasks[user_id]
            if task.done():
                # Задача завершена, но состояние может быть не обновлено
                self._active_tasks.pop(user_id, None)
                return False
            return True
        
        # Если задачи нет, но состояние RUNNING - значит процесс был прерван
        state = await self.state_repo.load_state(user_id)
        if state and state.status == PipelineStatus.RUNNING:
            return False
        
        return False

    async def recover_pipeline_states(self) -> None:
        """Восстановление состояния пайплайнов после перезапуска бота."""
        try:
            # Получаем все активные пайплайны из базы
            active_pipelines = await self.state_repo.get_all_active_pipelines()
            recovered_count = 0
            
            for user_id, state in active_pipelines.items():
                if state.status == PipelineStatus.RUNNING:
                    logger.info(
                        f"Восстановление состояния пайплайна для user_id={user_id}"
                    )
                    # Обновляем статус на FAILED, так как процесс был прерван
                    state.status = PipelineStatus.FAILED
                    state.completed_at = datetime.now()
                    
                    # Обновляем статус текущего шага
                    if state.current_step <= len(state.steps):
                        current_step_info = state.steps[state.current_step - 1]
                        if current_step_info.status == StepStatus.RUNNING:
                            current_step_info.status = StepStatus.ERROR
                            current_step_info.error_message = "Процесс был прерван при перезапуске бота"
                    
                    await self.state_repo.save_state(user_id, state)
                    recovered_count += 1
                    logger.info(
                        f"Состояние пайплайна для user_id={user_id} восстановлено (статус: FAILED)"
                    )
            
            if recovered_count > 0:
                logger.info(f"Восстановлено состояний пайплайнов: {recovered_count}")
            else:
                logger.info("Активных пайплайнов для восстановления не найдено")
        except Exception as e:
            logger.error(f"Ошибка при восстановлении состояний пайплайнов: {e}")

    async def get_status(self, user_id: int) -> Optional[PipelineState]:
        """Получение текущего статуса пайплайна с проверкой реального состояния."""
        state = await self.state_repo.load_state(user_id)
        
        if not state:
            return None
        
        # Если статус RUNNING, но задача не активна - восстанавливаем состояние
        if state.status == PipelineStatus.RUNNING:
            if not await self.is_pipeline_active(user_id):
                logger.warning(
                    f"Обнаружен зависший пайплайн для user_id={user_id}, обновляем статус"
                )
                state.status = PipelineStatus.FAILED
                state.completed_at = datetime.now()
                # Обновляем статус текущего шага
                if state.current_step <= len(state.steps):
                    current_step_info = state.steps[state.current_step - 1]
                    if current_step_info.status == StepStatus.RUNNING:
                        current_step_info.status = StepStatus.ERROR
                        current_step_info.error_message = "Процесс был прерван"
                await self.state_repo.save_state(user_id, state)
        
        return state

    def _kill_child_processes(self, parent_pid: int) -> None:
        """Завершает все дочерние процессы (включая браузеры) для заданного родительского процесса."""
        # Запускаем в отдельном потоке, чтобы не блокировать выполнение
        try:
            # Используем pkill для завершения всех дочерних процессов
            try:
                subprocess.run(
                    ["pkill", "-P", str(parent_pid)],
                    timeout=2,
                    capture_output=True,
                    check=False
                )
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
            
            # Также ищем и убиваем процессы chrome/chromium, которые могут быть дочерними
            try:
                result = subprocess.run(
                    ["pgrep", "-P", str(parent_pid)],
                    capture_output=True,
                    text=True,
                    timeout=2
                )
                if result.returncode == 0:
                    child_pids = result.stdout.strip().split('\n')
                    for pid_str in child_pids:
                        if pid_str.strip():
                            try:
                                child_pid = int(pid_str.strip())
                                os.kill(child_pid, signal.SIGTERM)
                                logger.info(f"Отправлен SIGTERM дочернему процессу {child_pid}")
                            except (ValueError, ProcessLookupError, PermissionError):
                                pass
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
        except Exception as e:
            logger.warning(f"Ошибка при завершении дочерних процессов для PID {parent_pid}: {e}")

    def _cleanup_browser_processes(self) -> None:
        """Очищает все процессы браузеров перед запуском нового парсинга."""
        # Запускаем очистку в фоне, чтобы не блокировать выполнение
        try:
            browser_processes = ["chrome", "chromium", "chromedriver", "geckodriver", "firefox", "playwright"]
            total_killed = 0
            for browser in browser_processes:
                try:
                    # Используем pkill для более агрессивной очистки
                    result = subprocess.run(
                        ["pkill", "-f", browser],
                        capture_output=True,
                        text=True,
                        timeout=2,
                        check=False
                    )
                    if result.returncode == 0:
                        logger.info(f"Завершены процессы {browser} через pkill")
                    
                    # Также используем pgrep для дополнительной проверки и завершения
                    result = subprocess.run(
                        ["pgrep", "-f", browser],
                        capture_output=True,
                        text=True,
                        timeout=2
                    )
                    if result.returncode == 0:
                        pids = result.stdout.strip().split('\n')
                        killed_count = 0
                        for pid_str in pids:
                            if pid_str.strip():
                                try:
                                    pid = int(pid_str.strip())
                                    # Сначала пробуем мягкое завершение
                                    try:
                                        os.kill(pid, signal.SIGTERM)
                                        killed_count += 1
                                        logger.info(f"Отправлен SIGTERM процессу браузера {browser} (PID: {pid})")
                                    except ProcessLookupError:
                                        pass  # Процесс уже завершен
                                    except PermissionError:
                                        # Если нет прав, пробуем через pkill с SIGKILL
                                        try:
                                            subprocess.run(
                                                ["pkill", "-9", "-f", f"{browser}.*{pid}"],
                                                timeout=1,
                                                capture_output=True,
                                                check=False
                                            )
                                        except:
                                            pass
                                except (ValueError, ProcessLookupError, PermissionError):
                                    pass
                        if killed_count > 0:
                            total_killed += killed_count
                            logger.info(f"Завершено {killed_count} процессов {browser}")
                except (subprocess.TimeoutExpired, FileNotFoundError):
                    pass
            
            if total_killed > 0:
                logger.info(f"Всего завершено {total_killed} процессов браузеров")
        except Exception as e:
            logger.warning(f"Ошибка при очистке процессов браузеров: {e}")

    async def execute_step(self, step_number: int, user_id: Optional[int] = None) -> ExecutionResult:
        """Выполнение отдельного шага."""
        if step_number < 1 or step_number > len(self.STEPS):
            raise ValueError(f"Неверный номер шага: {step_number}")

        step_info = self.STEPS[step_number - 1]
        logger.info(f"Выполнение шага {step_number}: {step_info['name']}")
        
        # Очищаем процессы браузеров перед запуском нового шага (в фоне, чтобы не блокировать)
        threading.Thread(
            target=self._cleanup_browser_processes,
            daemon=True
        ).start()

        # Проверяем флаг остановки перед началом выполнения
        if user_id and self._stop_flags.get(user_id, False):
            logger.info(f"Выполнение шага {step_number} прервано по запросу пользователя {user_id}")
            return ExecutionResult(
                success=False,
                error_message="Выполнение прервано пользователем",
            )

        try:
            # Проверяем доступность основных зависимостей перед импортом
            try:
                import requests  # noqa: F401
            except ImportError:
                logger.error("Модуль 'requests' не найден. Убедитесь, что виртуальное окружение активировано.")
                raise
            
            # Импортируем функцию
            module_path, func_name = step_info["function"].rsplit(".", 1)
            # Добавляем корневую директорию в sys.path для импорта
            if str(self.base_path) not in sys.path:
                sys.path.insert(0, str(self.base_path))
            module = __import__(module_path, fromlist=[func_name])
            func = getattr(module, func_name)

            # Проверяем флаг остановки перед выполнением
            if user_id and self._stop_flags.get(user_id, False):
                logger.info(f"Выполнение шага {step_number} отменено перед запуском executor'а для user_id={user_id}")
                return ExecutionResult(
                    success=False,
                    error_message="Выполнение прервано пользователем",
                )

            # Выполняем функцию в отдельном процессе для возможности принудительной остановки
            if user_id:
                # Создаем событие остановки для этого пользователя, если его еще нет
                if user_id not in self._stop_events:
                    self._stop_events[user_id] = threading.Event()
                else:
                    self._stop_events[user_id].clear()
            
            # Функция-обертка для выполнения в процессе
            # Нужно передать все необходимые данные, так как процесс не может использовать замыкания
            base_path_str = str(self.base_path)
            def run_in_process(func_to_run, base_path_arg):
                try:
                    # Восстанавливаем sys.path в дочернем процессе
                    if base_path_arg not in sys.path:
                        sys.path.insert(0, base_path_arg)
                    return func_to_run(base_path_arg)
                except Exception as e:
                    logger.error(f"Ошибка при выполнении функции в процессе: {e}")
                    raise
            
            # Запускаем функцию в отдельном процессе
            # Передаем функцию и путь как аргументы
            process = multiprocessing.Process(
                target=run_in_process,
                args=(func, str(self.base_path))
            )
            if user_id:
                self._execution_processes[user_id] = process
            
            process.start()
            logger.info(f"Процесс выполнения шага {step_number} запущен (PID: {process.pid}) для user_id={user_id}")
            
            # Ждем завершения процесса с проверкой флага остановки
            while process.is_alive():
                if user_id and self._stop_flags.get(user_id, False):
                    logger.warning(f"Принудительное завершение процесса шага {step_number} (PID: {process.pid}) для user_id={user_id}")
                    # Завершаем дочерние процессы (браузеры) перед завершением основного процесса
                    self._kill_child_processes(process.pid)
                    process.terminate()  # Отправляем SIGTERM
                    process.join(timeout=2)  # Ждем завершения (2 секунды)
                    if process.is_alive():
                        logger.warning(f"Процесс не завершился, отправляем SIGKILL для user_id={user_id}")
                        # Еще раз завершаем дочерние процессы перед kill
                        self._kill_child_processes(process.pid)
                        process.kill()  # Принудительное завершение
                        process.join()
                    if user_id and user_id in self._execution_processes:
                        self._execution_processes.pop(user_id, None)
                    return ExecutionResult(
                        success=False,
                        error_message="Выполнение прервано пользователем",
                    )
                await asyncio.sleep(0.1)  # Небольшая задержка перед следующей проверкой
            
            # Ждем завершения процесса и получаем код возврата
            process.join()
            exit_code = process.exitcode
            
            # Завершаем дочерние процессы (браузеры) после завершения основного процесса
            if process.pid:
                self._kill_child_processes(process.pid)
            
            # Удаляем процесс из словаря
            if user_id and user_id in self._execution_processes:
                self._execution_processes.pop(user_id, None)
            
            # Очищаем браузеры после завершения процесса (в фоне)
            threading.Thread(
                target=self._cleanup_browser_processes,
                daemon=True
            ).start()
            
            # Проверяем код возврата
            if exit_code != 0:
                logger.error(f"Процесс завершился с ошибкой (код: {exit_code}) для шага {step_number}")
                return ExecutionResult(
                    success=False,
                    error_message=f"Процесс завершился с ошибкой (код: {exit_code})",
                )
            
            # Проверяем флаг остановки после выполнения
            if user_id and self._stop_flags.get(user_id, False):
                logger.info(f"Выполнение шага {step_number} было прервано для user_id={user_id}")
                return ExecutionResult(
                    success=False,
                    error_message="Выполнение прервано пользователем",
                )

            # Проверяем наличие выходного файла
            output_file = self.base_path / "outputs" / step_info["expected_output"]
            if not output_file.exists():
                return ExecutionResult(
                    success=False,
                    error_message=f"Файл {step_info['expected_output']} не был создан",
                )

            # Проверяем, что файл не пустой
            if output_file.stat().st_size == 0:
                return ExecutionResult(
                    success=False,
                    error_message=f"Файл {step_info['expected_output']} пуст",
                )

            return ExecutionResult(
                success=True, output_file=str(output_file.relative_to(self.base_path))
            )

        except Exception as e:
            error_msg = str(e)
            tb = traceback.format_exc()
            logger.error(f"Ошибка при выполнении шага {step_number}: {error_msg}\n{tb}")
            return ExecutionResult(
                success=False, error_message=error_msg, traceback=tb
            )

    async def _execute_pipeline(self, user_id: int, log_file: Path) -> None:
        """Внутренний метод для выполнения пайплайна."""
        # Создаем и запускаем перехватчик логов
        log_capturer = LogCapturer(log_file, self.max_log_size_mb)
        log_capturer.start()
        self._log_capturer = log_capturer

        try:
            # Инициализируем флаг остановки для пользователя
            self._stop_flags[user_id] = False
            
            while True:
                # Проверяем флаг остановки в начале каждой итерации
                if self._stop_flags.get(user_id, False):
                    logger.info(f"Обнаружен флаг остановки для user_id={user_id}, прерываем цикл")
                    break
                
                state = await self.state_repo.load_state(user_id)
                if not state:
                    break
                
                # Проверяем статус из базы данных (приоритетная проверка)
                if state.status != PipelineStatus.RUNNING:
                    logger.info(f"Пайплайн не в статусе RUNNING (статус: {state.status}) для user_id={user_id}, прерываем цикл")
                    break

                # Находим текущий шаг
                current_step_info = state.get_current_step_info()
                if not current_step_info:
                    # Все шаги выполнены
                    state.status = PipelineStatus.COMPLETED
                    state.completed_at = datetime.now()
                    await self.state_repo.save_state(user_id, state)
                    logger.info(f"Пайплайн завершен для user_id={user_id}")
                    break

                # Обновляем статус шага
                current_step_info.status = StepStatus.RUNNING
                current_step_info.started_at = datetime.now()
                await self.state_repo.save_state(user_id, state)

                # Отправляем уведомление о начале шага
                if self.notification_service:
                    await self.notification_service.notify_step_start(
                        user_id,
                        state.current_step,
                        state.total_steps,
                        current_step_info.description,
                        state.total_steps - state.current_step + 1,
                    )

                # Проверяем флаг остановки перед выполнением шага
                if self._stop_flags.get(user_id, False):
                    logger.info(f"Остановка пайплайна перед шагом {state.current_step} для user_id={user_id}")
                    break
                
                # Выполняем шаг (передаем user_id для проверки флага остановки)
                result = await self.execute_step(state.current_step, user_id=user_id)
                
                # Проверяем флаг остановки после выполнения шага
                if self._stop_flags.get(user_id, False):
                    logger.info(f"Остановка пайплайна после шага {state.current_step} для user_id={user_id}")
                    break

                # Обновляем статус шага
                if result.success:
                    current_step_info.status = StepStatus.SUCCESS
                    current_step_info.completed_at = datetime.now()
                    await self.state_repo.save_state(user_id, state)

                    # Отправляем уведомление об успехе
                    if self.notification_service:
                        await self.notification_service.notify_step_success(
                            user_id,
                            state.current_step,
                            state.total_steps,
                            result.output_file or current_step_info.expected_output,
                        )
                elif result.error_message == "Выполнение прервано пользователем":
                    # Выполнение было прервано пользователем
                    logger.info(f"Выполнение шага {state.current_step} прервано пользователем {user_id}")
                    current_step_info.status = StepStatus.ERROR
                    current_step_info.error_message = "Выполнение прервано пользователем"
                    current_step_info.completed_at = datetime.now()
                    state.status = PipelineStatus.STOPPED
                    await self.state_repo.save_state(user_id, state)
                    break
                else:
                    current_step_info.status = StepStatus.ERROR
                    current_step_info.error_message = result.error_message
                    current_step_info.completed_at = datetime.now()
                    state.status = PipelineStatus.FAILED
                    await self.state_repo.save_state(user_id, state)

                    # Отправляем уведомление об ошибке
                    if self.notification_service:
                        try:
                            error_text = result.error_message or "Неизвестная ошибка"
                            logger.info(
                                f"Отправка уведомления об ошибке шага {state.current_step} для user_id={user_id}"
                            )
                            await self.notification_service.notify_step_error(
                                user_id,
                                state.current_step,
                                state.total_steps,
                                error_text,
                                can_continue=True,
                            )
                            logger.info(f"Уведомление об ошибке отправлено для user_id={user_id}")
                        except Exception as notify_error:
                            logger.error(
                                f"Ошибка при отправке уведомления об ошибке шага для user_id={user_id}: {notify_error}",
                                exc_info=True,
                            )
                    else:
                        logger.warning("NotificationService не инициализирован, уведомление не отправлено")

                    logger.warning(
                        f"Шаг {state.current_step} завершился с ошибкой для user_id={user_id}"
                    )
                    break

                # Переходим к следующему шагу
                if state.current_step < state.total_steps:
                    state.current_step += 1
                    await self.state_repo.save_state(user_id, state)
                else:
                    # Все шаги выполнены
                    state.status = PipelineStatus.COMPLETED
                    state.completed_at = datetime.now()
                    await self.state_repo.save_state(user_id, state)
                    logger.info(f"Пайплайн завершен для user_id={user_id}")

                    # Отправляем уведомление о завершении
                    if self.notification_service:
                        total_time = (
                            (state.completed_at - state.started_at).total_seconds()
                            if state.completed_at
                            else None
                        )
                        output_files = [
                            step.expected_output
                            for step in state.steps
                            if step.status == StepStatus.SUCCESS
                        ]
                        await self.notification_service.notify_completion(
                            user_id, output_files, total_time
                        )

                        # Отправляем файлы
                        for filename in output_files:
                            file_path = self.base_path / "outputs" / filename
                            if file_path.exists():
                                await self.notification_service.send_file(
                                    user_id, str(file_path)
                                )

                    break

        except Exception as e:
            error_msg = str(e)
            tb = traceback.format_exc()
            logger.error(f"Критическая ошибка при выполнении пайплайна для user_id={user_id}: {error_msg}\n{tb}")
            state = await self.state_repo.load_state(user_id)
            if state:
                state.status = PipelineStatus.FAILED
                await self.state_repo.save_state(user_id, state)
                
                # Отправляем уведомление о критической ошибке
                if self.notification_service:
                    try:
                        await self.notification_service.notify_step_error(
                            user_id,
                            state.current_step,
                            state.total_steps,
                            f"Критическая ошибка: {error_msg[:200]}",
                            can_continue=False,
                        )
                    except Exception as notify_error:
                        logger.error(f"Ошибка при отправке уведомления об ошибке: {notify_error}")
        finally:
            # Останавливаем перехватчик логов
            if log_capturer:
                log_capturer.stop()
            self._log_capturer = None
            # Удаляем флаг остановки, событие, процесс и задачу из активных
            self._stop_flags.pop(user_id, None)
            self._stop_events.pop(user_id, None)
            # Завершаем процесс, если он еще запущен
            if user_id in self._execution_processes:
                process = self._execution_processes.pop(user_id)
                if process.is_alive():
                    logger.warning(f"Завершение процесса при очистке для user_id={user_id}")
                    # Завершаем дочерние процессы (браузеры)
                    self._kill_child_processes(process.pid)
                    process.terminate()
                    process.join(timeout=1)
                    if process.is_alive():
                        self._kill_child_processes(process.pid)
                        process.kill()
                        process.join()
                # Финальная очистка браузеров (в фоне)
                threading.Thread(
                    target=self._cleanup_browser_processes,
                    daemon=True
                ).start()
            self._active_tasks.pop(user_id, None)

