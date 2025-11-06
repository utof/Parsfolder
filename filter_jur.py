import pandas as pd
import re
import os

# Ключевые слова для юрлиц (расширено)
JUR_KEYWORDS = [
    "ООО", "ЗАО", "ОАО", "ПАО", "АО", "ИП", "ФГУП", "МУП", "ГУП", "ПТ", "ТСЖ", "ЖСК", "КФХ", "СНТ", "ПК", "СПК", "НКО", "АНО", "ФОНД", "КОМПАНИЯ", "ПРЕДПРИЯТИЕ", "ФИРМА", "СОЮЗ", "ОБЩЕСТВО", "ИНСТИТУТ", "УПРАВЛЯЮЩАЯ", "КОЛЛЕГИЯ", "АДВОКАТ", "БЮРО", "ПРОИЗВОДСТВЕННЫЙ", "ПРОИЗВОДСТВО", "ПРОИЗВОДСТВЕННАЯ", "ПРОИЗВОДСТВЕННОЕ"
]
# Ключевые слова для исключения регионов
EXCLUDE_REGIONS = [
    "Ханты-Мансий", "Ямало-Ненец", "Ненецк", "Алтайский", "Кемеров", "Архангел", "Иркут", "Коми", "Краснояр", "Забайкал", "Хабаровск", "Дагест", "Чечен", "Адыг", "Ингуш", "Кабардин", "Карачаево", "Северная Осет", "Тыва", "Амурск", "Магаданск", "Сахалин", "Еврейск", "Чукот", "Байконур", "Камчат", "Приморск" 
]
def is_fizlico(name):
    if not isinstance(name, str):
        return False
    
    # Убираем лишние пробелы
    name = name.strip()
    
    # ФИО: 2 и более слова, каждое только из букв/дефисов/апострофов
    parts = [p for p in name.replace('-', ' ').replace("'", ' ').split() if p]
    if len(parts) < 2:
        return False
    
    for part in parts:
        # Проверяем, что часть состоит только из букв, дефисов, апострофов
        if not re.fullmatch(r"[А-Яа-яA-Za-zёЁ\-']+", part):
            return False
    
    # Если все части состоят только из букв - это ФИО
    return True

def is_excluded_region(region):
    if not isinstance(region, str):
        return False
    region_lower = region.lower()
    for excl in EXCLUDE_REGIONS:
        if excl.lower() in region_lower:
            return True
    return False

def is_jur(name):
    if not isinstance(name, str):
        return False
    if is_fizlico(name):
        return False
    upper = name.upper()
    if any(word in upper for word in JUR_KEYWORDS):
        return True
    if '"' in name or '\'' in name or any(char.isdigit() for char in name):
        return True
    return False

def main(base_dir):
    outputs_dir = os.path.join(base_dir, "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    input_file = os.path.join(outputs_dir, "filtered_companies.xlsx")
    output_file = os.path.join(outputs_dir, "filtered_companies_jur.xlsx")

    df = pd.read_excel(input_file)
    keep_mask = []
    excluded_count = 0
    for idx, row in df.iterrows():
        name = row.get("Наименование", None)
        region = row.get("Регион", None)
        if is_excluded_region(region):
            excluded_count += 1
            keep_mask.append(False)
            continue
        if is_jur(name):
            keep_mask.append(True)
        else:
            excluded_count += 1
            keep_mask.append(False)
    filtered = df[keep_mask]
    filtered.to_excel(output_file, index=False)
    print(f"Сохранено {len(filtered)} юрлиц в {output_file}")
    print(f"Исключено строк: {excluded_count}")

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    main(script_dir)
