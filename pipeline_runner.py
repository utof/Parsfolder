import sys
import os
import subprocess
import traceback
from datetime import datetime
import io

# ==============================================================================
# THE UTF-8 SHIELD: This is the fix for the UnicodeEncodeError.
# It forces Python to use UTF-8 for all console input and output,
# bypassing the broken default Windows console encoding (e.g., cp1252).
# This must be at the very top of the script.
# ==============================================================================
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
# ==============================================================================

# Use sys.executable to ensure the same python interpreter is used
PYTHON = sys.executable
LOG_FILE = "error_log.txt"

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Not running in a bundle, so the base path is the script's directory
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

steps = [
    ("Шаг 1/4: Сбор компаний и ИНН с rau.nalog.gov.ru", "parse_rau.py"),
    ("Шаг 2/4: Фильтрация только юрлиц", "filter_jur.py"),
    ("Шаг 3/4: Парсинг долгов", ["parse_debts.py", "filtered_companies_jur.xlsx"]),
    ("Шаг 4/4: Формирование итогового Excel-файла", "create_filtered_excel.py"),
]

def run_step(description, script_info):
    print("-" * 60)
    print(f"НАЧАЛО: {description}")
    print("-" * 60)
    
    if isinstance(script_info, list):
        # The script is the first element, the rest are arguments
        script_name = script_info[0]
        script_path = resource_path(script_name)
        # We pass the arguments to the child process
        args = [PYTHON, script_path] + script_info[1:]
    else:
        script_name = script_info
        script_path = resource_path(script_name)
        args = [PYTHON, script_path]

    if not os.path.exists(script_path):
        raise FileNotFoundError(f"Не найден обязательный файл скрипта: {script_name} (ожидался по пути: {script_path})")

    # Using Popen to get real-time output in the console.
    # The encoding='utf-8' here is crucial for correctly *reading* the output from the child process.
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    
    while True:
        output = process.stdout.readline()
        if output == '' and process.poll() is not None:
            break
        if output:
            # The print() function will now use the UTF-8 shield we set up at the top.
            print(output.strip())
            
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, args)
        
    print("-" * 60)
    print(f"ЗАВЕРШЕНО: {description}")
    print("-" * 60)

def main():
    try:
        print("=" * 60)
        print("=== Автоматический запуск всего пайплайна RAU Parser ===")
        print(f"Время запуска: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        
        for desc, script in steps:
            run_step(desc, script)
            
        print("\n" + "="*60)
        print("✅✅✅ УСПЕХ! ✅✅✅")
        print("Все шаги выполнены.")
        print("Итоговый файл: filtered_companies_large_debts.xlsx")
        print("="*60)

    except Exception as e:
        print("\n" + "!"*60)
        print("❌❌❌ КРИТИЧЕСКАЯ ОШИБКА! ❌❌❌")
        print("Во время выполнения пайплайна произошла ошибка.")
        print(f"Подробности записаны в файл: {LOG_FILE}")
        print("!"*60)
        
        with open(LOG_FILE, "w", encoding='utf-8') as f:
            f.write(f"Ошибка произошла: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("="*40 + "\n")
            f.write(f"Ошибка в модуле: {e}\n\n")
            f.write("Полный трейсбек ошибки:\n")
            traceback.print_exc(file=f)
            
    finally:
        print("\nНажмите Enter для выхода...")
        input()

if __name__ == "__main__":
    main()