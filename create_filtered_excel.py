import pandas as pd
import re
import os

def create_filtered_excel(base_dir):
    """
    Создает Excel файл с организациями, у которых:
    - сумма долга больше 100 млн руб
    - ИЛИ в ячейке написано 'Подозрительная сумма (ЧИСЛО)', где ЧИСЛО > 100_000_000
    - ИЛИ в ячейке написано 'Нет данных' И в названии есть МУП/ГУП/ФГУП (без учета регистра)
    """
    outputs_dir = os.path.join(base_dir, "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    input_file = os.path.join(outputs_dir, "filtered_rau_companies_with_debts.xlsx")
    output_file = os.path.join(outputs_dir, "filtered_companies_large_debts.xlsx")
    try:
        df = pd.read_excel(input_file)
        print(f"Загружено {len(df)} записей из исходного файла")
        debt_column = 'Сумма долга ФНС'
        name_column = 'Наименование'
        if debt_column not in df.columns or name_column not in df.columns:
            print(f"Колонка '{debt_column}' или '{name_column}' не найдена!")
            return

        debt_str = df[debt_column].astype(str).str.strip()
        debt_str_lower = debt_str.str.lower()
        name_str = df[name_column].astype(str).str.upper()

        # 1. Сумма долга > 100 млн
        debt_numeric = pd.to_numeric(debt_str.str.replace(' ', '').str.replace(',', ''), errors='coerce')
        if not isinstance(debt_numeric, pd.Series):
            debt_numeric = pd.Series(debt_numeric, dtype='float64')
        else:
            debt_numeric = debt_numeric.astype('float64')
        large_debt_mask = debt_numeric > 100_000_000

        # 2. "Подозрительная сумма (ЧИСЛО)", где ЧИСЛО > 100_000_000
        def suspicious_sum_check(val):
            match = re.match(r'^Подозрительная сумма \((\d+)\)$', str(val).strip())
            if match:
                try:
                    num = int(match.group(1))
                    return num > 100_000_000
                except Exception:
                    return False
            return False
        suspicious_mask = debt_str.apply(suspicious_sum_check)

        # 3. "Нет данных" только для МУП/ГУП/ФГУП
        is_no_data = debt_str_lower == 'нет данных'
        is_mup_gup_fgup = name_str.str.contains('МУП') | name_str.str.contains('ГУП') | name_str.str.contains('ФГУП')
        no_data_mask = is_no_data & is_mup_gup_fgup

        # Итоговая маска
        final_mask = large_debt_mask | suspicious_mask | no_data_mask
        filtered_df = df[final_mask].copy()

        print(f"Найдено {len(filtered_df)} записей, соответствующих критериям")
        filtered_df.to_excel(output_file, index=False)
        print(f"Результат сохранен в файл: {output_file}")
        # print("\nПервые записи из отфильтрованных данных:")
        # print(filtered_df.head())
    except Exception as e:
        print(f"Ошибка при обработке файла: {e}")

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    create_filtered_excel(script_dir)
