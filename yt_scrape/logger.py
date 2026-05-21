import logging
import sys
from pathlib import Path


def setup_logger(
    output_dir: str = "output", timestamp_str: str | None = None
) -> logging.Logger:
    """Set up and configure the central logger for yt-scrape.

    Outputs logs to both the console (stdout) and a timestamped file
    inside the `output/logs/` directory.
    """
    if timestamp_str is None:
        from datetime import datetime

        timestamp_str = datetime.now().strftime("%Y-%m-%d_%H%M%S")

    logger = logging.getLogger("yt_scrape")
    logger.setLevel(logging.INFO)

    # Prevent adding multiple handlers if setup is called multiple times
    if logger.handlers:
        return logger

    # Ensure log directory exists
    log_dir = Path(output_dir) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"yt_scrape_{timestamp_str}.log"

    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter("%(message)s")
    console_handler.setFormatter(console_formatter)

    # File Handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
