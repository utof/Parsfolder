from patchright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from .finances_parser import handle_captcha, parse_financial_data
import time
# import numpy as np

class Scraper:
    """
    A class to manage the web scraping process, including the browser lifecycle.
    """
    def __init__(self, headless: bool = True):
        """
        Initializes the Scraper, starts Playwright, and launches the browser.
        """
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch_persistent_context(headless=headless, channel="chrome", user_data_dir="datadir", no_viewport=True)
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
        self._last_scrape_had_captcha = False
        print(f"Processing INN: {inn}")
        try:
            self.page.goto(f"https://www.list-org.com/search?val={inn}", wait_until='domcontentloaded')
            if handle_captcha(self.page):
                self._last_scrape_had_captcha = True

            if self.page.locator("p:has-text('Найдено 0 организаций')").count() > 0:
                print(f"INN {inn}: Found 0 organizations.")
                return {}

            link = self.page.locator("a[href*='/company/']").first
            link.wait_for(timeout=5000)

            # randval = np.random.normal(1, 1)
            # print('sleeping for ', 15 + randval)
            # time.sleep(2 + randval)

            link.click()
            self.page.wait_for_load_state('domcontentloaded')
            if handle_captcha(self.page):
                self._last_scrape_had_captcha = True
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
