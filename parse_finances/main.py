import pandas as pd
import numpy as np
from datetime import datetime
import os
import json
import time
import threading
import sys
import subprocess
from loguru import logger  # Added for logging

# Гарантированная установка необходимых модулей
def _ensure_dependencies():
    """Гарантирует, что все необходимые зависимости установлены."""
    required_modules = [
        ('twocaptcha', '2captcha-python'),  # Правильный пакет: 2captcha-python
        ('patchright', 'patchright'),
        ('playwright', 'playwright'),
        ('keyboard', 'keyboard')
    ]
    
    for module_name, package in required_modules:
        try:
            __import__(module_name)
        except ImportError:
            print(f"⚠️  Модуль {module_name} не найден. Устанавливаем {package}...")
            try:
                subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', package])
                print(f"✅ {package} установлен успешно!")
            except Exception as e:
                print(f"❌ Ошибка при установке {package}: {e}")

_ensure_dependencies()

from .playwright_scraper import Scraper
try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False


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

# --- Dynamic Sleep Configuration ---
class SleepConfig:
    '''
    gptNote: On Linux or macOS, you might need to run the script with sudo for the keyboard listening to work.
    '''
    def __init__(self, mean=1.0, sigma=1.0, step=0.5):
        self.mean = mean
        self.sigma = sigma
        self.step = step
        self.lock = threading.Lock()

    def change_mean(self, delta):
        with self.lock:
            prev_val = self.mean
            self.mean = max(0, self.mean + delta) # Prevent negative mean
            print(f"\n[CONTROL] Average sleep time changed from {prev_val:.1f}s to {self.mean:.1f}s")

    def change_sigma(self, delta):
        with self.lock:
            prev_val = self.sigma
            self.sigma = max(0.1, self.sigma + delta) # Prevent non-positive sigma
            print(f"\n[CONTROL] Sleep time sigma changed from {prev_val:.1f} to {self.sigma:.1f}")

    def get_sleep_time(self):
        with self.lock:
            # Generate a sleep time from a normal distribution
            sleep_duration = np.random.normal(self.mean, self.sigma)
        # Ensure sleep time is not negative
        return max(0, sleep_duration)

def keyboard_listener(config: SleepConfig, stop_event: threading.Event):
    """Listens for keyboard input to adjust sleep parameters."""
    if not KEYBOARD_AVAILABLE:
        print("\n[INFO] Keyboard module not available. Real-time controls disabled.")
        print("       (This is normal in Docker or when running without sudo)")
        return
    
    print("\n--- Real-time Controls ---")
    print("Left/Right Arrows: Adjust average sleep time.")
    print("Up/Down Arrows: Adjust sleep time sigma (randomness).")
    print("--------------------------\n")

    while not stop_event.is_set():
        try:
            event = keyboard.read_event()
            if event.event_type == keyboard.KEY_DOWN:
                if event.name == 'left':
                    config.change_mean(-config.step)
                elif event.name == 'right':
                    config.change_mean(config.step)
                elif event.name == 'down':
                    config.change_sigma(-config.step)
                elif event.name == 'up':
                    config.change_sigma(config.step)
        except Exception as e:
            # This can happen if the script doesn't have the right permissions
            if not stop_event.is_set():
                print(f"\n[WARNING] Could not read keyboard input: {e}")
                print("          Run with sudo or as administrator if needed.")
            break
        time.sleep(0.1) # Small delay to prevent high CPU usage

