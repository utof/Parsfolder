import pandas as pd
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options

from bs4 import BeautifulSoup
import random
from datetime import datetime, timedelta
import sys
import os

# --- КЭШ: Импортируем наш новый менеджер кэша ---
from cache_manager import INNCache
# --- КЭШ: КОНЕЦ ---

# --- Список User-Agent'ов для ротации ---
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

# --- Chrome options/proxy с ротацией ---
def get_chrome_options_with_proxy():
    chrome_options = Options()
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # Ротация User-Agent
    user_agent = random.choice(USER_AGENTS)
    chrome_options.add_argument(f"--user-agent={user_agent}")
    
    # Дополнительные антидетект настройки
    chrome_options.add_argument('--disable-web-security')
    chrome_options.add_argument('--allow-running-insecure-content')
    chrome_options.add_argument('--disable-features=VizDisplayCompositor')
    chrome_options.add_argument('--disable-extensions')
    chrome_options.add_argument('--disable-plugins')
    chrome_options.add_argument('--disable-images')
    # chrome_options.add_argument('--disable-javascript') # Disabling JS can break sites
    # chrome_options.add_argument('--disable-css')
    
    # Отключаем логи и ошибки
    chrome_options.add_argument('--log-level=3')
    chrome_options.add_argument('--silent')
    chrome_options.add_argument('--disable-logging')
    
    # Случайные размеры окна
    width = random.randint(1024, 1920)
    height = random.randint(768, 1080)
    chrome_options.add_argument(f'--window-size={width},{height}')
    
    return chrome_options

# --- Улучшенная функция извлечения суммы с fallback ---
def extract_amount_with_fallback(text):
    """Извлекает сумму с множественными fallback методами"""
    if not text:
        return 0
    
    # Очистка текста от всех невидимых символов
    text_clean = re.sub(r'[\s\u00A0\u2009\u202f\u200B\uFEFF]+', ' ', text)
    text_clean = text_clean.strip()
    
    # Метод 1: Стандартный regex с опциональными пробелами
    patterns = [
        r'на\s*сумму\s*([\d.,]+)\s*(млн|тыс|млрд)?\s*руб',
        r'([\d]+[\d.,]*)\s*(млн|тыс|млрд)?\s*руб',
        r'сумма[:\s]*([\d.,]+)\s*(млн|тыс|млрд)?\s*руб',
        r'([\d.,]+)\s*(млн|тыс|млрд)?\s*руб',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text_clean, re.IGNORECASE)
        if match:
            amount_str = match.group(1).replace(',', '.').replace(' ', '')
            multiplier = match.group(2)
            try:
                amount = float(amount_str)
                if multiplier == 'млн':
                    amount *= 1000000
                elif multiplier == 'тыс':
                    amount *= 1000
                elif multiplier == 'млрд':
                    amount *= 1000000000
                return int(amount)
            except ValueError:
                continue
    
    # Метод 2: Ищем первое число и определяем множитель по контексту
    numbers = re.findall(r'([\d.,]+)', text_clean)
    if numbers:
        try:
            # Берем первое число
            amount_str = numbers[0].replace(',', '.').replace(' ', '')
            amount = float(amount_str)
            
            # Определяем множитель по тексту после числа
            text_after = text_clean[text_clean.find(numbers[0]) + len(numbers[0]):]
            if 'млн' in text_after.lower():
                amount *= 1000000
            elif 'тыс' in text_after.lower():
                amount *= 1000
            elif 'млрд' in text_after.lower():
                amount *= 1000000000
            
            return int(amount)
        except ValueError:
            pass
    
    # Метод 3: Ищем любые числа и берем максимальное
    all_numbers = re.findall(r'(\d+(?:\.\d+)?)', text_clean)
    if all_numbers:
        try:
            max_number = max([float(num) for num in all_numbers])
            # Определяем множитель по контексту
            if 'млн' in text_clean.lower():
                max_number *= 1000000
            elif 'тыс' in text_clean.lower():
                max_number *= 1000
            elif 'млрд' in text_clean.lower():
                max_number *= 1000000000
            
            return int(max_number)
        except ValueError:
            pass
    
    return 0

