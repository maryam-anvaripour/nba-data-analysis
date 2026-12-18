"""Scrape franchise-level data from https://www.basketball-reference.com/teams/ ."""

from __future__ import annotations

import logging

import pandas as pd

from bbref.config import INTERIM_DIR, PROCESSED_DIR
from bbref.scraping.http import Fetcher

log = logging.getLogger(__name__)

COLUMNS = [
    "franchise_name", "location", "names", "seasons_played", "seasons_played_FT",
    "total_matches", "total_wins", "total_loss", "w_l_ratio", "playoff_appearances",
    "Championships", "coach", "leageus", "HOF_count", "ASG_count", "arena_name",
]


def _after_label(soup, label: str) -> str:
    """Text node that follows ``<strong>label</strong>`` in the franchise header."""
    return soup.find("strong", string=label).next_sibling.strip()


def _count_from_h2(fetcher: Fetcher, soup, link_text: str, suffix: str) -> int:
    """Read the count shown in the ``<h2>`` of a franchise's *Hall of Fame* / *All-Star* page."""
    href = soup.find("a", string=link_text)["href"]
    heading = fetcher.soup(href).select_one("h2").text
    return 0 if "More" in heading else int(heading.split(suffix)[0].strip())


def scrape_team(fetcher: Fetcher, path: str) -> dict:
    """Scrape a single franchise page (e.g. ``/teams/ATL/``)."""
    soup = fetcher.soup(path)

    # The <h1> is padded with whitespace, e.g. "\nAtlanta Hawks Franchise Index\n".
    franchise_name = soup.select_one("h1").text[1:-2]
    location = _after_label(soup, "Location:")

    names = []
    if soup.find("strong", string="Team Names:"):
        names = [n.strip() for n in _after_label(soup, "Team Names:").split(",")]

    seasons = _after_label(soup, "Seasons:").split(";")
    seasons_played = seasons[0].split("(")[0].strip()
    seasons_played_ft = seasons[1][6:]

    record = _after_label(soup, "Record:").split(",")
    wins, losses = (int(x) for x in record[0].split("-"))
    w_l_ratio = record[1][2:].split("\n")[0]

    playoff_appearances = _after_label(soup, "Playoff Appearances:").split("\n")[0]
    championships = _after_label(soup, "Championships:").split("\n")[0]
    coach = soup.select_one('td[data-stat="coaches"] a').text
    leagues = list({a.text for a in soup.select('td[data-stat="lg_id"] a')})

    hof_count = _count_from_h2(fetcher, soup, "Hall of Fame", "Hall of Famer")
    asg_count = _count_from_h2(fetcher, soup, "All-Star Game", "Selections")

    # The arena is listed on the individual season pages; use the first one that has it.
    arena_name = None
    for link in (a["href"] for a in soup.select('th[scope="row"] a')):
        arena = fetcher.soup(link).find("strong", string="Arena:")
        if arena:
            arena_name = arena.next_sibling.strip()
            break

    return {
        "franchise_name": franchise_name,
        "location": location,
        "names": names,
        "seasons_played": seasons_played,
        "seasons_played_FT": seasons_played_ft,
        "total_matches": wins + losses,
        "total_wins": wins,
        "total_loss": losses,
        "w_l_ratio": w_l_ratio,
        "playoff_appearances": playoff_appearances,
        "Championships": championships,
        "coach": coach,
        "leageus": leagues,
        "HOF_count": hof_count,
        "ASG_count": asg_count,
        "arena_name": arena_name,
    }


def scrape_teams(delay: float = 5.0) -> pd.DataFrame:
    """Scrape every franchise and write ``teams``, ``team_ids`` and ``teams_with_names`` tables."""
    fetcher = Fetcher(delay=delay)
    index = fetcher.soup("/teams/")
    paths = [a["href"] for a in index.select('tr.full_table a[href^="/teams/"]')]

    rows = []
    for i, path in enumerate(paths, start=1):
        rows.append(scrape_team(fetcher, path))
        log.info("team %d/%d done (%s)", i, len(paths), rows[-1]["franchise_name"])

    df = pd.DataFrame(rows, columns=COLUMNS)
    df.insert(0, "team_id", range(1, len(df) + 1))  # ids follow the order of the /teams/ page

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    df.drop(columns="names").to_csv(PROCESSED_DIR / "teams.csv", index=False)
    df[["team_id", "franchise_name"]].to_csv(PROCESSED_DIR / "team_ids.csv", index=False)
    df.to_csv(INTERIM_DIR / "teams_with_names.csv", index=False)
    return df
