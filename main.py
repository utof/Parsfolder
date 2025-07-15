import requests
from bs4 import BeautifulSoup
import pandas as pd
import openpyxl
import tkinter as tk
from tkinter import messagebox
import threading
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.common.by import By
import time
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import selenium.common.exceptions
import re
import random
import zipfile
import os
# --- New imports for robust ChromeDriver ---
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
# -----------------------------------------

# Добавляем selenium-wire для работы с прокси (пока закомментировано)
# from seleniumwire import webdriver as wire_webdriver

# Ключевые слова для исключения регионов
EXCLUDE_REGIONS = [
    "Ханты-Мансий", "Ямало-Ненец", "Ненецк", "Алтайский", "Кемеров", "Архангел", "Иркут", "Коми"
]

PROXIES = [
    {"ip": "31.204.2.106", "port": "2426", "user": "user292217", "password": "u69bz3"},
    {"ip": "158.46.250.50", "port": "2260", "user": "user292217", "password": "u69bz3"},
    {"ip": "158.46.251.151", "port": "2260", "user": "user292217", "password": "u69bz3"},
    {"ip": "92.240.196.164", "port": "2260", "user": "user292217", "password": "u69bz3"},
    {"ip": "92.240.196.217", "port": "2260", "user": "user292217", "password": "u69bz3"},
    {"ip": "92.240.198.121", "port": "2260", "user": "user292217", "password": "u69bz3"},
]

