from patchright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from .finances_parser import handle_captcha, parse_financial_data
import time
import random

class Scraper:
    """
    A class to manage the web scraping process, including the browser lifecycle.
    """
    def __init__(self, headless: bool = True):
        """
        Initializes the Scraper, starts Playwright, and launches the browser.
        """
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch_persistent_context(headless=headless, channel="chrome", user_data_dir="datadir")
        self.page = self.browser.new_page()
        print("Browser and page initialized.")

    def get_financial_data_for_inn(self, inn: str) -> dict:
        """
        Navigates to the company page for a given INN and scrapes its financial data.

        Args:
            inn: The company's INN number as a string.

        Returns:
            A dictionary containing the scraped financial data.
        """
        print(f"Processing INN: {inn}")
        try:
            self.page.goto(f"https://www.list-org.com/search?val={inn}", wait_until='domcontentloaded')
            handle_captcha(self.page)

            if self.page.locator("p:has-text('Найдено 0 организаций')").count() > 0:
                print(f"INN {inn}: Found 0 organizations.")
                return {}

            link = self.page.locator("a[href*='/company/']").first
            link.wait_for(timeout=5000)

            randval = random.randint(0, 1)
            print('sleeping for ',2+ randval)
            time.sleep(2 + randval)

            link.click()
            self.page.wait_for_load_state('domcontentloaded')
            handle_captcha(self.page)
            self.page.wait_for_url("**/company/**", wait_until='domcontentloaded', timeout=10000)
            
            # Use the imported parsing function
            return parse_financial_data(self.page, target_indicators=["Выручка", "Основные средства"])

        except PlaywrightTimeoutError as e:
            print(f"A timeout occurred while processing INN {inn}: {e}")
            return {}
        except Exception as e:
            print(f"An unexpected error occurred for INN {inn}: {e}")
            return {}

    def close(self):
        """
        Closes the browser and stops the Playwright instance.
        """
        self.browser.close()
        self.playwright.stop()
        print("Browser closed.")