# --- Улучшенные антибан паузы ---
def smart_pause():
    """Умная пауза с рандомизацией"""
    # Базовая пауза 5-7 секунд
    base_pause = random.uniform(5, 7)
    
    # Дополнительная случайная пауза (20% вероятность)
    if random.random() < 0.2:
        extra_pause = random.uniform(3, 8)
        base_pause += extra_pause
        print(f"[АНТИБАН] Дополнительная пауза: +{extra_pause:.2f} сек")
    
    # Очень редкая длинная пауза (5% вероятность)
    if random.random() < 0.05:
        long_pause = random.uniform(10, 20)
        base_pause += long_pause
        print(f"[АНТИБАН] Длинная пауза: +{long_pause:.2f} сек")
    
    print(f"[АНТИБАН] Общая пауза: {base_pause:.2f} сек")
    time.sleep(base_pause)

# --- Парсинг долгов с list-org.com ---
def find_debt_table_by_header(driver):
    try:
        debt_headers = driver.find_elements(By.XPATH, "//h6[contains(text(), 'Суммы недоимки') or contains(text(), 'задолженности') or contains(text(), 'долг')]")
        if not debt_headers:
            return None
        for header in debt_headers:
            try:
                table = header.find_element(By.XPATH, "following-sibling::div//table")
                if table:
                    return table
            except Exception:
                continue
        return None
    except Exception:
        return None

def find_debt_table_by_dynamic_selector(driver):
    try:
        for i in range(13, 27):
            selector = f"body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child({i}) > div"
            try:
                div_element = WebDriverWait(driver, 2).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                tables = div_element.find_elements(By.TAG_NAME, "table")
                if not tables:
                    continue
                for table in tables:
                    table_text = table.text.lower()
                    if any(keyword in table_text for keyword in ['долг', 'задолженность', 'сумма', 'всего', 'итого', 'руб', '₽', 'налог', 'штраф']):
                        if any(exclude_keyword in table_text for exclude_keyword in ['выплат', 'перечисл', 'оплат', 'платеж']):
                            continue
                        return table
                if tables:
                    return tables[0]
            except Exception:
                continue
        return None
    except Exception:
        return None

def _parse_table_from_element(table_element):
    try:
        rows = table_element.find_elements(By.TAG_NAME, "tr")
        if not rows or len(rows) < 2:
            return 0
        header_cells = rows[0].find_elements(By.TAG_NAME, "td")
        if not header_cells:
            header_cells = rows[0].find_elements(By.TAG_NAME, "th")
        total_idx = -1
        for i, cell in enumerate(header_cells):
            cell_text = cell.text.strip().lower()
            if 'всего' in cell_text:
                total_idx = i
                break
        if total_idx == -1:
            for i, cell in enumerate(header_cells):
                cell_text = cell.text.strip().lower()
                if any(keyword in cell_text for keyword in ['итого', 'сумма', 'долг', 'задолженность', 'руб', '₽']):
                    total_idx = i
                    break
        if total_idx == -1:
            total_idx = len(header_cells) - 1
        debt_sum = 0
        for row in rows[1:]:
            cells = row.find_elements(By.TAG_NAME, "td")
            if not cells or len(cells) <= abs(total_idx):
                continue
            year_cell = cells[0].text.strip()
            if year_cell == '2025':
                val = cells[total_idx].text
                num = re.sub(r"[\s\u00A0,]", "", val)
                num = num.replace(".", "")
                num = re.sub(r"[^\d]", "", num)
                if num:
                    try:
                        value = int(num)
                        if 0 <= value <= 999999999999:
                            debt_sum += value
                    except Exception:
                        continue
        return debt_sum
    except Exception:
        return 0

def _parse_table_bs4(page_source):
    try:
        soup = BeautifulSoup(page_source, 'html.parser')
        # Сначала ищем таблицу с классом 'tt', если нет — любую таблицу
        table = soup.find('table', class_='tt')
        if not table:
            table = soup.find('table')
        if not table:
            return 0
        
        # Проверяем, что table - это Tag, а не NavigableString
        if not hasattr(table, 'find_all'):
            return 0
            
        rows = table.find_all('tr')
        if not rows or len(rows) < 2:
            return 0
        try:
            if hasattr(rows[0], 'find_all'):
                header_elements = rows[0].find_all(['td', 'th'])
                headers = []
                for th in header_elements:
                    if hasattr(th, 'get_text'):
                        headers.append(th.get_text().strip().lower())
            else:
                headers = []
        except (AttributeError, TypeError):
            headers = []
        total_idx = -1
        for i, header in enumerate(headers):
            if 'всего' in header:
                total_idx = i
                break
        if total_idx == -1:
            for i, header in enumerate(headers):
                if any(keyword in header for keyword in ['итого', 'сумма', 'долг']):
                    total_idx = i
                    break
        if total_idx == -1:
            total_idx = len(headers) - 1
        debt_sum = 0
        for row in rows[1:]:
            cells = row.find_all(['td', 'th'])
            if not cells or len(cells) <= abs(total_idx):
                continue
            year_cell = cells[0].get_text().strip()
            if year_cell == '2025':
                val = cells[total_idx].get_text()
                num = re.sub(r"[\s\u00A0,]", "", val)
                num = num.replace(".", "")
                num = re.sub(r"[^\d]", "", num)
                if num:
                    try:
                        value = int(num)
                        if 0 <= value <= 999999999999:
                            debt_sum += value
                    except Exception:
                        continue
        return debt_sum
    except Exception:
        return 0

