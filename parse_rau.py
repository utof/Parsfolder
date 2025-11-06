import pandas as pd
import os
from main import RauParser

def main(base_dir):
    parser = RauParser()
    outputs_dir = os.path.join(base_dir, "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    output_file = os.path.join(outputs_dir, "filtered_companies.xlsx")
    
    print("Собираем все организации с rau.nalog.gov.ru...")
    companies = parser.get_companies()
    if not companies:
        print("Не удалось получить данные с rau.nalog.gov.ru/legal-cases")
        exit(1)
    # Сохраняем все компании без фильтрации
    df = pd.DataFrame(companies)
    df.to_excel(output_file, index=False)
    print(f"Сохранено в {output_file}")

if __name__ == "__main__":
    # For standalone execution, use the script's directory as the base
    script_dir = os.path.dirname(os.path.abspath(__file__))
    main(script_dir)
