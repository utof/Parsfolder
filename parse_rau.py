import pandas as pd
from main import RauParser

def main():
    parser = RauParser()
    print("Собираем все организации с rau.nalog.gov.ru...")
    companies = parser.get_companies()
    if not companies:
        print("Не удалось получить данные с rau.nalog.gov.ru/legal-cases")
        exit(1)
    # Сохраняем все компании без фильтрации
    df = pd.DataFrame(companies)
    df.to_excel("filtered_companies.xlsx", index=False)
    print("Сохранено в filtered_companies.xlsx")

if __name__ == "__main__":
    main()
