import re
from patchright.sync_api import Page, sync_playwright
from dotenv import load_dotenv
import os
try:
    from twocaptcha import TwoCaptcha
except ImportError:
    TwoCaptcha = None
import time
import numpy as np
load_dotenv()

def parse_financial_data(page: Page, target_indicators: list[str] | None = None) -> dict:
    """
    Parses the financial data table from the company's report page.

    Args:
        page: The Playwright page object, on a company's main page.
        target_indicators: An optional list of financial indicators to parse.
                           If provided, the function will only search for and extract these indicators.
                           If None (default), it parses all available indicators.

    Returns:
        A dictionary with financial indicators and their values over the years.
        Example: {'Выручка': {'2023': '94208', '2022': '24755'}}
    """
    # randval = np.random.normal(1, 1)
    # print('sleeping for ', 15 + randval)
    # time.sleep(2 + randval)
    
    report_link_locator = page.locator('a[href*="/report"]')
    if report_link_locator.count() == 0:
        return {}
    report_url = f"{page.url.rstrip('/')}/report"
    page.goto(report_url, wait_until="domcontentloaded")
    handle_captcha(page)

    table_locator = page.locator("table#rep_table")
    table_locator.wait_for(timeout=10000)

    # Extract years from the header row
    header_row = table_locator.locator('tr:has-text("Показатель")').first
    header_cells = header_row.locator("td.tth").all_text_contents()
    
    try:
        pokazatel_index = header_cells.index('Показатель')
        years = [year.strip() for year in header_cells[pokazatel_index + 1:] if year.strip().isdigit()]
    except (ValueError, IndexError):
        return {}  # Return empty if header structure is not as expected

    financial_data = {}

    if target_indicators:
        # Optimized path: Search only for the specified indicators
        for indicator_name in target_indicators:
            # Locate the row by finding the link with the exact indicator name
            row_locator = table_locator.locator(f'tr:has(a:text-is("{indicator_name}"))')
            
            if row_locator.count() > 0:
                cells = row_locator.first.locator("td").all()
                if len(cells) == len(years) + 3:
                    financial_data[indicator_name] = {}
                    data_cells = cells[3:]
                    for i, year in enumerate(years):
                        value = (data_cells[i].text_content() or "").strip()
                        financial_data[indicator_name][year] = value
    else:
        # Original path: Iterate through all rows
        rows = table_locator.locator("tbody > tr").all()
        for row in rows:
            if "Другие показатели:" in row.inner_text():
                break

            cells = row.locator("td").all()
            if len(cells) == len(years) + 3:
                indicator_name = (cells[1].inner_text() or "").strip()
                if indicator_name:
                    financial_data[indicator_name] = {}
                    data_cells = cells[3:]
                    for i, year in enumerate(years):
                        value = (data_cells[i].text_content() or "").strip()
                        financial_data[indicator_name][year] = value
    
    return financial_data


def handle_captcha(page: Page):
    """
    Detects and solves a reCAPTCHA v2 on the page.
    Returns True if captcha was solved, False otherwise.
    """
    captcha_locator = page.locator("span.h1:has-text('Проверка, что Вы не робот')")
    if captcha_locator.count() > 0:
        print("Captcha detected, attempting to solve...")
        
        # 1. Get website details for 2Captcha
        website_url = page.url
        sitekey_locator = page.locator(".g-recaptcha")
        sitekey = sitekey_locator.get_attribute("data-sitekey")

        if not sitekey:
            print("Could not find reCAPTCHA sitekey.")
            return False  # 👈 CHANGED: return False instead of None

        # 2. Solve reCAPTCHA using 2Captcha
        # Make sure to set the APIKEY_2CAPTCHA environment variable
        api_key = os.getenv('APIKEY_2CAPTCHA')
        if not api_key:
            raise ValueError("APIKEY_2CAPTCHA environment variable is not set.")
            
        solver = TwoCaptcha(api_key)
        
        try:
            print(f"Submitting captcha to 2Captcha for URL: {website_url} with sitekey: {sitekey}")
            result = solver.recaptcha(sitekey=sitekey, url=website_url)
            
            if result and 'code' in result:
                token = result['code']
                print("Captcha solved, token received.")
                
                # 3. Inject the token and submit the form
                page.evaluate(f"document.getElementById('g-recaptcha-response').innerHTML = '{token}';")
                page.locator('input[type="submit"][name="submit"]').click()
                
                print("Submitted captcha. Waiting for navigation...")
                page.wait_for_load_state('domcontentloaded', timeout=60000)
                print("Page reloaded after captcha.")
                return True  # 👈 ADD THIS: captcha solved successfully
            else:
                print("2Captcha did not return a valid solution.")
                return False  # 👈 ADD THIS

        except Exception as e:
            print(f"An error occurred while solving captcha: {e}")
            return False  # 👈 ADD THIS

    return False  # 👈 ADD THIS: no captcha detected


if __name__ == "__main__":
    inn = "1400013278"
    with sync_playwright() as playwright:
        parse_financial_data(playwright, inn)