import subprocess
import sys
import os

PYTHON = "python"  # Явно используем python, чтобы exe не запускал сам себя

steps = [
    ("Шаг 1/4: Сбор компаний и ИНН с rau.nalog.gov.ru", "parse_rau.py"),
    ("Шаг 2/4: Фильтрация только юрлиц", "filter_jur.py"),
    ("Шаг 3/4: Парсинг долгов", ["parse_debts.py", "filtered_companies_jur.xlsx"]),
    ("Шаг 4/4: Формирование итогового Excel-файла", "create_filtered_excel.py"),
]

def run_step(description, script):
    print(f"\n{description}")
    if isinstance(script, list):
        script_path = script[0]
    else:
        script_path = script
    if not os.path.exists(script_path):
        print(f"[ОШИБКА] Не найден файл {script_path}")
        sys.exit(1)
    try:
        if isinstance(script, list):
            result = subprocess.run([PYTHON] + script, check=True)
        else:
            result = subprocess.run([PYTHON, script], check=True)
        print(f"[OK] {description}")
    except subprocess.CalledProcessError as e:
        print(f"[ОШИБКА] {description}")
        sys.exit(1)

def main():
    print("=== Автоматический запуск всего пайплайна RAU Parser ===")
    for desc, script in steps:
        run_step(desc, script)
    print("\n=== Готово! Итоговый файл: filtered_companies_large_debts.xlsx ===")

if __name__ == "__main__":
    main() 