# Заготовка для основной логики
class RauParser:
    def __init__(self):
        self.data = []
        self.base_url = "https://rau.nalog.gov.ru/legal-cases?skip=0&filter.isActiveStatus=true&dfs=true"
        self.session = requests.Session()

    def get_random_proxy(self):
        return random.choice(PROXIES)

    def get_requests_proxies(self):
        proxy = self.get_random_proxy()
        proxy_url = f"http://{proxy['user']}:{proxy['password']}@{proxy['ip']}:{proxy['port']}"
        return {"http": proxy_url, "https": proxy_url}

    def is_excluded_region(self, region):
        for excl in EXCLUDE_REGIONS:
            if excl.lower() in region.lower():
                return True
        return False

    def is_fizlico(self, name):
        # Исключаем юрлица по ключевым словам
        if any(x in name.upper() for x in ["ООО", "ЗАО", "ОАО", "ПАО", "АО", "ИП", "ФГУП", "МУП", "ГУП", "ПТ" , "ТСЖ", "ЖСК", "КФХ", "СНТ", "ПК", "СПК", "НКО", "АНО", "ФОНД", "КОМПАНИЯ", "ПРЕДПРИЯТИЕ", "ФИРМА", "СОЮЗ", "ОБЩЕСТВО", "ИНСТИТУТ", "УПРАВЛЯЮЩАЯ", "КОЛЛЕГИЯ", "АДВОКАТ", "БЮРО", "ПРОИЗВОДСТВЕННЫЙ", "ПРОИЗВОДСТВО", "ПРОИЗВОДСТВЕННАЯ", "ПРОИЗВОДСТВЕННОЕ"]):
            return False
        # Если есть кавычки или цифры — это юрлицо
        if '"' in name or '\'' in name or any(char.isdigit() for char in name):
            return False
        # ФИО: 2 и более слов, каждое только из букв/дефисов
        parts = [p for p in name.replace('-', ' ').split() if p]
        if len(parts) >= 2 and all(re.fullmatch(r"[А-ЯA-ZЁа-яa-zё\-]+", part) for part in parts):
            return True
        return False

    def create_proxy_extension(self, proxy):
        # Chrome extension for proxy auth
        manifest_json = '''{
            "version": "1.0.0",
            "manifest_version": 2,
            "name": "Chrome Proxy",
            "permissions": [
                "proxy",
                "tabs",
                "unlimitedStorage",
                "storage",
                "<all_urls>",
                "webRequest",
                "webRequestBlocking"
            ],
            "background": {
                "scripts": ["background.js"]
            },
            "minimum_chrome_version":"22.0.0"
        }'''
        background_js = f'''
var config = {{
        mode: "fixed_servers",
        rules: {{
          singleProxy: {{
            scheme: "http",
            host: "{proxy['ip']}",
            port: parseInt({proxy['port']})
          }},
          bypassList: ["localhost"]
        }}
      }};
chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});
function callbackFn(details) {{
    return {{
        authCredentials: {{
            username: "{proxy['user']}",
            password: "{proxy['password']}"
        }}
    }};
}}
chrome.webRequest.onAuthRequired.addListener(
    callbackFn,
    {{urls: ["<all_urls>"]}},
    ['blocking']
);
'''
        pluginfile = 'proxy_auth_plugin.zip'
        with zipfile.ZipFile(pluginfile, 'w') as zp:
            zp.writestr('manifest.json', manifest_json)
            zp.writestr('background.js', background_js)
        return pluginfile

    def get_chrome_options_with_proxy(self):
        chrome_options = Options()
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        proxy = self.get_random_proxy()
        pluginfile = self.create_proxy_extension(proxy)
        chrome_options.add_extension(pluginfile)
        return chrome_options

    def get_firefox_options_with_proxy(self):
        """Получение настроек Firefox с прокси"""
        firefox_options = FirefoxOptions()
        
        # Проверяем рабочий прокси
        proxy = self.get_random_proxy()
        if proxy is None:
            print("Прокси недоступны, используем Firefox без прокси...")
            return self.get_firefox_options_without_proxy()
            
        # Настройки прокси для Firefox
        firefox_options.set_preference("network.proxy.type", 1)
        firefox_options.set_preference("network.proxy.http", proxy['ip'])
        firefox_options.set_preference("network.proxy.http_port", int(proxy['port']))
        firefox_options.set_preference("network.proxy.ssl", proxy['ip'])
        firefox_options.set_preference("network.proxy.ssl_port", int(proxy['port']))
        firefox_options.set_preference("network.proxy.share_proxy_settings", True)
        
        # Авторизация прокси
        firefox_options.set_preference("network.proxy.http_username", proxy['user'])
        firefox_options.set_preference("network.proxy.http_password", proxy['password'])
        firefox_options.set_preference("network.proxy.ssl_username", proxy['user'])
        firefox_options.set_preference("network.proxy.ssl_password", proxy['password'])
        
        # Дополнительные настройки для обхода детекции
        firefox_options.set_preference("dom.webdriver.enabled", False)
        firefox_options.set_preference("useAutomationExtension", False)
        firefox_options.set_preference("general.useragent.override", "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0")
        
        return firefox_options

    def get_firefox_options_without_proxy(self):
        """Получение настроек Firefox без прокси для тестирования"""
        firefox_options = FirefoxOptions()
        
        # Дополнительные настройки для обхода детекции
        firefox_options.set_preference("dom.webdriver.enabled", False)
        firefox_options.set_preference("useAutomationExtension", False)
        firefox_options.set_preference("general.useragent.override", "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0")
        
        return firefox_options

    def get_companies(self):
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import selenium.common.exceptions
        import time
        from selenium.common.exceptions import TimeoutException

        MAX_WAIT = 30  # секунд

        companies = []
        chrome_options = Options()
        # chrome_options.add_argument('--headless')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        # --- MODIFIED: Use webdriver-manager ---
        print("Setting up ChromeDriver...")
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
        # -----------------------------------------

        driver.get(self.base_url)

        # 1. Ждём появления хотя бы одной карточки (без клика по "Найти")
        try:
            WebDriverWait(driver, MAX_WAIT).until(
                EC.presence_of_element_located((By.XPATH, '//section[contains(@class, "fns-cases-item")]'))
            )
            time.sleep(2)
        except TimeoutException:
            print("Карточки не появились за 30 секунд!")
            driver.quit()
            return []

        page = 1
        last_first_card_text = None
        while True:
            print(f"Парсим страницу {page}")
            cards = driver.find_elements(By.XPATH, '//section[contains(@class, "fns-cases-item")]')
            print(f"Карточек на странице: {len(cards)}")
            if not cards:
                break
            first_card_text = cards[0].text if cards else None
            if last_first_card_text == first_card_text:
                print("Карточки не обновились, достигли конца.")
                break
            last_first_card_text = first_card_text
            for card in cards:
                try:
                    # Номер дела
                    try:
                        case_number = card.find_element(By.XPATH, './/a[contains(@class, "case-number-link")]').text.strip()
                    except:
                        case_number = "Без номера"
                    # Регион
                    region = card.find_element(By.XPATH, './/div[@class="label" and contains(text(), "Регион")]/following-sibling::div').text.strip()
                    # Должник
                    name = card.find_element(By.XPATH, './/div[@class="label" and contains(text(), "Должник")]/following-sibling::div').text.strip()
                    # ИНН
                    inn = card.find_element(By.XPATH, './/span[@class="label" and contains(text(), "ИНН")]/following-sibling::span').text.strip()
                    # Дата окончания приёма заявок
                    try:
                        date_end = card.find_element(By.XPATH, './/div[@class="label" and contains(text(), "Период процедуры")]/following-sibling::div//div[@class="case-status-period__item ng-star-inserted"][2]/span[2]').text.strip()
                    except:
                        date_end = ""
                    companies.append({
                        "Наименование": name,
                        "ИНН": inn,
                        "Номер дела": case_number,
                        "Регион": region,
                        "Дата окончания": date_end
                    })
                except Exception as e:
                    print(f"Ошибка парсинга карточки: {e}")
                    continue
            # 2. Переход на следующую страницу
            try:
                # Прокрутка до самого конца страницы
                last_height = driver.execute_script("return document.body.scrollHeight")
                while True:
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(1.5)
                    new_height = driver.execute_script("return document.body.scrollHeight")
                    if new_height == last_height:
                        break
                    last_height = new_height
                # Проверяем наличие кнопки Next
                next_btns = driver.find_elements(By.XPATH, '//a[@aria-label="Next" and contains(@class, "page-link")]')
                if not next_btns:
                    print("Кнопка Next исчезла, достигли последней страницы.")
                    break
                next_btn = next_btns[0]
                class_attr = next_btn.get_attribute('class')
                if class_attr and 'disabled' in class_attr:
                    print("Кнопка Next неактивна, достигли последней страницы.")
                    break
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btn)
                time.sleep(1)
                driver.execute_script("arguments[0].click();", next_btn)
                page += 1
                time.sleep(4)  # Дать странице время на подгрузку новых карточек
                try:
                    WebDriverWait(driver, MAX_WAIT).until(
                        lambda d: d.find_elements(By.XPATH, '//section[contains(@class, "fns-cases-item")]')
                    )
                except Exception as e:
                    print("Карточки не обновились после перехода на следующую страницу, сохраняю HTML для диагностики.")
                    with open(f'debug_page_{page}.html', 'w', encoding='utf-8') as f:
                        f.write(driver.page_source)
                    break
                time.sleep(2)
            except Exception as e:
                print(f"Больше страниц нет или не удалось найти кнопку следующей страницы: {e}")
                break

        driver.quit()
        print(f"Всего компаний (без фильтрации): {len(companies)}")
        return companies

    def find_debt_table_by_header(self, driver):
        """Поиск таблицы с долгами по заголовку"""
        try:
            # Ищем заголовок с долгами
            debt_headers = driver.find_elements(By.XPATH, 
                "//h6[contains(text(), 'Суммы недоимки') or contains(text(), 'задолженности') or contains(text(), 'долг')]")
            
            if not debt_headers:
                print("Не найден заголовок с долгами")
                return None
                
            for header in debt_headers:
                try:
                    # Ищем ближайшую таблицу после заголовка
                    table = header.find_element(By.XPATH, "following-sibling::div//table")
                    if table:
                        print(f"Найдена таблица с долгами по заголовку: {header.text[:50]}...")
                        return table
                except Exception:
                    continue
                    
            return None
            
        except Exception as e:
            print(f"Ошибка поиска таблицы по заголовку: {e}")
            return None

    def find_debt_table_by_dynamic_selector(self, driver):
        """Поиск таблицы с долгами по динамическому селектору div:nth-child(13..26)"""
        try:
            for i in range(13, 27):
                selector = f"body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child({i}) > div"
                try:
                    div_element = WebDriverWait(driver, 2).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                    )
                    print(f"Найден div элемент с селектором: {selector}")
                    tables = div_element.find_elements(By.TAG_NAME, "table")
                    if not tables:
                        continue
                    print(f"Найдено таблиц в div: {len(tables)}")
                    for j, table in enumerate(tables):
                        table_text = table.text.lower()
                        if any(keyword in table_text for keyword in ['долг', 'задолженность', 'сумма', 'всего', 'итого', 'руб', '₽', 'налог', 'штраф']):
                            if any(exclude_keyword in table_text for exclude_keyword in ['выплат', 'перечисл', 'оплат', 'платеж']):
                                print(f"Таблица {j} содержит выплаты - пропускаем")
                                continue
                            print(f"Найдена таблица с долгами в div: {table_text[:100]}...")
                            return table
                    # Если не нашли таблицу с долгами, пробуем первую
                    if tables:
                        print("Не найдена таблица с долгами, пробуем первую таблицу")
                        return tables[0]
                except Exception:
                    continue
            return None
        except Exception as e:
            print(f"Ошибка поиска таблицы по динамическому селектору: {e}")
            return None

    def get_listorg_text(self, inn, driver=None):
        """Суммирует значения последнего столбца таблицы с классом 'tt' (где 'Всего')."""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import time
        import re
        import pandas as pd
        
        MAX_WAIT = 30
        close_driver = False
        if driver is None:
            # Используем Chrome вместо Firefox
            chrome_options = self.get_chrome_options_with_proxy()
            # --- MODIFIED: Use webdriver-manager ---
            print("Setting up ChromeDriver for list-org...")
            driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
            # -----------------------------------------
            close_driver = True
        
        try:
            # User-Agent уже установлен в опциях Firefox
            
            url = "https://www.list-org.com"
            driver.get(url)
            print(f"Ищем компанию с ИНН {inn}...")
            
            # Ждём поле поиска с улучшенным селектором
            try:
                search_input = WebDriverWait(driver, MAX_WAIT).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='val'], input[type='text']"))
                )
            except Exception as e:
                print(f"Не найдено поле поиска на list-org.com для ИНН {inn}: {e}")
                return None
                
            search_input.clear()
            search_input.send_keys(inn)
                
            # Нажимаем кнопку "Поиск" с улучшенным селектором
            try:
                search_btn = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "button.btn-primary, button[type='submit'], input[type='submit']"))
                )
                search_btn.click()
            except Exception as e:
                print(f"Не найдена кнопка 'Поиск' для ИНН {inn}: {e}")
                return None
                
            # Ждём появления результатов и кликаем по первой ссылке с названием
            try:
                org_link = WebDriverWait(driver, MAX_WAIT).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "a[href*='/company/'], a[href*='/org/']"))
                )
                org_link.click()
            except Exception as e:
                print(f"Не найдена ссылка на организацию для ИНН {inn}: {e}")
                return None
                
            # Прокручиваем страницу для подгрузки контента
            print("Прокручиваем страницу для подгрузки контента...")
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
                
            # Дополнительная прокрутка к таблицам
            try:
                tables = driver.find_elements(By.CSS_SELECTOR, "table")
                if tables:
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tables[-1])
                    time.sleep(2)
            except Exception:
                pass
                
            time.sleep(3)  # Даём время на полную загрузку
            
            # Проверяем, не попали ли на страницу с reCAPTCHA
            page_source = driver.page_source
            if "Проверка, что Вы не робот" in page_source or "reCAPTCHA" in page_source:
                print(f"Попали на страницу с reCAPTCHA для ИНН {inn}.")
                print("Ожидаем ручного прохождения капчи...")
                
                # Ждём, пока пользователь пройдёт капчу
                try:
                    # Ждём исчезновения капчи (максимум 5 минут)
                    WebDriverWait(driver, 300).until_not(
                        lambda d: "Проверка, что Вы не робот" in d.page_source or "reCAPTCHA" in d.page_source
                    )
                    print("Капча пройдена успешно!")
                    
                    # Даём время на загрузку страницы после прохождения капчи
                    time.sleep(3)
                    
                    # Прокручиваем страницу для подгрузки контента
                    print("Прокручиваем страницу для подгрузки контента...")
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
                        
                    # Дополнительная прокрутка к таблицам
                    try:
                        tables = driver.find_elements(By.CSS_SELECTOR, "table")
                        if tables:
                            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tables[-1])
                            time.sleep(2)
                    except Exception:
                        pass
                        
                    time.sleep(3)  # Даём время на полную загрузку
                    
                except Exception as e:
                    print(f"Ошибка при ожидании прохождения капчи: {e}")
                    print("Рекомендуется увеличить паузы между запросами или использовать прокси.")
                    return None
            
            # Новый приоритетный метод: динамический селектор
            table = self.find_debt_table_by_dynamic_selector(driver)
            if table:
                debt_sum = self._parse_table_from_element(table)
                if debt_sum is not None:
                    print(f"Сумма долгов (динамический селектор): {debt_sum}")
                    return debt_sum
            
            # Метод 0: Поиск таблицы с долгами по точному селектору (старый приоритетный метод)
            table = self.find_debt_table_by_exact_selector(driver)
            if table:
                debt_sum = self._parse_table_from_element(table)
                if debt_sum is not None:
                    print(f"Сумма долгов (точный селектор): {debt_sum}")
                    return debt_sum
            
            # Метод 1: Поиск таблицы с долгами по заголовку
            table = self.find_debt_table_by_header(driver)
            if table:
                debt_sum = self._parse_table_from_element(table)
                if debt_sum is not None:
                    print(f"Сумма долгов (поиск по заголовку): {debt_sum}")
                    return debt_sum
            
            # Метод 2: Точный поиск таблицы с долгами
            table = self.find_debt_table_precise(driver)
            if table:
                debt_sum = self._parse_table_from_element(table)
                if debt_sum is not None:
                    print(f"Сумма долгов (точный поиск): {debt_sum}")
                    return debt_sum
                    
            # Метод 2: Попытка парсинга конкретного div элемента
            debt_sum = self._parse_specific_div(driver)
            if debt_sum is not None:
                print(f"Сумма долгов (конкретный div): {debt_sum}")
                return debt_sum
                
            # Метод 2: Попытка парсинга через BeautifulSoup с улучшенными селекторами
            debt_sum = self._parse_table_bs4(driver.page_source)
            if debt_sum is not None:
                print(f"Сумма долгов (BeautifulSoup): {debt_sum}")
                return debt_sum
                
            # Метод 2: Попытка парсинга через pandas
            debt_sum = self._parse_table_pandas(driver.page_source)
            if debt_sum is not None:
                print(f"Сумма долгов (pandas): {debt_sum}")
                return debt_sum
                
            # Метод 3: Попытка парсинга через Selenium напрямую
            debt_sum = self._parse_table_selenium(driver)
            if debt_sum is not None:
                print(f"Сумма долгов (Selenium): {debt_sum}")
                return debt_sum
                
            # Метод 4: Поиск таблицы с долгами по содержимому
            table = self.find_debt_table_by_content(driver)
            if table:
                debt_sum = self._parse_table_from_element(table)
                if debt_sum is not None:
                    print(f"Сумма долгов (поиск по содержимому): {debt_sum}")
                    return debt_sum
                    
            # Метод 5: Продвинутый поиск таблицы с долгами
            table = self.find_debt_table_advanced(driver)
            if table:
                debt_sum = self._parse_table_from_element(table)
                if debt_sum is not None:
                    print(f"Сумма долгов (продвинутый поиск): {debt_sum}")
                    return debt_sum
            
            print("Не удалось найти нужную таблицу с долгами")
            return "Данные не найдены"
        finally:
            if close_driver:
                driver.quit()

    def _parse_table_bs4(self, page_source):
        """Парсинг таблицы через BeautifulSoup с улучшенными селекторами"""
        try:
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Пробуем разные селекторы для таблицы
            table_selectors = [
                'body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child(16) > div',
                'table.tt',
                'table.org-table',
                'table.table',
                'table[class*="table"]',
                'table[class*="org"]',
                'table'
            ]
            
            table = None
            for selector in table_selectors:
                table = soup.select_one(selector)
                if table:
                    print(f"Найдена таблица с селектором: {selector}")
                    break
                    
            if not table:
                print("Не найдена таблица ни одним селектором")
                return None
                
            rows = table.find_all('tr')
            if not rows or len(rows) < 2:
                print("Нет строк в таблице!")
                return None
                
            # Определяем индекс столбца 'Всего'
            headers = [th.get_text().strip().lower() for th in rows[0].find_all(['td', 'th'])]
            total_idx = -1  # по умолчанию последний столбец
            
            for i, header in enumerate(headers):
                if any(keyword in header for keyword in ['всего', 'итого', 'сумма', 'долг']):
                    total_idx = i
                    break
                    
            debt_sum = 0
            valid_values = []
            
            for row in rows[1:]:
                cells = row.find_all(['td', 'th'])
                if not cells or len(cells) <= abs(total_idx):
                    continue
                val = cells[total_idx].get_text()
                # Очищаем от пробелов, руб., ₽ и т.д.
                num = re.sub(r"[\s\u00A0,]", "", val)
                num = num.replace(".", "")
                num = re.sub(r"[^\d]", "", num)
                if num:
                    try:
                        value = int(num)
                        # Теперь допускаем нули как реальные суммы долгов
                        if 0 <= value <= 999999999999:  # от 0 до 999 млрд
                            valid_values.append(value)
                            debt_sum += value
                        else:
                            print(f"Пропускаем подозрительное значение: {value}")
                    except Exception:
                        continue
            
            # Если нашли только одно значение, возвращаем его
            if len(valid_values) == 1:
                return valid_values[0]
            # Если нашли несколько значений, возвращаем сумму
            elif len(valid_values) > 1:
                return debt_sum
            else:
                return None
            
        except Exception as e:
            print(f"Ошибка парсинга через BeautifulSoup: {e}")
            return None

    def _parse_table_pandas(self, page_source):
        """Парсинг таблицы через pandas"""
        try:
            tables = pd.read_html(page_source)
            if not tables:
                print("Pandas не нашёл таблиц на странице")
                return None
                
            for i, df in enumerate(tables):
                print(f"Таблица {i}:")
                print(df.head())
                
                # Ищем столбец с суммами
                total_col = None
                for col in df.columns:
                    col_lower = str(col).lower()
                    if any(keyword in col_lower for keyword in ['всего', 'итого', 'сумма', 'долг']):
                        total_col = col
                        break
                        
                if total_col is None and len(df.columns) > 0:
                    # Берём последний столбец
                    total_col = df.columns[-1]
                    
                if total_col is not None:
                    try:
                        # Очищаем данные от символов
                        clean_values = df[total_col].astype(str).str.replace(r'[^\d]', '', regex=True)
                        clean_values = clean_values[clean_values != '']
                        
                        if not clean_values.empty:
                            debt_sum = clean_values.astype(int).sum()
                            # Проверяем, что сумма не является ИНН (10-12 цифр)
                            if debt_sum > 0 and len(str(debt_sum)) != 10 and len(str(debt_sum)) != 12:
                                return debt_sum
                            else:
                                print(f"Пропускаем значение {debt_sum} (похоже на ИНН)")
                    except Exception as e:
                        print(f"Ошибка обработки столбца {total_col}: {e}")
                        continue
                        
            return None
            
        except Exception as e:
            print(f"Ошибка парсинга через pandas: {e}")
            return None

    def _parse_table_selenium(self, driver):
        """Парсинг таблицы через Selenium напрямую"""
        try:
            # Пробуем разные селекторы для таблицы
            table_selectors = [
                "body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child(16) > div",
                "table.tt",
                "table.org-table", 
                "table.table",
                "table[class*='table']",
                "table[class*='org']",
                "table"
            ]
            
            table = None
            for selector in table_selectors:
                try:
                    table = WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                    )
                    print(f"Найдена таблица с селектором: {selector}")
                    break
                except Exception:
                    continue
                    
            if not table:
                print("Не найдена таблица через Selenium")
                return None
                
            # Получаем все строки таблицы
            rows = table.find_elements(By.TAG_NAME, "tr")
            if not rows or len(rows) < 2:
                print("Нет строк в таблице!")
                return None
                
            # Определяем индекс столбца 'Всего'
            header_cells = rows[0].find_elements(By.TAG_NAME, "td")
            if not header_cells:
                header_cells = rows[0].find_elements(By.TAG_NAME, "th")
                
            total_idx = -1  # по умолчанию последний столбец
            for i, cell in enumerate(header_cells):
                cell_text = cell.text.strip().lower()
                if any(keyword in cell_text for keyword in ['всего', 'итого', 'сумма', 'долг']):
                    total_idx = i
                    break
                    
            debt_sum = 0
            for row in rows[1:]:
                cells = row.find_elements(By.TAG_NAME, "td")
                if not cells or len(cells) <= abs(total_idx):
                    continue
                val = cells[total_idx].text
                # Очищаем от пробелов, руб., ₽ и т.д.
                num = re.sub(r"[\s\u00A0,]", "", val)
                num = num.replace(".", "")
                num = re.sub(r"[^\d]", "", num)
                if num:
                    try:
                        value = int(num)
                        debt_sum += value
                    except Exception:
                        continue
                        
            return debt_sum if debt_sum > 0 else None
            
        except Exception as e:
            print(f"Ошибка парсинга через Selenium: {e}")
            return None

    def analyze_page_structure(self, driver, inn):
        """Анализирует структуру страницы для поиска правильных селекторов"""
        try:
            print(f"Анализируем структуру страницы для ИНН {inn}...")
            
            # Сохраняем HTML для анализа
            with open(f'analysis_{inn}.html', 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            
            # Ищем все таблицы на странице
            tables = driver.find_elements(By.TAG_NAME, "table")
            print(f"Найдено таблиц на странице: {len(tables)}")
            
            for i, table in enumerate(tables):
                try:
                    class_attr = table.get_attribute('class')
                    id_attr = table.get_attribute('id')
                    print(f"Таблица {i}: class='{class_attr}', id='{id_attr}'")
                    
                    # Показываем первые несколько строк
                    rows = table.find_elements(By.TAG_NAME, "tr")
                    if rows:
                        print(f"  Строк в таблице: {len(rows)}")
                        if len(rows) > 0:
                            first_row = rows[0]
                            cells = first_row.find_elements(By.TAG_NAME, "td")
                            if not cells:
                                cells = first_row.find_elements(By.TAG_NAME, "th")
                            print(f"  Ячеек в первой строке: {len(cells)}")
                            for j, cell in enumerate(cells[:3]):  # Показываем первые 3 ячейки
                                print(f"    Ячейка {j}: '{cell.text.strip()}'")
                except Exception as e:
                    print(f"Ошибка анализа таблицы {i}: {e}")
                    
        except Exception as e:
            print(f"Ошибка анализа структуры страницы: {e}")

    def find_debt_table_advanced(self, driver):
        """Продвинутый поиск таблицы с долгами"""
        try:
            # Ищем все элементы, которые могут содержать таблицы
            possible_containers = driver.find_elements(By.CSS_SELECTOR, 
                "div[class*='table'], div[class*='debt'], div[class*='financial'], " +
                "section[class*='table'], section[class*='debt'], " +
                "table, .table, .debt-table, .financial-table")
            
            print(f"Найдено потенциальных контейнеров: {len(possible_containers)}")
            
            for i, container in enumerate(possible_containers):
                try:
                    # Ищем таблицы внутри контейнера
                    tables = container.find_elements(By.TAG_NAME, "table")
                    if not tables:
                        # Если нет таблиц, проверяем сам контейнер
                        if container.tag_name == "table":
                            tables = [container]
                    
                    for j, table in enumerate(tables):
                        print(f"Проверяем таблицу {i}-{j}")
                        
                        # Проверяем заголовки таблицы
                        rows = table.find_elements(By.TAG_NAME, "tr")
                        if len(rows) < 2:
                            continue
                            
                        header_cells = rows[0].find_elements(By.TAG_NAME, "td")
                        if not header_cells:
                            header_cells = rows[0].find_elements(By.TAG_NAME, "th")
                            
                        if not header_cells:
                            continue
                            
                        # Проверяем, есть ли в заголовках ключевые слова
                        header_text = " ".join([cell.text.lower() for cell in header_cells])
                        if any(keyword in header_text for keyword in ['долг', 'задолженность', 'сумма', 'всего', 'итого']):
                            print(f"Найдена таблица с долгами: {header_text}")
                            return table
                            
                except Exception as e:
                    print(f"Ошибка проверки контейнера {i}: {e}")
                    continue
                    
            return None
            
        except Exception as e:
            print(f"Ошибка продвинутого поиска таблицы: {e}")
            return None

    def _parse_table_from_element(self, table_element):
        """Парсинг таблицы из Selenium элемента"""
        try:
            # Получаем все строки таблицы
            rows = table_element.find_elements(By.TAG_NAME, "tr")
            if not rows or len(rows) < 2:
                print("Нет строк в таблице!")
                return None
                
            # Определяем индекс столбца с суммами
            header_cells = rows[0].find_elements(By.TAG_NAME, "td")
            if not header_cells:
                header_cells = rows[0].find_elements(By.TAG_NAME, "th")
                
            # Ищем столбец "Всего" - это приоритетный столбец для долгов
            total_idx = -1
            for i, cell in enumerate(header_cells):
                cell_text = cell.text.strip().lower()
                if 'всего' in cell_text:
                    total_idx = i
                    print(f"Найден столбец 'Всего': '{cell_text}' (индекс {i})")
                    break
            
            # Если не нашли "Всего", ищем другие ключевые слова
            if total_idx == -1:
                for i, cell in enumerate(header_cells):
                    cell_text = cell.text.strip().lower()
                    if any(keyword in cell_text for keyword in ['итого', 'сумма', 'долг', 'задолженность', 'руб', '₽']):
                        total_idx = i
                        print(f"Найден столбец с суммами: '{cell_text}' (индекс {i})")
                        break
            
            # Если не нашли столбец с ключевыми словами, ищем столбец с числами
            if total_idx == -1:
                for i, cell in enumerate(header_cells):
                    cell_text = cell.text.strip()
                    if any(char.isdigit() for char in cell_text):
                        total_idx = i
                        print(f"Найден столбец с числами: '{cell_text}' (индекс {i})")
                        break
                    
            debt_sum = 0
            valid_values = []
            
            # Ищем только строки с "2025" в первом столбце
            for row in rows[1:]:
                cells = row.find_elements(By.TAG_NAME, "td")
                if not cells or len(cells) <= abs(total_idx):
                    continue
                    
                # Проверяем, содержит ли первая ячейка "2025"
                first_cell_text = cells[0].text.strip()
                if '2025' not in first_cell_text:
                    continue
                    
                print(f"Найдена строка с 2025: {first_cell_text}")
                
                val = cells[total_idx].text
                # Очищаем от пробелов, руб., ₽ и т.д.
                num = re.sub(r"[\s\u00A0,]", "", val)
                num = num.replace(".", "")
                num = re.sub(r"[^\d]", "", num)
                if num:
                    try:
                        value = int(num)
                        # Теперь допускаем нули как реальные суммы долгов
                        if 0 <= value <= 999999999999:  # от 0 до 999 млрд
                            valid_values.append(value)
                            debt_sum += value
                            print(f"Добавлена сумма: {value} из ячейки '{val}'")
                        else:
                            print(f"Пропускаем подозрительное значение: {value}")
                    except Exception:
                        continue
                        
            # Если нашли только одно значение, возвращаем его
            if len(valid_values) == 1:
                return valid_values[0]
            # Если нашли несколько значений, возвращаем сумму
            elif len(valid_values) > 1:
                return debt_sum
            else:
                print("Не найдено валидных сумм в строках с 2025")
                return None
        except Exception as e:
            print(f"Ошибка парсинга таблицы из элемента: {e}")
            return None

    def _parse_specific_div(self, driver):
        """Парсинг конкретного div элемента с долгами"""
        try:
            # Селекторы, которые вы прислали (приоритетные)
            user_selectors = [
                "body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child(14) > div",
                "body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child(15) > div",
                "body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child(16) > div"
            ]
            # Автоматический диапазон
            auto_selectors = [
                f"body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child({i}) > div" for i in range(13, 26)
            ]
            div_selectors = user_selectors + auto_selectors
            
            div_element = None
            for selector in div_selectors:
                try:
                    div_element = WebDriverWait(driver, 2).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                    )
                    print(f"Найден div элемент с селектором: {selector}")
                    break
                except Exception:
                    continue
            if div_element is None:
                print("Не найден ни один div элемент")
                return None
            # Ищем таблицы внутри div
            tables = div_element.find_elements(By.TAG_NAME, "table")
            if not tables:
                print("В div не найдено таблиц")
                # Попробуем найти другие элементы с данными
                all_elements = div_element.find_elements(By.XPATH, ".//*")
                print(f"Найдено элементов в div: {len(all_elements)}")
                # Ищем элементы с числовыми значениями
                for element in all_elements:
                    text = element.text.strip()
                    if text and any(char.isdigit() for char in text):
                        print(f"Найден элемент с числами: '{text}'")
                return None
            print(f"Найдено таблиц в div: {len(tables)}")
            # Ищем таблицу с долгами среди всех таблиц в div
            for table in tables:
                table_text = table.text.lower()
                # Проверяем, содержит ли таблица ключевые слова о долгах
                if any(keyword in table_text for keyword in ['долг', 'задолженность', 'сумма', 'всего', 'итого', 'руб', '₽', 'налог', 'штраф']):
                    print(f"Найдена таблица с долгами: {table_text[:100]}...")
                    return self._parse_table_from_element(table)
            
            # Если не нашли таблицу с долгами, пробуем первую
            print("Не найдена таблица с долгами, пробуем первую таблицу")
            return self._parse_table_from_element(tables[0])
        except Exception as e:
            print(f"Ошибка парсинга div: {e}")
            return None

    def find_debt_table_by_content(self, driver):
        """Поиск таблицы с долгами по содержимому"""
        try:
            # Ищем все div элементы в контенте
            content_divs = driver.find_elements(By.CSS_SELECTOR, 
                "body > div.container-fluid.bg-light.p-0 > div.main > div.content > div")
            
            print(f"Найдено div элементов в контенте: {len(content_divs)}")
            
            for i, div in enumerate(content_divs):
                try:
                    # Ищем таблицы в div
                    tables = div.find_elements(By.TAG_NAME, "table")
                    if not tables:
                        continue
                        
                    for j, table in enumerate(tables):
                        # Проверяем содержимое таблицы на наличие ключевых слов
                        table_text = table.text.lower()
                        if any(keyword in table_text for keyword in ['долг', 'задолженность', 'сумма', 'всего', 'итого', 'руб', '₽']):
                            print(f"Найдена таблица с долгами в div {i}, таблица {j}")
                            print(f"Содержимое: {table_text[:200]}...")
                            return table
                            
                except Exception as e:
                    print(f"Ошибка проверки div {i}: {e}")
                    continue
                    
            return None
            
        except Exception as e:
            print(f"Ошибка поиска таблицы по содержимому: {e}")
            return None

    def find_debt_table_precise(self, driver):
        """Точный поиск таблицы с долгами"""
        try:
            # Ищем все таблицы на странице
            all_tables = driver.find_elements(By.TAG_NAME, "table")
            print(f"Найдено всего таблиц на странице: {len(all_tables)}")
            
            for i, table in enumerate(all_tables):
                try:
                    table_text = table.text.lower()
                    print(f"Таблица {i}: {table_text[:100]}...")
                    
                    # Проверяем, содержит ли таблица информацию о долгах
                    if any(keyword in table_text for keyword in ['долг', 'задолженность', 'недоимка', 'пени', 'штраф']):
                        # ИСКЛЮЧАЕМ таблицы с выплатами
                        if any(exclude_keyword in table_text for exclude_keyword in ['выплат', 'перечисл', 'оплат', 'платеж']):
                            print(f"Таблица {i} содержит выплаты - пропускаем")
                            continue
                            
                        print(f"Найдена таблица с долгами (таблица {i})")
                        
                        # Проверяем, есть ли в таблице столбец "Всего" и строки с "2025"
                        rows = table.find_elements(By.TAG_NAME, "tr")
                        if len(rows) > 1:
                            # Проверяем заголовки на наличие "Всего"
                            header_cells = rows[0].find_elements(By.TAG_NAME, "td")
                            if not header_cells:
                                header_cells = rows[0].find_elements(By.TAG_NAME, "th")
                                
                            has_total_column = False
                            total_idx = -1
                            for j, cell in enumerate(header_cells):
                                cell_text = cell.text.strip().lower()
                                if 'всего' in cell_text:
                                    has_total_column = True
                                    total_idx = j
                                    break
                                    
                            if not has_total_column:
                                print(f"Таблица {i} не содержит столбец 'Всего' - пропускаем")
                                continue
                                
                            # Проверяем, есть ли строки с "2025"
                            has_2025_rows = False
                            for row_idx in range(1, min(len(rows), 10)):  # Проверяем первые 9 строк данных
                                row = rows[row_idx]
                                cells = row.find_elements(By.TAG_NAME, "td")
                                if cells:
                                    first_cell_text = cells[0].text.strip()
                                    if '2025' in first_cell_text:
                                        has_2025_rows = True
                                        break
                                        
                            if not has_2025_rows:
                                print(f"Таблица {i} не содержит строки с '2025' - пропускаем")
                                continue
                                
                            # Проверяем, есть ли значимые суммы в столбце "Всего"
                            has_significant_values = False
                            for row_idx in range(1, min(len(rows), 10)):
                                row = rows[row_idx]
                                cells = row.find_elements(By.TAG_NAME, "td")
                                if len(cells) > total_idx:
                                    cell_text = cells[total_idx].text.strip()
                                    # Извлекаем числа из текста
                                    numbers = re.findall(r'\d+', cell_text)
                                    for num_str in numbers:
                                        try:
                                            num = int(num_str)
                                            if num > 1000:  # Игнорируем маленькие числа
                                                has_significant_values = True
                                                print(f"Найдено значимое число: {num} в ячейке '{cell_text}'")
                                        except:
                                            continue
                            
                            if has_significant_values:
                                print(f"Таблица {i} содержит значимые суммы долгов")
                                return table
                            else:
                                print(f"Таблица {i} не содержит значимых сумм")
                                
                except Exception as e:
                    print(f"Ошибка проверки таблицы {i}: {e}")
                    continue
                    
            return None
            
        except Exception as e:
            print(f"Ошибка точного поиска таблицы: {e}")
            return None

    def find_debt_table_by_exact_selector(self, driver):
        """Поиск таблицы с долгами по точному селектору"""
        try:
            # Используем точный селектор пользователя
            exact_selector = "body > div.container-fluid.bg-light.p-0 > div.main > div.content > div:nth-child(16) > div"
            
            try:
                div_element = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, exact_selector))
                )
                print(f"Найден div элемент с точным селектором")
                
                # Ищем таблицы внутри div
                tables = div_element.find_elements(By.TAG_NAME, "table")
                if not tables:
                    print("В div не найдено таблиц")
                    return None
                    
                print(f"Найдено таблиц в div: {len(tables)}")
                
                # Ищем таблицу с долгами среди всех таблиц в div
                for i, table in enumerate(tables):
                    table_text = table.text.lower()
                    print(f"Таблица {i} в div: {table_text[:100]}...")
                    
                    # Проверяем, содержит ли таблица ключевые слова о долгах
                    if any(keyword in table_text for keyword in ['долг', 'задолженность', 'сумма', 'всего', 'итого', 'руб', '₽', 'налог', 'штраф']):
                        # ИСКЛЮЧАЕМ таблицы с выплатами
                        if any(exclude_keyword in table_text for exclude_keyword in ['выплат', 'перечисл', 'оплат', 'платеж']):
                            print(f"Таблица {i} содержит выплаты - пропускаем")
                            continue
                            
                        print(f"Найдена таблица с долгами в div: {table_text[:100]}...")
                        return table
                        
                # Если не нашли таблицу с долгами, пробуем первую
                print("Не найдена таблица с долгами, пробуем первую таблицу")
                return tables[0]
                
            except Exception as e:
                print(f"Не найден div элемент с точным селектором: {e}")
                return None
                
        except Exception as e:
            print(f"Ошибка поиска таблицы по точному селектору: {e}")
            return None

    def filter_companies(self, companies):
        filtered = []
        for company in companies:
            filtered.append(company)
        print(f"После фильтрации: {len(filtered)} компаний (фильтрация отключена)")
        return filtered

    def export_to_excel(self, filename="result.xlsx"):
        if self.data:
            df = pd.DataFrame(self.data)
            df.to_excel(filename, index=False)
            print(f"Данные сохранены в {filename}")

    def run(self):
        # 1. Парсим rau.nalog.gov.ru/legal-cases (всех)
        print("Начинаем парсинг rau.nalog.gov.ru/legal-cases...")
        companies = self.get_companies()
        if not companies:
            print("Не удалось получить данные с rau.nalog.gov.ru/legal-cases")
            return

        # 2. (Фильтрация отключена)
        print("Фильтрация отключена. Используем все компании.")
        filtered_companies = companies
        if not filtered_companies:
            print("После фильтрации не осталось компаний")
            return

        # 3. Извлекаем долги для всех компаний
        print("Извлекаем долги для всех компаний...")
        chrome_options = self.get_chrome_options_with_proxy()
        
        # --- MODIFIED: Use webdriver-manager ---
        print("Setting up ChromeDriver...")
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
        # -----------------------------------------
        
        try:
            blocked_companies = []  # Список заблокированных компаний
            
            for i, company in enumerate(filtered_companies):
                print(f"Обрабатываем компанию {i+1}/{len(filtered_companies)}: {company['Наименование']}")
                print(f"ИНН: {company['ИНН']}")
                
                debt_amount = self.get_listorg_text(company['ИНН'], driver)
                
                if debt_amount is None:
                    # Проверяем, была ли это блокировка reCAPTCHA
                    try:
                        page_source = driver.page_source
                        if "Проверка, что Вы не робот" in page_source or "reCAPTCHA" in page_source:
                            print(f"Компания {company['Наименование']} (ИНН: {company['ИНН']}) заблокирована reCAPTCHA")
                            blocked_companies.append(company)
                            company['Сумма долгов'] = "Заблокировано reCAPTCHA"
                        else:
                            company['Сумма долгов'] = "Данные не найдены"
                    except:
                        company['Сумма долгов'] = "Данные не найдены"
                elif debt_amount == "Данные не найдены":
                    company['Сумма долгов'] = "Данные не найдены"
                else:
                    company['Сумма долгов'] = debt_amount
                
                print(f"Сумма долгов: {debt_amount if debt_amount and debt_amount != 'Данные не найдены' else 'Данные не найдены'}")
                print("-" * 50)
                
                # Увеличиваем паузу между запросами для избежания блокировки
                if i < len(filtered_companies) - 1:  # Не ждём после последней компании
                    print("Пауза 5 секунд между запросами...")
                    time.sleep(5)
                
        except Exception as e:
            print(f"Ошибка при извлечении долгов: {e}")
        finally:
            driver.quit()
            
        # Выводим статистику по заблокированным компаниям
        if blocked_companies:
            print(f"\nЗаблокировано reCAPTCHA: {len(blocked_companies)} компаний")
            print("Заблокированные компании:")
            for company in blocked_companies:
                print(f"  - {company['Наименование']} (ИНН: {company['ИНН']})")
            print("\nРекомендации:")
            print("1. Увеличить паузы между запросами до 10-15 секунд")
            print("2. Использовать прокси-серверы")
            print("3. Добавить случайные задержки")
            print("4. Использовать разные User-Agent")

        # 4. Сохраняем результаты в Excel
        self.data = filtered_companies
        self.export_to_excel("filtered_rau_companies_with_debts.xlsx")
        print("Результаты сохранены в filtered_rau_companies_with_debts.xlsx")

    def test_listorg_text(self, inn):
        """Тестовая функция для проверки извлечения текста"""
        chrome_options = self.get_chrome_options_with_proxy()
        
        # --- MODIFIED: Use webdriver-manager ---
        print("Setting up ChromeDriver for test...")
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
        # -----------------------------------------
        
        try:
            result = self.get_listorg_text(inn, driver)
            if result == "Данные не найдены":
                print(f"Результат для ИНН {inn}: Данные не найдены")
            else:
                print(f"Результат для ИНН {inn}: {result}")
            return result
        except Exception as e:
            print(f"Ошибка: {e}")
            return None
        finally:
            driver.quit()

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("RAU Parser")
        self.parser = RauParser()
        
        # Создаем кнопку
        self.start_button = tk.Button(root, text="Начать парсинг", command=self.start_parsing)
        self.start_button.pack(pady=20)

    def start_parsing(self):
        # Запускаем парсинг в отдельном потоке
        thread = threading.Thread(target=self.run_parser)
        thread.daemon = True
        thread.start()

    def run_parser(self):
        try:
            self.parser.run()
            messagebox.showinfo("Готово", "Парсинг завершен!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Произошла ошибка: {e}")

if __name__ == "__main__":
    parser = RauParser()
    
    # Рабочий режим: полный парсинг
    parser.run()
    
    # Для запуска GUI раскомментируйте:
    # root = tk.Tk()
    # app = App(root)
    # root.mainloop()