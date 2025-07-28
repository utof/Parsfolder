import logging
import sys

def setup_logger():
    """Sets up a logger that writes to both console and a file."""
    # Get the root logger
    logger = logging.getLogger()
    
    # Prevent setting up handlers multiple times
    if logger.hasHandlers():
        return logger
        
    logger.setLevel(logging.DEBUG)  # Set the lowest level to capture everything

    # --- File Handler ---
    # This handler writes all DEBUG level messages and above to a file.
    # This is for maximum detail for debugging.
    file_handler = logging.FileHandler("parser_debug_log.txt", mode='w', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(message)s')
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # --- Console Handler ---
    # This handler prints INFO level messages and above to the console.
    # This is for the user to see real-time progress without being overwhelmed.
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(levelname)s: %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    return logger
