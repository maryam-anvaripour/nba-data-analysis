"""Scrape the player index and every player's biography block (Selenium)."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from io import StringIO

import pandas as pd
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

from bbref.config import BASE_URL, RAW_DIR
from bbref.scraping.browser import export_table_csv, make_driver

log = logging.getLogger(__name__)

# No NBA player surname starts with "x", so the site has no /players/x/ index.
LETTERS = "abcdefghijklmnopqrstuvwyz"
MAX_ATTEMPTS = 5


# --------------------------------------------------------------------------- #
# Player index (name, years, position, ...) - one page per letter
# --------------------------------------------------------------------------- #
def scrape_player_index() -> pd.DataFrame:
    """Download the A-Z player index and write ``data/raw/players.csv``."""
    driver = make_driver()
    frames = []
    try:
        for letter in LETTERS:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    driver.get(f"{BASE_URL}/players/{letter}/")
                    WebDriverWait(driver, 5).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "[data-row]"))
                    )
                    text = export_table_csv(
                        driver, '//*[@id="players_sh"]/div/ul/li[1]', "csv_players"
                    )
                    frames.append(pd.read_csv(StringIO(text[text.find("Player"):])))
                    log.info("players/%s done", letter)
                    break
                except Exception as exc:
                    log.warning("players/%s attempt %d failed: %s", letter, attempt, exc)
            else:
                raise RuntimeError(f"Giving up on players/{letter}/")
    finally:
        driver.quit()

    players = pd.concat(frames, ignore_index=True)
    players = players[players["Player"] != "Player"]  # drop repeated header rows
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    players.to_csv(RAW_DIR / "players.csv", index=False)
    return players


# --------------------------------------------------------------------------- #
# Player biography pages
# --------------------------------------------------------------------------- #
def _fetch_bio(driver, slug: str) -> str | None:
    """Return the text of the ``#info`` block of a player page, or ``None`` on failure."""
    driver.get(f"{BASE_URL}/players/{slug[0]}/{slug}.html")
    driver.implicitly_wait(3)

    for _ in range(MAX_ATTEMPTS):
        try:  # expands "More bio, uniform, draft info" when present
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "meta_more_button"))
            ).click()
        except Exception:
            pass

        try:
            info = WebDriverWait(driver, 60).until(
                EC.presence_of_element_located((By.ID, "info"))
            ).text
            if "More bio, uniform, draft info" not in info:
                return info
        except Exception:
            pass
        driver.refresh()
    return None


def _scrape_batch(slugs: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    driver = make_driver(fast_load=True)
    fetched, failed = [], []
    try:
        for slug in slugs:
            info = _fetch_bio(driver, slug)
            if info:
                fetched.append((slug, info))
            else:
                failed.append(slug)
    finally:
        driver.quit()
    return fetched, failed


def scrape_bios(slugs: list[str], workers: int = 6) -> tuple[list[tuple[str, str]], list[str]]:
    """Fetch biography text for each slug using ``workers`` parallel browsers.

    Returns ``(fetched, failed)`` where ``fetched`` is a list of ``(slug, text)``.
    """
    size = -(-len(slugs) // workers)  # ceil division
    chunks = [slugs[i:i + size] for i in range(0, len(slugs), size)]
    fetched, failed = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for ok, bad in pool.map(_scrape_batch, chunks):
            fetched += ok
            failed += bad
    return fetched, failed


def _search(patterns: list[str], text: str, group: int = 1) -> str | None:
    """Return the first match of any pattern (tried in order), else ``None``."""
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(group)
    return None


def parse_bio(slug: str, text: str) -> dict | None:
    """Turn a biography text block into a flat record.

    Returns ``None`` when a mandatory field (position, shooting hand, size, birth data,
    career length, scoring average) is missing, e.g. for incomplete player pages.
    """
    size = re.search(r"\((\d+)cm, (\d+)kg\)", text)
    required = {
        "position": _search([r"Position: ([\w\s]*)"], text),
        "shoots": _search([r"Shoots: (\w+\s*\w*)\n"], text),
        "born_date": _search([r"Born: (\w+ \d*,*\s*\d*)"], text),
        "born_city_country": _search([r" in ([\w\s,\.-]*)\n"], text),
        "career_length": _search(
            [r"Career Length: ([\w\s]*year)", r"Experience: ([\w\s]*year)", r"Experience: ([\w\s]*Rookie)"], text
        ),
        "points": _search([r"PTS\n([\d\.]*)"], text),
    }
    if size is None or any(v is None for v in required.values()):
        return None

    age = _search([r"Age: (\d+)"], text)
    death_date = None if age else _search([r"Died: (\w+ \d*,* \d*)"], text)

    nba_debut = _search([r"NBA Debut: (\w* \d*, \d*)"], text)
    league = "NBA" if nba_debut else None
    if not nba_debut:
        nba_debut = _search([r"ABA Debut: (\w* \d*, \d*)"], text)
        league = "ABA" if nba_debut else None

    return {
        "player_id": slug,  # renamed to "Player-additional" in the processing step
        "position": required["position"],
        "shoots": required["shoots"],
        "height": size.group(1),
        "weight": size.group(2),
        "born_date": required["born_date"],
        "age": age,
        "born_city_country": required["born_city_country"],
        "college": _search([r"College: ([\w\s,]*)", r"Colleges: ([\w\s,]*)"], text),
        "high school": _search([r"High School: ([\w\s\.]*)in", r"High Schools: ([\w\s\.]*)in"], text),
        "team": _search([r"Draft: ([\w\s\.]*)"], text),  # drafting team
        "league": league,
        "nba_debut": nba_debut,
        "career_length": required["career_length"],
        "points": required["points"],
        "death_date": death_date,
    }


def scrape_player_details(workers: int = 6, chunk_size: int = 1800) -> None:
    """Scrape all player bios; writes ``data/raw/player_details_<n>.csv`` per chunk.

    Chunking means a crash only loses the current chunk of ``chunk_size`` players.
    """
    players = pd.read_csv(RAW_DIR / "players.csv")
    slugs = players["Player-additional"].dropna().tolist()

    all_failed: list[str] = []
    for n, start in enumerate(range(0, len(slugs), chunk_size), start=1):
        fetched, failed = scrape_bios(slugs[start:start + chunk_size], workers=workers)
        records = [r for r in (parse_bio(s, t) for s, t in fetched) if r]
        skipped = len(fetched) - len(records)
        pd.DataFrame(records).to_csv(RAW_DIR / f"player_details_{n}.csv", index=False)
        log.info("chunk %d: %d parsed, %d unparseable, %d not fetched",
                 n, len(records), skipped, len(failed))
        all_failed += failed

    if all_failed:
        pd.Series(all_failed, name="Player-additional").to_csv(RAW_DIR / "player_details_failed.csv", index=False)
