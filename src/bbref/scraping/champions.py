"""Scrape NBA champions and their rosters, and MVP-vote candidates per season.

Both scrapers identify players by their Basketball-Reference slug (taken from the
link target) rather than by display name, so players sharing a name are not mixed up.
"""

from __future__ import annotations

import logging

import pandas as pd

from bbref.config import INTERIM_DIR, PROCESSED_DIR
from bbref.scraping.http import Fetcher, slug_from_href

log = logging.getLogger(__name__)


def _slug_to_player_id() -> dict[str, int]:
    players = pd.read_csv(INTERIM_DIR / "player_ids.csv")
    return players.set_index("Player-additional")["Player_Id"].to_dict()


def scrape_champions(delay: float = 3.0) -> None:
    """Write ``champions.csv`` (season, team_id) and ``team_players.csv`` (champion rosters)."""
    fetcher = Fetcher(delay=delay)
    index = fetcher.soup("/playoffs/")
    paths = [a["href"] for a in index.select('td[data-stat^="champion"] a[href^="/teams/"]')]

    rows = []
    for i, path in enumerate(paths, start=1):
        soup = fetcher.soup(path)
        season = soup.select_one("h1").text.split("\n")[1]

        # Resolve the season page to its franchise page to get a stable franchise name.
        franchise_path = soup.select("li.index a[href^='/teams/']")[0]["href"]
        franchise_name = fetcher.soup(franchise_path).select_one("h1").text[1:-2]

        slugs = [slug_from_href(a["href"]) for a in soup.select('td[data-stat^="player"] a')]
        rows.append((season, franchise_name, slugs))
        log.info("champion %d/%d done (%s %s)", i, len(paths), season, franchise_name)

    df = pd.DataFrame(rows, columns=["season", "franchise_name", "slug"])
    team_ids = pd.read_csv(PROCESSED_DIR / "team_ids.csv")
    df = df.merge(team_ids, on="franchise_name", how="inner")

    df[["season", "team_id"]].to_csv(PROCESSED_DIR / "champions.csv", index=False)

    roster = df.explode("slug")
    roster["Player_Id"] = roster["slug"].map(_slug_to_player_id())
    roster = roster.dropna(subset=["Player_Id"]).astype({"Player_Id": int})
    roster[["team_id", "season", "Player_Id"]].drop_duplicates().to_csv(
        PROCESSED_DIR / "team_players.csv", index=False
    )


def scrape_mvp_votes(delay: float = 3.0) -> None:
    """Write ``mvp_vote_results.csv``: every player who received MVP votes, per season."""
    fetcher = Fetcher(delay=delay)
    index = fetcher.soup("/awards/")
    paths = [a["href"] for a in index.select('a[href^="/awards/awards"]')]

    rows = []
    for i, path in enumerate(paths, start=1):
        soup = fetcher.soup(path)
        season = soup.find("h1").get_text().split(" ")[0]
        for link in soup.select('table[id^="mvp"] a[href^="/players/"]'):
            rows.append((season, slug_from_href(link["href"])))
        log.info("awards page %d/%d done (%s)", i, len(paths), season)

    df = pd.DataFrame(rows, columns=["season", "slug"]).drop_duplicates()
    df["Player_Id"] = df["slug"].map(_slug_to_player_id())
    df = df.dropna(subset=["Player_Id"]).astype({"Player_Id": int})
    df[["season", "Player_Id"]].to_csv(PROCESSED_DIR / "mvp_vote_results.csv", index=False)