def get_listorg_debt_sum(inn, driver=None):
    """Парсинг долгов с list-org.com"""
    MAX_WAIT = 30
    close_driver = False
    if driver is None:
        chrome_options = get_chrome_options_with_proxy()
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
        close_driver = True
    
    try:
        url = "https://www.list-org.com"
        driver.get(url)
        
        # Умная антибан пауза
        smart_pause()
        
        try:
            search_input = WebDriverWait(driver, MAX_WAIT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='val'], input[type='text']"))
            )
        except Exception as e:
            print(f"  [list-org] Не найдено поле поиска для ИНН {inn}: {e}")
            return 0
        search_input.clear()
        search_input.send_keys(inn)
        try:
            search_btn = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button.btn-primary, button[type='submit'], input[type='submit']"))
            )
            search_btn.click()
        except Exception as e:
            print(f"  [list-org] Не найдена кнопка 'Поиск' для ИНН {inn}: {e}")
            return 0
        try:
            org_link = WebDriverWait(driver, MAX_WAIT).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "a[href*='/company/'], a[href*='/org/']"))
            )
            org_link.click()
        except Exception as e:
            print(f"  [list-org] Не найдена ссылка на организацию для ИНН {inn}: {e}")
            return 0
        # Прокрутка и ожидание загрузки
        last_height = driver.execute_script("return document.body.scrollHeight")
        scroll_attempts = 0
        max_scroll_attempts = 5
        while scroll_attempts < max_scroll_attempts:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            scroll_attempts += 1
        time.sleep(3)
        page_source = driver.page_source
        # Каскадный перебор методов поиска таблицы
        # 1. Динамический селектор
        table = find_debt_table_by_dynamic_selector(driver)
        if table:
            debt_sum = _parse_table_from_element(table)
            if debt_sum is not None and debt_sum > 0:
                print(f"  [list-org] ИНН {inn}: Сумма долга = {debt_sum}")
                return debt_sum
        # 2. По заголовку
        table = find_debt_table_by_header(driver)
        if table:
            debt_sum = _parse_table_from_element(table)
            if debt_sum is not None and debt_sum > 0:
                print(f"  [list-org] ИНН {inn}: Сумма долга = {debt_sum}")
                return debt_sum
        # 3. BeautifulSoup
        debt_sum = _parse_table_bs4(page_source)
        if debt_sum is not None and debt_sum > 0:
            print(f"  [list-org] ИНН {inn}: Сумма долга = {debt_sum}")
            return debt_sum
        # 4. pandas
        try:
            tables = pd.read_html(page_source)
            for df in tables:
                total_col = None
                for col in df.columns:
                    col_lower = str(col).lower()
                    if any(keyword in col_lower for keyword in ['всего', 'итого', 'сумма', 'долг', 'задолженность', 'руб', '₽']):
                        total_col = col
                        break
                if total_col is None and len(df.columns) > 0:
                    total_col = df.columns[-1]
                if total_col is not None:
                    mask = df.iloc[:,0].astype(str).str.strip() == '2025'
                    vals = df.loc[mask, total_col].astype(str)
                    s = 0
                    for val in vals:
                        num = re.sub(r"[\s\u00A0,]", "", val)
                        num = num.replace(".", "")
                        num = re.sub(r"[^\d]", "", num)
                        if num:
                            try:
                                value = int(num)
                                if 0 <= value <= 999999999999:
                                    s += value
                            except Exception:
                                continue
                    if s > 0:
                        print(f"  [list-org] ИНН {inn}: Сумма долга = {s}")
                        return s
        except Exception:
            pass
        # 5. Selenium напрямую
        try:
            tables = driver.find_elements(By.TAG_NAME, "table")
            for table in tables:
                debt_sum = _parse_table_from_element(table)
                if debt_sum is not None and debt_sum > 0:
                    print(f"  [list-org] ИНН {inn}: Сумма долга = {debt_sum}")
                    return debt_sum
        except Exception:
            pass
        print(f"  [list-org] ИНН {inn}: Данные не найдены")
        return 0
    finally:
        if close_driver:
            driver.quit()

