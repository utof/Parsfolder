import pandas as pd
import numpy as np
from datetime import datetime
import os
import json # For the mock function

# --- Configuration ---
# This section contains all the parameters you might want to change.

# Define the relevant reporting years.
# The task states "max 4 years". As of today, the last full reporting year is 2024.
# So we consider years 2024, 2023, 2022, 2021.
CURRENT_YEAR = datetime.now().year
LAST_REPORTING_YEAR = CURRENT_YEAR - 1 
REPORTING_YEARS = [str(year) for year in range(LAST_REPORTING_YEAR, LAST_REPORTING_YEAR - 4, -1)] # e.g., ['2024', '2023', '2022', '2021']

# Define the names for the new columns to be created.
# Using constants makes the code cleaner and avoids typos.
COL_REVENUE_MAX = 'Выручка max 4 года, руб.'
COL_ASSETS_MAX = 'Основные средства max 4 года, руб.'
COL_REVENUE_LAST = 'Выручка за последний период, руб.'
COL_ASSETS_LAST = 'Основные средства за последний период, руб.'
COL_LAST_REPORT_YEAR = 'Последняя отчетность'
COL_COMMENT = 'Комментарий'
FINANCIAL_COLS = [COL_REVENUE_MAX, COL_ASSETS_MAX, COL_REVENUE_LAST, COL_ASSETS_LAST]

# --- Placeholder for your external function ---
# This function simulates the behavior of your `run(inn)` function.
# Replace this with the actual import: `from your_module import run`
# def run(inn: str) -> dict:
#     """
#     This is a mock of your external `run(inn)` function.
#     It returns sample financial data based on the INN.
#     """
#     # Sample data to simulate different scenarios
#     sample_data = {
#         "7707083893": { # Sberbank - Good data
#             "Выручка": {"2024": "3500000", "2023": "3100000", "2022": "2800000", "2021": "2500000"},
#             "Основные средства": {"2024": "500000", "2023": "480000", "2022": "450000", "2021": "420000"}
#         },
#         "7706664260": { # A company with sparse data
#             "Выручка": {"2024": "101608", "2023": "", "2022": "24755"},
#             "Основные средства": {"2024": "13333", "2023": "", "2022": "0"}
#         },
#         "7728029110": { # A company with only one year of data
#              "Выручка": {"2023": "94208"}, "Основные средства": {}
#         },
#         "1234567890": { # A company with very old data
#             "Выручка": {"2020": "50000"}, "Основные средства": {"2020": "1000"}
#         },
#         "0987654321": {} # A company with no data at all
#     }
#     # Return data for the given INN, or an empty dict if not found
#     return sample_data.get(inn, {})


# --- Core Logic ---

def safe_to_numeric(series: pd.Series) -> pd.Series:
    """
    Safely converts a series to a numeric type.
    Empty strings and other non-numeric values become NaN (Not a Number).
    """
    return pd.to_numeric(series, errors='coerce')

def process_financial_json(financial_json: dict) -> pd.Series:
    """
    Processes the JSON output from `run(inn)` and calculates all required fields.

    Args:
        financial_json: A dictionary with financial data.

    Returns:
        A pandas Series containing the calculated values for the new columns.
    """
    revenue_data = financial_json.get('Выручка', {})
    assets_data = financial_json.get('Основные средства', {})

    # Create Series from the data for the relevant years, converting to numbers
    revenue_series = safe_to_numeric(pd.Series({year: revenue_data.get(year) for year in REPORTING_YEARS}))
    assets_series = safe_to_numeric(pd.Series({year: assets_data.get(year) for year in REPORTING_YEARS}))

    # --- Calculations ---
    # Multiply by 1000 as required. If a value is NaN, it remains NaN.
    revenue_max = revenue_series.max() * 1000
    assets_max = assets_series.max() * 1000

    # Find the most recent year with available data
    last_valid_revenue_year = revenue_series.last_valid_index()
    last_valid_assets_year = assets_series.last_valid_index()

    revenue_last = revenue_series.get(last_valid_revenue_year) * 1000 if last_valid_revenue_year else np.nan
    assets_last = assets_series.get(last_valid_assets_year) * 1000 if last_valid_assets_year else np.nan

    # --- Reporting Year and Comments Logic ---
    # Find all years that have *any* valid data (revenue or assets)
    reported_years = set(revenue_series.dropna().index) | set(assets_series.dropna().index)
    
    if reported_years:
        last_report_year = max(reported_years)
        if len(reported_years) < 2:
            comment = "сдавалась менее 2 раз"
        else:
            comment = ""
    else:
        last_report_year = "до 2021 года"
        comment = ""
        
    # --- Return calculated data as a Series ---
    return pd.Series({
        COL_REVENUE_MAX: revenue_max,
        COL_ASSETS_MAX: assets_max,
        # COL_REVENUE_LAST: revenue_last,
        # COL_ASSETS_LAST: assets_last,
        COL_LAST_REPORT_YEAR: last_report_year,
        # COL_COMMENT: comment
    })

