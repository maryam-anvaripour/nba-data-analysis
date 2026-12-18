"""Central place for filesystem paths used across the project."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"

DB_PATH = PROJECT_ROOT / "database" / "nba.db"
DB_URL = f"sqlite:///{DB_PATH.as_posix()}"

BASE_URL = "https://www.basketball-reference.com"

RAW_DIR = DATA_DIR / "raw"  # direct scraper output (not committed to git)

FIRST_SEASON_YEAR = 1950   # first NBA season covered by the season-totals scraper
LAST_SEASON_YEAR = 2026    # ending year of the most recent season to scrape
