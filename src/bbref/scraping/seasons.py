"""Scrape season totals (per-season scoring leaderboards) and the MVP award table (Selenium)."""

from __future__ import annotations

import logging
from io import StringIO

import pandas as pd
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

from bbref.config import BASE_URL, FIRST_SEASON_YEAR, LAST_SEASON_YEAR, RAW_DIR
from bbref.scraping.browser import export_table_csv, make_driver

log = logging.getLogger(__name__)

SEASON_COLUMNS = [
    "Rk", "Player", "Age", "Team", "Pos", "G", "FG", "FGA", "FG%", "FT", "FTA", "FT%",
    "AST", "PF", "PTS", "Trp-Dbl", "Awards", "Player-additional",
]
MAX_ATTEMPTS = 5


def scrape_mvp() -> pd.DataFrame:
    """Download the MVP award table and write ``data/raw/mvp.csv``."""
    driver = make_driver(headless=False)  # the original notebook ran this step with a visible browser
    try:
        driver.get(f"{BASE_URL}/awards/mvp.html")
        text = export_table_csv(driver, '//*[@id="mvp_NBA_sh"]/div/ul/li[1]', "csv_mvp_NBA")
    finally:
        driver.quit()

    # The hidden player-slug column is exported with the placeholder header "-9999".
    text = text[text.find("Season"):].replace("-9999", "Player-additional")
    mvp = pd.read_csv(StringIO(text))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    mvp.to_csv(RAW_DIR / "mvp.csv", index=False)
    return mvp


def scrape_season_totals(first: int = FIRST_SEASON_YEAR, last: int = LAST_SEASON_YEAR) -> pd.DataFrame:
    """Download the per-player season totals for every season in ``first..last``.

    ``Year`` is the *ending* year of the season (2025 = 2024-25). The result is written
    to ``data/raw/seasons_top_player.csv``, ordered by points within each season.
    """
    driver = make_driver(fast_load=True)
    frames = []
    try:
        for year in range(first, last + 1):
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    driver.get(f"{BASE_URL}/leagues/NBA_{year}_totals.html")
                    driver.implicitly_wait(2)
                    WebDriverWait(driver, 40).until(EC.presence_of_element_located(
                        (By.XPATH, '//*[@id="totals_stats_sh"]/div[2]/ul/li[1]')))
                    text = export_table_csv(
                        driver,
                        share_xpath='//*[@id="totals_stats_sh"]/div[2]/ul/li[1]',
                        csv_element_id="csv_totals_stats",
                        hover_xpath='//*[@id="totals_stats"]/tbody/tr[7]/td[1]',
                    )
                    table = pd.read_csv(StringIO(text[text.find("Rk"):]))
                    table = table.reindex(columns=SEASON_COLUMNS)[:-1]  # last row is the league total
                    table["Year"] = year
                    frames.append(table)
                    log.info("season %d done (%d rows)", year, len(table))
                    break
                except Exception as exc:
                    log.warning("season %d attempt %d failed: %s", year, attempt, exc)
            else:
                log.error("skipping season %d after %d failed attempts", year, MAX_ATTEMPTS)
    finally:
        driver.quit()

    seasons = pd.concat(frames, ignore_index=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    seasons.to_csv(RAW_DIR / "seasons_top_player.csv", index=False)
    return seasons