# --- Main Execution ---

def main(script_dir):
    """
    Main function to run the entire ETL process.
    """
    input_csv = os.path.join(script_dir, 'filtered_companies_large_debts.xlsx')
    output_filename = os.path.join(script_dir, 'data_with_finances.xlsx')
    # 1. Load Data
    # Assuming the input file is 'input.csv' and has columns 'ИНН' and 'Регион'
    try:
        # Create a dummy CSV for demonstration purposes
        # dummy_df = pd.DataFrame({
        #     'ИНН': ["7707083893", "7706664260", "7728029110", "1234567890", "0987654321", "5029069967"],
        #     'Название компании': ["ПАО СБЕРБАНК", "ООО КОМПАНИЯ 1", "АО КОМПАНИЯ 2", "СТАРАЯ КОМПАНИЯ", "НЕТ ДАННЫХ", "КОМПАНИЯ ИЗ МО"],
        #     'Регион': ["Москва", "Москва", "Санкт-Петербург", "Москва", "Новосибирск", "Московская область"]
        # })
        # dummy_df.to_csv('input.csv', index=False)

        df = pd.read_excel(input_csv, dtype={'ИНН': str})
        print(f"Loaded {len(df)} rows from {input_csv}")
    except FileNotFoundError:
        print(f"Error: '{input_csv}' not found. Please create it with an 'ИНН' column.")
        return

    # 2. Process Data
    # Apply the `run` function and then the `process_financial_json` function to each row
    print("Processing financial data for each INN...")
    # The 'apply' function iterates through each row and builds a new DataFrame from the results
    financial_df = df['ИНН'].apply(run).apply(process_financial_json)
    
    # Join the new financial data back to the original DataFrame
    df = df.join(financial_df)
    print("Data processing complete.")

    # 3. Filter Data
    print("Filtering data based on the rules...")
    initial_rows = len(df)

    # Rule 1: Remove rows if 3 or more financial columns are empty ("нет данных")
    df.dropna(thresh=2, subset=FINANCIAL_COLS, inplace=True) # thresh=2 means at least 2 non-NA values must exist

    # Rule 2: Remove rows based on reporting status
    df = df[df[COL_LAST_REPORT_YEAR] != "до 2021 года"]
    df = df[df[COL_COMMENT] != "сдавалась менее 2 раз"]
    
    print(f"Filtered out {initial_rows - len(df)} rows. {len(df)} rows remaining.")

    # 4. Sort Data
    print("Sorting data...")
    # Create a temporary column for sorting by region
    df['is_moscow_region'] = df['Регион'].isin(['Москва', 'Московская область'])
    
    # Sort by Moscow region first (descending, so True comes first),
    # then by max revenue (descending)
    df.sort_values(by=['is_moscow_region', COL_REVENUE_MAX], ascending=[False, False], inplace=True)
    
    # Drop the temporary sorting column
    df.drop(columns='is_moscow_region', inplace=True)

    # 5. Save Results
    df.to_excel(output_filename, index=False, float_format='%.0f')  # Save floats as integers
    print(f"Successfully saved processed data to '{output_filename}'")


if __name__ == '__main__':
    script_dir = os.path.dirname(os.path.abspath(__file__))
    main(script_dir)