# --- Core Logic ---
def get_financial_from_dump(base_dir: str, inn: str):
    """
    Read 'financial_data.json' and return the entry for the given INN.
    Returns {} if INN not found or file is missing/invalid.
    """
    path = os.path.join(base_dir, "financial_data.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data.get(inn, {})
        return {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def safe_to_numeric(series: pd.Series) -> pd.Series:
    """
    Safely converts a series to a numeric type.
    Empty strings and other non-numeric values become NaN (Not a Number).
    """
    return pd.to_numeric(series, errors='coerce')

from collections.abc import Mapping

def _as_year_dict(value) -> dict:
    """
    Normalize possible shapes:
    - dict of years: {"2024": "123", ...}
    - nested dict:   {"values": {"2024": "123", ...}}
    - anything else (float/NaN/None): -> {}
    """
    if isinstance(value, Mapping):
        if "values" in value and isinstance(value["values"], Mapping):
            return value["values"]
        return value
    # treat scalars/NaN as no data
    return {}

def process_financial_json(financial_json) -> pd.Series:
    # Note: when called via DataFrame.apply(axis=1), financial_json is a Series.
    # Series.get(...) works like dict.get(...), so this is fine.
    revenue_raw = financial_json.get('Выручка', {})
    assets_raw  = financial_json.get('Основные средства', {})

    revenue_data = _as_year_dict(revenue_raw)
    assets_data  = _as_year_dict(assets_raw)

    # Build series for the target years, coercing to numbers
    revenue_series = safe_to_numeric(pd.Series({y: revenue_data.get(y) for y in REPORTING_YEARS}))
    assets_series  = safe_to_numeric(pd.Series({y: assets_data.get(y)  for y in REPORTING_YEARS}))

    # Calculations (×1000 as required)
    revenue_max = revenue_series.max() * 1000
    assets_max  = assets_series.max()  * 1000

    # Most recent year with data:
    # Because REPORTING_YEARS is in descending order, use first_valid_index()
    last_valid_revenue_year = revenue_series.first_valid_index()
    last_valid_assets_year  = assets_series.first_valid_index()

    revenue_last = revenue_series.get(last_valid_revenue_year) * 1000 if last_valid_revenue_year else np.nan
    assets_last  = assets_series.get(last_valid_assets_year)  * 1000 if last_valid_assets_year  else np.nan

    # Reporting year & comment
    reported_years = set(revenue_series.dropna().index) | set(assets_series.dropna().index)
    last_report_year = "до 2021 года"
    comment = "сдавалась менее 2 раз"
    if reported_years:
        last_report_year = max(reported_years)  # string compare is fine because all are 'YYYY'
        if len(reported_years) >= 2:
            comment = ""

    return pd.Series(
        {
            COL_REVENUE_MAX:  revenue_max,
            COL_ASSETS_MAX:   assets_max,
            COL_REVENUE_LAST: revenue_last,
            COL_ASSETS_LAST:  assets_last,
            COL_LAST_REPORT_YEAR: last_report_year,
            COL_COMMENT:      comment
        }
    )

# --- Logging Setup ---
def setup_logger(base_dir):
    """Setup loguru logger to write to a file in JSON format for analysis."""
    log_file = os.path.join(base_dir, "scraper_events.log")
    logger.remove()  # Remove default handler
    logger.add(
        log_file,
        format="{message}",
        serialize=True,  # Output as JSON
        level="INFO"
    )
    return logger

# --- Main Execution ---

def main(base_dir):
    """
    Main function to run the entire ETL process.
    """
    outputs_dir = os.path.join(base_dir, "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    input_csv = os.path.join(outputs_dir, 'filtered_companies_large_debts.xlsx')
    output_filename = os.path.join(outputs_dir, 'filtered_companies_with_financial_data.xlsx')
    dump_filepath = os.path.join(base_dir, "financial_data.json")

    # Setup logger
    scraper_logger = setup_logger(base_dir)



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
    # Set up dynamic sleep and keyboard listener
    sleep_config = SleepConfig()
    stop_listener_event = threading.Event()
    listener_thread = threading.Thread(
        target=keyboard_listener, args=(sleep_config, stop_listener_event), daemon=True
    )
    listener_thread.start()

    print("Processing financial data for each INN...")
    scraper = Scraper(headless=False)

    # Load the entire cache from the dump file at the beginning
    try:
        with open(dump_filepath, "r", encoding="utf-8") as f:
            financial_results_cache = json.load(f)
        if not isinstance(financial_results_cache, dict):
            financial_results_cache = {} # Ensure it's a dict
    except (FileNotFoundError, json.JSONDecodeError):
        financial_results_cache = {}

    financial_results_list = []
    for idx, inn in enumerate(df['ИНН']):
        # 1) Try from cache
        cached = financial_results_cache.get(inn)

        financial_json = {}
        # financial_json = cached
        if cached and isinstance(cached, dict) and cached.get("Выручка") is not None:
            financial_json = cached
            print(f"[CACHE] Used dump for row {idx} ({inn})")
            # Log cache hit
            scraper_logger.info({
                "event": "cache_hit",
                "timestamp": datetime.now().isoformat(),
                "row_index": idx,
                "inn": inn,
                "sleep_time": 0.0,
                "captcha_encountered": False
            })
        else:
            # Sleep for a variable amount of time
            sleep_time = sleep_config.get_sleep_time()
            print(f"Sleeping for {sleep_time:.2f} seconds...")
            time.sleep(sleep_time)

            # Log pre-scrape event
            # scrape_start_time = datetime.now()
            # scraper_logger.info({
            #     "event": "scrape_start",
            #     "timestamp": scrape_start_time.isoformat(),
            #     "row_index": idx,
            #     "inn": inn,
            #     "sleep_time": sleep_time,
            #     "mean_sleep_config": sleep_config.mean,
            #     "sigma_sleep_config": sleep_config.sigma
            # })

            # 2) Fall back to scraper
            try:
                financial_json = scraper.get_financial_data_for_inn(inn)
                # captcha_encountered = hasattr(scraper, '_last_scrape_had_captcha') and scraper._last_scrape_had_captcha
                # print(f"[SCRAPER] Fetched data for row {idx} ({inn})")
                # # Log scrape result
                # scraper_logger.info({
                #     "event": "scrape_complete",
                #     "timestamp": datetime.now().isoformat(),
                #     "row_index": idx,
                #     "inn": inn,
                #     "duration_seconds": (datetime.now() - scrape_start_time).total_seconds(),
                #     "captcha_encountered": captcha_encountered,
                #     "result_empty": len(financial_json) == 0
                # })

                # Update cache with new data
                financial_results_cache[inn] = financial_json
                # Update dump on every iteration to save progress
                with open(dump_filepath, "w", encoding="utf-8") as f:
                    json.dump(financial_results_cache, f, ensure_ascii=False, indent=2)
                    
            except Exception as e:
                # Log scrape error
                scraper_logger.error({
                    "event": "scrape_error",
                    "timestamp": datetime.now().isoformat(),
                    "row_index": idx,
                    "inn": inn,
                    "error_message": str(e),
                    "error_type": type(e).__name__
                })
                print(f"[ERROR] Failed to fetch data for row {idx} ({inn}): {e}")
                financial_json = {}  # fallback to empty

        financial_results_list.append(financial_json)


    scraper.close() # Close the browser when done

    # Stop the keyboard listener thread
    print("Processing finished. Stopping keyboard listener.")
    stop_listener_event.set()
    # A small trick to unblock keyboard.read_event() if it's waiting (только если keyboard доступен)
    if KEYBOARD_AVAILABLE:
        try:
            keyboard.press_and_release('esc')
        except Exception:
            pass  # Ignore errors, keyboard may not be available
    listener_thread.join(timeout=1)

    # Process the collected JSON data
    financial_df = pd.DataFrame(financial_results_list).apply(process_financial_json, axis=1)

    # Join the new financial data back to the original DataFrame
    df = df.join(financial_df)
    print("Data processing complete.")

    # 3. Filter Data
    print("Filtering data based on the rules...")
    initial_rows = len(df)
    
    # Проверка на пустой DataFrame
    if len(df) == 0:
        print("Warning: DataFrame is empty. No data to process.")
        # Create empty output file
        df.to_excel(output_filename, index=False)
        print(f"Created empty output file: {output_filename}")
        return

    # Rule 1: Remove rows if 3 or more financial columns are empty ("нет данных")
    # Check if FINANCIAL_COLS exist in the DataFrame before calling dropna
    existing_financial_cols = [col for col in FINANCIAL_COLS if col in df.columns]
    if len(existing_financial_cols) >= 2:  # Need at least 2 columns for thresh=2
        df.dropna(thresh=2, subset=existing_financial_cols, inplace=True) # thresh=2 means at least 2 non-NA values must exist
    else:
        print(f"Warning: Financial columns {FINANCIAL_COLS} not found in DataFrame. Skipping financial data filtering.")

    # Rule 2: Remove rows based on reporting status (проверяем существование столбцов)
    if COL_LAST_REPORT_YEAR in df.columns:
        df = df[df[COL_LAST_REPORT_YEAR] != "до 2021 года"]
    else:
        print(f"Warning: Column '{COL_LAST_REPORT_YEAR}' not found. Skipping this filter.")
    
    if COL_COMMENT in df.columns:
        df = df[df[COL_COMMENT] != "сдавалась менее 2 раз"]
    else:
        print(f"Warning: Column '{COL_COMMENT}' not found. Skipping this filter.")

    print(f"Filtered out {initial_rows - len(df)} rows. {len(df)} rows remaining.")


    # 4. Sort Data
    if len(df) > 0:
        print("Sorting data...")
        # Create a temporary column for sorting by region
        if 'Регион' in df.columns:
            df['is_moscow_region'] = df['Регион'].isin(['Москва', 'Московская область'])
            
            # Sort by Moscow region first (descending, so True comes first),
            # then by max revenue (descending) if that column exists
            sort_columns = ['is_moscow_region']
            sort_ascending = [False]
            
            if COL_REVENUE_MAX in df.columns:
                sort_columns.append(COL_REVENUE_MAX)
                sort_ascending.append(False)
            
            df.sort_values(by=sort_columns, ascending=sort_ascending, inplace=True)
            
            # Drop the temporary sorting column
            df.drop(columns='is_moscow_region', inplace=True)
        else:
            print("Warning: 'Регион' column not found. Skipping sorting.")
    else:
        print("Skipping sort - no data to sort")

    # 5. Save Results
    df.to_excel(output_filename, index=False, float_format='%.0f')  # Save floats as integers
    print(f"Successfully saved processed data to '{output_filename}'")

if __name__ == '__main__':
    # When run directly, assume the script is in a subfolder of the main project directory.
    # The parent directory contains the data files.
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(script_dir)
    main(parent_dir)