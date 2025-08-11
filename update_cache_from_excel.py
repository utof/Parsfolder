#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Update JSON cache from an Excel file using INN (ИНН) as key, with logging to _temp_cache.log.

Usage:
    python update_cache_from_excel.py --excel input.xlsx --cache cache.json
"""

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List
import pandas as pd
import logging

# Setup logger
LOG_FILE = "_temp_cache.log"
logging.basicConfig(
    filename=LOG_FILE,
    filemode="a",
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
)

# --- Reconfigure logging to avoid duplicate handlers and weird repr output
# Use a single, explicit config with one FileHandler and one StreamHandler.
# force=True clears any pre-existing handlers configured by the environment/IDE.
try:
    LOG_PATH = Path(__file__).with_name(LOG_FILE)
except NameError:
    # __file__ may not exist in some runners; fall back to CWD
    LOG_PATH = Path(LOG_FILE).resolve()

logging.basicConfig(  # type: ignore
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, mode="a", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
    force=True,  # Python 3.8+
)
logging.info(f"Лог будет писаться в: {LOG_PATH}")

# On Windows terminals, ensure stdout is UTF-8 to avoid mojibake
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Python 3.7+
    except Exception:
        pass

try:
    from cache_manager import INNCache
except ImportError:
    logging.error("Ошибка импорта: убедитесь, что cache_manager.py находится рядом со скриптом или в PYTHONPATH.")
    raise


EXPECTED_COLS = ["Наименование", "ИНН", "Номер дела", "Регион", "Дата окончания", "Сумма долга ФНС"]


def _clean_inn(value: Any) -> str:
    if pd.isna(value):
        return ""
    s = str(value).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s


def _maybe_int(value: Any):
    if pd.isna(value):
        return value
    s = str(value).strip().replace(" ", "").replace("\u00A0", "").replace(",", "")
    try:
        return int(float(s))
    except ValueError:
        return value


def _row_to_entry(row: Dict[str, Any]) -> Dict[str, Any]:
    entry = {}
    for col in EXPECTED_COLS:
        if col in row:
            entry[col] = row[col]

    if "ИНН" in entry:
        entry["ИНН"] = _clean_inn(entry["ИНН"])
    if "Сумма долга ФНС" in entry:
        entry["Сумма долга ФНС"] = _maybe_int(entry["Сумма долга ФНС"])

    return entry


def update_cache_from_excel(excel_path: Path, cache_path: Path, sheet_name: str | int | None = None) -> dict:
    """
    Read Excel, update cache.json; return a summary dict.
    """
    # Load Excel
    try:
        df = pd.read_excel(excel_path, sheet_name=sheet_name, dtype=str)
        # If multiple sheets were returned as a dict, pick the first one
        if isinstance(df, dict):
            first_key = next(iter(df))
            df = df[first_key]
    except Exception as e:
        logging.error(f"Не удалось прочитать Excel {excel_path}: {e}")
        sys.exit(2)

    missing = [c for c in ["ИНН"] if c not in df.columns]
    if missing:
        logging.error(f"В Excel отсутствуют обязательные колонки: {missing}")
        sys.exit(2)

    # Keep only relevant columns when present
    keep_cols = [c for c in EXPECTED_COLS if c in df.columns]
    df = df[keep_cols].copy()

    # Load cache
    cm = INNCache(str(cache_path))

    added, skipped, errors = 0, 0, 0
    added_inns: List[str] = []
    skipped_inns: List[str] = []
    error_rows: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        try:
            rec = row.to_dict()
            inn = _clean_inn(rec.get("ИНН", ""))

            if not inn:
                skipped += 1
                skipped_inns.append(f"(row {idx+2}: пустой ИНН)")
                continue

            # If already in cache, skip
            if cm.get(inn):
                skipped += 1
                skipped_inns.append(inn)
                continue

            entry = _row_to_entry(rec)
            cm.update(inn, entry)
            added += 1
            added_inns.append(inn)

        except Exception as e:
            errors += 1
            error_rows.append({"row_index": idx, "error": str(e)})

    # Save cache
    cm.save_cache()

    summary = {
        "excel": str(excel_path),
        "cache": str(cache_path),
        "total_rows": int(df.shape[0]),
        "added": added,
        "skipped": skipped,
        "errors": errors,
        "added_inns": added_inns,
        "skipped_inns": skipped_inns,
        "error_rows": error_rows,
    }
    return summary


def main():
    parser = argparse.ArgumentParser(description="Append missing INNs from Excel to JSON cache.")
    parser.add_argument("--excel", required=True, help="Путь к входному XLSX файлу.")
    parser.add_argument("--cache", required=True, help="Путь к JSON-файлу кэша.")
    parser.add_argument("--sheet", default=None, help="Имя листа Excel (или индекс). По умолчанию активный лист.")
    args = parser.parse_args()

    excel_path = Path(args.excel).expanduser().resolve()
    cache_path = Path(args.cache).expanduser().resolve()

    sheet = args.sheet
    if sheet is not None:
        try:
            sheet = int(sheet)
        except ValueError:
            # keep as string sheet name
            pass

    summary = update_cache_from_excel(excel_path, cache_path, sheet)

    logging.info(f"Готово. Обработано строк: {summary['total_rows']}, добавлено: {summary['added']}, "
                 f"пропущено: {summary['skipped']}, ошибок: {summary['errors']}")

    if summary["added_inns"]:
        logging.info("Добавлены ИНН: " + ", ".join(summary["added_inns"]))
    if summary["skipped_inns"]:
        logging.info("Пропущены (уже в кэше/пустые): " + ", ".join(summary["skipped_inns"]))
    if summary["errors"]:
        logging.error("Ошибки по строкам:")
        for er in summary["error_rows"]:
            logging.error(f"  - row={er['row_index']} error={er['error']}")


if __name__ == "__main__":
    cache = "inn_cache.json"
    xlsx = "filtered_rau_companies_with_debts_2.xlsx"
    try:
        summary = update_cache_from_excel(xlsx, cache)
        logging.info(f"Готово. Обработано строк: {summary['total_rows']}, добавлено: {summary['added']}, "
                    f"пропущено: {summary['skipped']}, ошибок: {summary['errors']}")
        if summary["added_inns"]:
            logging.info("Добавлены ИНН: " + ", ".join(summary["added_inns"]))
        if summary["skipped_inns"]:
            logging.info("Пропущены (уже в кэше/пустые): " + ", ".join(summary["skipped_inns"]))
        if summary["errors"]:
            logging.error("Ошибки по строкам:")
            for er in summary["error_rows"]:
                logging.error(f"  - row={er['row_index']} error={er['error']}")
    except Exception as e:
        logging.exception(f"Необработанная ошибка: {e}")
        sys.exit(1)
