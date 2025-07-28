# cache_manager.py

import json
import os
from datetime import datetime

class INNCache:
    """
    Manages a JSON-based cache for company data, keyed by INN.
    Handles loading, saving, and updating cache entries.
    """
    def __init__(self, cache_path):
        """
        Initializes the cache manager.

        Args:
            cache_path (str): The full path to the JSON cache file.
        """
        self.cache_path = cache_path
        self.cache_data = self._load_cache()
        print(f"Менеджер кэша инициализирован. Загружено {len(self.cache_data)} записей из {os.path.basename(cache_path)}.")

    def _load_cache(self):
        """Loads the cache from the JSON file."""
        if not os.path.exists(self.cache_path):
            return {}
        try:
            with open(self.cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            print(f"Предупреждение: Не удалось прочитать или разобрать файл кэша {self.cache_path}. Начинаем с пустого кэша.")
            return {}

    def save_cache(self):
        """Saves the current cache data to the JSON file."""
        try:
            with open(self.cache_path, 'w', encoding='utf-8') as f:
                # Use indent for readability and ensure_ascii=False for Cyrillic
                json.dump(self.cache_data, f, indent=4, ensure_ascii=False)
            print(f"Кэш успешно сохранен в {self.cache_path} с {len(self.cache_data)} записями.")
        except Exception as e:
            print(f"Ошибка: Не удалось сохранить кэш в {self.cache_path}. Детали: {e}")

    def get(self, inn):
        """
        Retrieves data for a specific INN from the cache.

        Args:
            inn (str): The INN to look up.

        Returns:
            dict or None: The cached data for the INN, or None if not found.
        """
        return self.cache_data.get(str(inn))

    def update(self, inn, data):
        """
        Adds or updates an entry in the cache.

        Args:
            inn (str): The INN to update.
            data (dict): A dictionary containing the data to cache (e.g., {'name': ..., 'debt': ...}).
        """
        if not inn:
            return
        
        # Add a timestamp to the cached data
        data['last_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.cache_data[str(inn)] = data