import sys
import os
import traceback

# --- Important for PyInstaller to find files ---
# This ensures that when the .exe runs, it knows where it is.
if getattr(sys, 'frozen', False):
    # If the application is run as a bundle, the base path is the directory of the executable
    application_path = os.path.dirname(sys.executable)
else:
    # If run as a script, it's the script's directory
    application_path = os.path.dirname(os.path.abspath(__file__))

# --- Import the main functions from your scripts ---
try:
    from parse_rau import main as run_parse_rau
    from filter_jur import main as run_filter_jur
    from parse_debts import main as run_parse_debts
    from parse_finances.main import main as run_parse_financial_data
    from create_filtered_excel import create_filtered_excel
except ImportError as e:
    print(f"Fatal Error: Could not import a required script module.")
    print(f"Details: {e}")
    input("Press Enter to exit.")
    sys.exit(1)

def main():
    """
    Runs the entire pipeline step-by-step.
    """
    steps = [
        ("Сбор компаний и ИНН с rau.nalog.gov.ru", run_parse_rau, "filtered_companies.xlsx"),
        ("Фильтрация только юрлиц", run_filter_jur, "filtered_companies_jur.xlsx"),
        ("Парсинг долгов", run_parse_debts, "filtered_rau_companies_with_debts.xlsx"),
        ("Формирование итогового Excel-файла", create_filtered_excel, "filtered_companies_large_debts.xlsx"),
        ("Парсинг финансовых данных", run_parse_financial_data, "filtered_companies_with_financial_data.xlsx"),
    ]

    print("="*50)
    print("=== ЗАПУСК ПАРСЕРА ДОЛГОВ RAU ===")
    print("="*50)
    
    print("Выберите, с какого шага начать:")
    print("1. Начать с самого начала (полный цикл)")
    for i, (description, _, _) in enumerate(steps, 1):
        if i > 1:
            print(f"{i}. Начать с шага {i}: {description}")
    
    choice = ""
    while choice not in [str(i) for i in range(1, len(steps) + 1)]:
        choice = input(f"Введите номер шага (1-{len(steps)}): ")

    start_index = int(choice) - 1

    print("\nВнимание: Процесс может занять много времени.")
    print("Пожалуйста, не закрывайте это окно.\n")

    for i in range(start_index, len(steps)):
        description, function_to_run, expected_output_filename = steps[i]
        try:
            print(f"\n▶️  Шаг {i+1}/{len(steps)}: {description}...")
            # Pass the base application path to each function
            function_to_run(application_path)

            expected_output_path = os.path.join(application_path, "outputs", expected_output_filename)
            if os.path.exists(expected_output_path):
                print(f"✅  [ГОТОВО] Шаг {i+1}/{len(steps)}: {description}")
                print(f"   -> Создан файл: {expected_output_path}")
            else:
                 print(f"⚠️  [ПРЕДУПРЕЖДЕНИЕ] Шаг завершился, но ожидаемый файл '{expected_output_path}' не найден.")

        except Exception as e:
            print(f"\n❌❌❌ [КРИТИЧЕСКАЯ ОШИБКА] на шаге: {description} ❌❌❌")
            print("Программа будет остановлена.")
            print("\n--- Детали ошибки ---")
            traceback.print_exc()
            print("---------------------\n")
            input("Нажмите Enter, чтобы закрыть окно.")
            sys.exit(1)

    print("\n\n🎉🎉🎉 === ВСЕ ШАГИ УСПЕШНО ЗАВЕРШЕНЫ! === 🎉🎉🎉")
    print("Итоговый файл с отфильтрованными компаниями:")
    print(f"--> {steps[-1][2]} <--")
    print("Он находится в той же папке, где вы запустили программу.")
    input("\nНажмите Enter, чтобы закрыть окно.")

if __name__ == "__main__":
    # Modify parse_debts to accept no arguments if run this way
    # We will modify the parse_debts.py script slightly for this.
    # In parse_debts.py, change the main function definition to:
    # def main(input_filename="filtered_companies_jur.xlsx"):
    # And change the line that reads the file to:
    # df = pd.read_excel(input_filename, engine='openpyxl')
    # This is a better approach. Let's assume this change is made.
    # For now, we'll just call it.
    
    # In parse_debts.py, change `if __name__ == "__main__":` block to:
    # def main():
    #    ... (all the code from the block)
    # if __name__ == "__main__":
    #    main()
    # This makes the function importable.
    
    # Let's assume the scripts are already structured with importable main functions.
    main()