def get_companium_debt_sum(inn, driver=None):
    """Парсинг долгов с companium.ru"""
    MAX_WAIT = 30
    close_driver = False
    if driver is None:
        chrome_options = get_chrome_options_with_proxy()
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
        close_driver = True
    
    try:
        url = "https://companium.ru/"
        driver.get(url)
        
        # Умная антибан пауза
        smart_pause()
        
        # Находим поле поиска
        try:
            search_input = WebDriverWait(driver, MAX_WAIT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input#search"))
            )
        except Exception as e:
            print(f"  [companium] Не найдено поле поиска для ИНН {inn}: {e}")
            return 0
        
        # Вводим ИНН
        search_input.clear()
        search_input.send_keys(inn)
        
        # Нажимаем кнопку поиска
        try:
            search_btn = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button.search-button"))
            )
            search_btn.click()
        except Exception as e:
            print(f"  [companium] Не найдена кнопка поиска для ИНН {inn}: {e}")
            return 0
        
        # Ждем загрузки результатов
        time.sleep(3)
        
        # Прокручиваем страницу на 40%
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.4);")
        time.sleep(2)
        
        # Ищем блоки с долгами
        debt_sum = 0
        
        # Ищем первый блок: "Есть сведения о задолженностях по налогам и страховым взносам"
        try:
            debt_elements = driver.find_elements(By.XPATH, "//div[contains(@class, 'text-danger') and contains(text(), 'задолженностях по налогам')]")
            if not debt_elements:
                debt_elements = driver.find_elements(By.XPATH, "//div[contains(text(), 'задолженностях по налогам')]")
            for element in debt_elements:
                text = element.text
                amount = extract_amount_with_fallback(text)
                if amount > 0:
                    debt_sum = debt_sum + int(amount)
        except Exception as e:
            print(f"  [companium] Ошибка при поиске первого блока долгов: {e}")
        
        # Ищем второй блок: "Есть сведения о пенях и штрафах"
        try:
            penalty_elements = driver.find_elements(By.XPATH, "//div[contains(@class, 'text-danger') and contains(text(), 'пенях и штрафах')]")
            if not penalty_elements:
                penalty_elements = driver.find_elements(By.XPATH, "//div[contains(text(), 'пенях и штрафах')]")
            for element in penalty_elements:
                text = element.text
                amount = extract_amount_with_fallback(text)
                if amount > 0:
                    debt_sum = debt_sum + int(amount)
        except Exception as e:
            print(f"  [companium] Ошибка при поиске второго блока долгов: {e}")
        
        if debt_sum > 0:
            return debt_sum
        else:
            return 0
            
    finally:
        if close_driver:
            driver.quit()

def get_debt_sum_with_fallback(inn, driver=None):
    """Получение суммы долга с fallback на второй источник и восстановлением драйвера"""
    max_retries = 2
    
    for attempt in range(max_retries):
        try:
            # Проверяем, что драйвер еще жив
            if driver:
                try:
                    driver.current_url
                except Exception:
                    print(f"[{inn}] Драйвер неживой, пересоздаем...")
                    driver.quit()
                    driver = None
            
            # Сначала пробуем companium.ru
            debt_sum = get_companium_debt_sum(inn, driver)
            
            # Проверяем результат с companium.ru
            if debt_sum > 0:
                return debt_sum
            else:
                # Если на companium.ru ничего не нашли, пробуем list-org.com
                debt_sum_listorg = get_listorg_debt_sum(inn, driver)
                if debt_sum_listorg > 0:
                    return debt_sum_listorg
                else:
                    return "Нет данных"
                    
        except Exception as e:
            error_str = str(e)
            print(f"[{inn}] Попытка {attempt + 1}/{max_retries}: Ошибка - {error_str}")
            
            # Если это ошибка подключения, пересоздаем драйвер
            if "Connection refused" in error_str or "Max retries exceeded" in error_str:
                print(f"[{inn}] Обнаружена ошибка подключения, пересоздаем драйвер...")
                try:
                    if driver:
                        driver.quit()
                except:
                    pass
                driver = None
                
                # Если это последняя попытка, возвращаем ошибку
                if attempt == max_retries - 1:
                    return f"Ошибка подключения: {error_str}"
                
                # Даем время на восстановление
                time.sleep(3)
            else:
                # Для других ошибок просто возвращаем результат
                return f"Ошибка: {error_str}"
    
    return "Нет данных"

def format_debt_sum(debt_sum):
    """Форматирует сумму долга для отображения"""
    if isinstance(debt_sum, (int, float)):
        if debt_sum >= 1000000:
            return f"{debt_sum/1000000:.1f} млн руб"
        elif debt_sum >= 1000:
            return f"{debt_sum/1000:.0f} тыс руб"
        else:
            return f"{debt_sum} руб"
    elif isinstance(debt_sum, str):
        return debt_sum
    else:
        return str(debt_sum)

def calculate_eta(start_time, processed, total):
    """Рассчитывает время окончания работы"""
    if processed == 0:
        return "Неизвестно"
    
    elapsed = time.time() - start_time
    avg_time_per_record = elapsed / processed
    remaining_records = total - processed
    eta_seconds = remaining_records * avg_time_per_record
    
    eta_time = datetime.now() + timedelta(seconds=eta_seconds)
    return eta_time.strftime("%H:%M:%S")

def main(base_dir):
    outputs_dir = os.path.join(base_dir, "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    input_file = os.path.join(outputs_dir, "filtered_companies_jur.xlsx")
    output_file = os.path.join(outputs_dir, "filtered_rau_companies_with_debts.xlsx")
    
    # --- КЭШ: Определяем путь к файлу кэша и инициализируем менеджер ---
    cache_file = os.path.join(base_dir, "inn_cache.json")
    cache = INNCache(cache_file)
    # --- КЭШ: КОНЕЦ ---

    try:
        df = pd.read_excel(input_file, engine='openpyxl')
    except Exception as e:
        print(f"Ошибка при чтении файла {input_file}: {e}")
        print("Пробуем альтернативный способ...")
        try:
            df = pd.read_excel(input_file, engine='xlrd')
        except Exception as e2:
            print(f"Ошибка при чтении файла {input_file}: {e2}")
            exit(1)
    print(f"Загружено {len(df)} компаний из {input_file}")

    # Проверяем наличие столбца и переименовываем если нужно
    if "Сумма долгов" in df.columns:
        df = df.rename(columns={"Сумма долгов": "Сумма долга ФНС"})
    elif "Сумма долга ФНС" not in df.columns:
        df["Сумма долга ФНС"] = None

    results = []
    processed_count = 0
    start_time = time.time()
    print(f"Обрабатываем {len(df)} компаний...")
    print(f"Начало работы: {datetime.now().strftime('%H:%M:%S')}")

    # Создаем один экземпляр браузера для всего процесса
    print("Создаем экземпляр браузера...")
    chrome_options = get_chrome_options_with_proxy()
    try:
        driver = webdriver.Chrome(
            service=ChromeService(ChromeDriverManager().install()), 
            options=chrome_options
        )
        print("Браузер создан успешно!")
    except Exception as e:
        print(f"Ошибка при создании браузера: {e}")
        print("Убедитесь, что ChromeDriver установлен и доступен")
        raise

    # --- КЭШ: Оборачиваем основной цикл в try...finally для гарантированного сохранения кэша ---
    try:
        for i, row in df.iterrows():
            inn = str(row["ИНН"])
            # Нормализуем ИНН: если 9 цифр, добавляем ведущий 0
            if len(inn) == 9 and inn.isdigit():
                inn = "0" + inn
                print(f"\n[{int(i)+1}/{len(df)}] ИНН: {inn} (добавлен ведущий 0)")
            else:
                print(f"\n[{int(i)+1}/{len(df)}] ИНН: {inn}")

            # --- КЭШ: ИЗМЕНЕННАЯ ЛОГИКА ---
            # Сначала проверяем кэш.
            cached_data = cache.get(inn)
            if cached_data:
                # Если данные в кэше, мы используем ВЕСЬ сохраненный объект.
                # Это гарантирует, что все столбцы (Номер дела, Регион и т.д.) берутся из кэша.
                print(f"[{inn}] Найдено в кэше. Используем сохраненные данные.")
                results.append(cached_data)
                processed_count += 1
                continue # Переходим к следующей компании
            # --- КЭШ: КОНЕЦ ИЗМЕНЕННОЙ ЛОГИКИ ---

            # Если в кэше нет, запускаем полный парсинг
            print(f"[{inn}] В кэше не найдено. Запускаем парсинг...")

            try:
                debt = get_debt_sum_with_fallback(inn, driver)
            except Exception as e:
                print(f"[{inn}] Критическая ошибка при парсинге: {e}")
                # Пытаемся пересоздать драйвер при критической ошибке
                try:
                    driver.quit()
                except:
                    pass
                try:
                    print(f"[{inn}] Пересоздаем драйвер...")
                    chrome_options = get_chrome_options_with_proxy()
                    driver = webdriver.Chrome(
                        service=ChromeService(ChromeDriverManager().install()), 
                        options=chrome_options
                    )
                    print(f"[{inn}] Драйвер пересоздан успешно!")
                except Exception as e2:
                    print(f"[{inn}] Не удалось пересоздать драйвер: {e2}")
                debt = "Ошибка"

            # Создаем итоговый словарь для этой компании
            result = row.to_dict()
            result["Сумма долга ФНС"] = debt
            
            # --- КЭШ: ИЗМЕНЕННАЯ ЛОГИКА ---
            # Обновляем кэш, сохраняя ВЕСЬ итоговый словарь.
            cache.update(inn, result)
            # --- КЭШ: КОНЕЦ ИЗМЕНЕННОЙ ЛОГИКИ ---

            results.append(result)
            processed_count += 1

            # Отображаем записанные данные
            formatted_debt = format_debt_sum(debt)
            print(f"[{inn}] Записано в Excel: {formatted_debt}")

            # Сохраняем прогресс прямо в основной файл каждые 3 записи
            if processed_count % 3 == 0 and processed_count > 0:
                # Собираем DataFrame из уже обработанных результатов и оставшихся строк
                remaining_rows = [r.to_dict() for _, r in df.iloc[int(i)+1:].iterrows()]
                temp_df = pd.DataFrame(results + remaining_rows)
                temp_df.to_excel(output_file, index=False)
                eta = calculate_eta(start_time, processed_count, len(df))
                print(f"[ПРОГРЕСС] Сохранено {len(results)} записей в {output_file}")
                print(f"[ПРОГРЕСС] Обработано: {processed_count}/{len(df)} ({processed_count/len(df)*100:.1f}%)")
                print(f"[ПРОГРЕСС] Ожидаемое окончание: {eta}")
            
            # Также сохраняем каждые 50 записей для безопасности
            if processed_count % 50 == 0 and processed_count > 0:
                remaining_rows = [r.to_dict() for _, r in df.iloc[int(i)+1:].iterrows()]
                temp_df = pd.DataFrame(results + remaining_rows)
                temp_df.to_excel(output_file, index=False)
                eta = calculate_eta(start_time, processed_count, len(df))
                print(f"[ПРОГРЕСС] Промежуточное сохранение: {len(results)} записей в {output_file}")
                print(f"[ПРОГРЕСС] Ожидаемое окончание: {eta}")
    finally:
        # --- КЭШ: Гарантированно сохраняем кэш при выходе из цикла (успешном или по ошибке) ---
        print("\n[КЭШ] Сохранение данных кэша на диск...")
        cache.save_cache()
        # --- КЭШ: КОНЕЦ ---
        
        # Закрываем браузер
        print("\nЗакрываем браузер...")
        driver.quit()
        print("Браузер закрыт!")

    # Финальное сохранение
    out_df = pd.DataFrame(results)
    out_df.to_excel(output_file, index=False)
    total_time = time.time() - start_time
    print(f"\nГотово! Итог сохранён в {output_file}")
    print(f"Всего обработано: {len(results)} компаний")
    if len(results) > 0:
        print(f"Общее время работы: {total_time/60:.1f} минут")
        print(f"Среднее время на запись: {total_time/len(results):.1f} секунд")

if __name__ == "__main__":
    # --- КЭШ: Убедимся, что base_dir определяется правильно для PyInstaller ---
    if getattr(sys, 'frozen', False):
        script_dir = os.path.dirname(sys.executable)
    else:
        script_dir = os.path.dirname(os.path.abspath(__file__))
    main(script_dir)
