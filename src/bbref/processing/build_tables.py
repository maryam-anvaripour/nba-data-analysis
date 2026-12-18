"""Turn raw scraper output into the normalised CSV tables in ``data/processed``.

Inputs (``data/raw`` and ``data/interim``)::

    raw/players.csv              A-Z player index          (scraping: players)
    raw/player_details_*.csv     player biographies        (scraping: player-details)
    raw/mvp.csv                  MVP winners               (scraping: mvp)
    raw/seasons_top_player.csv   season totals             (scraping: seasons)
    interim/teams_with_names.csv franchises + former names (scraping: teams)

Outputs: ``interim/player_ids.csv``, ``interim/player_details_ids.csv`` and the processed
tables ``players``, ``mvp``, ``season_top_players``, ``colleges``, ``high_schools``,
``positions``, ``player_college``, ``player_high_school`` and ``player_position``.

Usage::

    python -m bbref.processing.build_tables
"""

from __future__ import annotations

import ast
import logging

import pandas as pd

from bbref.config import INTERIM_DIR, PROCESSED_DIR, RAW_DIR

log = logging.getLogger(__name__)

# Columns of the biography table that are replaced by link tables or lookups.
DROPPED_FROM_PLAYERS = ["franchise_name", "team", "high school", "college", "position"]


# --------------------------------------------------------------------------- #
# Step 1: stable integer ids for players
# --------------------------------------------------------------------------- #
def add_player_ids(players: pd.DataFrame) -> pd.DataFrame:
    """Drop repeated header rows and add a 0-based ``Player_Id`` column."""
    players = players[players["Player"] != "Player"].reset_index(drop=True)
    return players.reset_index().rename(columns={"index": "Player_Id"})


def attach_player_ids(table: pd.DataFrame, players: pd.DataFrame) -> pd.DataFrame:
    """Left-join ``Player_Id`` onto ``table`` via the ``Player-additional`` slug."""
    return table.merge(players[["Player_Id", "Player-additional"]], on="Player-additional", how="left")


# --------------------------------------------------------------------------- #
# Step 2: biographies + drafting-team id
# --------------------------------------------------------------------------- #
def team_name_lookup(teams: pd.DataFrame) -> pd.DataFrame:
    """One row per (franchise, name it has ever used) with its ``team_id``.

    ``names`` is a stringified list such as ``"['Atlanta Hawks', ' St. Louis Hawks']"``;
    surrounding whitespace is stripped so old names match player pages. Franchises
    without former names fall back to their current name.
    """
    teams = teams[["team_id", "franchise_name", "names"]].copy()

    def parse(value) -> list[str]:
        return [n.strip() for n in ast.literal_eval(value)] if isinstance(value, str) else []

    teams["names"] = teams["names"].apply(parse)
    teams = teams.explode("names", ignore_index=True)
    missing = teams["names"].isna()
    teams.loc[missing, "names"] = teams.loc[missing, "franchise_name"]
    return teams.drop_duplicates(subset=["names"])


def build_player_details(details: pd.DataFrame, players: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    """Concatenate biography chunks, add drafting ``team_id`` and ``Player_Id``."""
    details = details.rename(columns={"player_id": "Player-additional"})
    lookup = team_name_lookup(teams)
    details = details.merge(lookup, left_on="team", right_on="names", how="left").drop(columns="names")
    details = attach_player_ids(details, players)
    return details.drop_duplicates(subset=["Player-additional"])


# --------------------------------------------------------------------------- #
# Step 3: split into normalised tables
# --------------------------------------------------------------------------- #
def _lookup_and_links(values: pd.Series, id_col: str, name_col: str, key: pd.Series):
    """Build a lookup table of unique values and a (Player_Id, id) link table."""
    lookup = pd.DataFrame(values.unique()).reset_index().rename(columns={"index": id_col, 0: name_col})
    links = pd.DataFrame({"Player_Id": key, name_col: values.values}).merge(lookup, on=name_col)
    return lookup, links[["Player_Id", id_col]]


def split_tables(players: pd.DataFrame, details: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Split the joined player data into ``players`` plus lookup and link tables."""
    player_all = players[["Player_Id", "Player", "From", "To"]].merge(details, on="Player_Id", how="left")

    colleges, player_college = _lookup_and_links(
        player_all["college"], "college_id", "college_name", player_all["Player_Id"])
    high_schools, player_high_school = _lookup_and_links(
        player_all["high school"], "high_school_id", "high_school_name", player_all["Player_Id"])

    # A player can list several positions: "Point Guard and Shooting Guard".
    pos = player_all[["Player_Id", "position"]].copy()
    pos["position"] = pos["position"].str.split(r"\band\b", regex=True)
    pos = pos.explode("position")
    pos["position"] = pos["position"].str.strip()
    positions = pd.DataFrame(pos["position"].unique()).dropna().reset_index().rename(
        columns={"index": "position_id", 0: "position_name"})
    player_position = pos.merge(positions, left_on="position", right_on="position_name")[["Player_Id", "position_id"]]

    return {
        "players": player_all.drop(columns=DROPPED_FROM_PLAYERS),
        "colleges": colleges,
        "high_schools": high_schools,
        "player_college": player_college,
        "player_high_school": player_high_school,
        "positions": positions,
        "player_position": player_position,
    }


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    players = add_player_ids(pd.read_csv(RAW_DIR / "players.csv"))
    players.to_csv(INTERIM_DIR / "player_ids.csv", index=False)

    mvp = pd.read_csv(RAW_DIR / "mvp.csv").drop(columns="Tm", errors="ignore")
    attach_player_ids(mvp, players).to_csv(PROCESSED_DIR / "mvp.csv", index=False)

    seasons = pd.read_csv(RAW_DIR / "seasons_top_player.csv")
    attach_player_ids(seasons, players).to_csv(PROCESSED_DIR / "season_top_players.csv", index=False)

    chunks = sorted(RAW_DIR.glob("player_details_[0-9]*.csv"))
    details = pd.concat([pd.read_csv(f) for f in chunks]).drop_duplicates()
    teams = pd.read_csv(INTERIM_DIR / "teams_with_names.csv")
    details = build_player_details(details, players, teams)
    details.to_csv(INTERIM_DIR / "player_details_ids.csv", index=False)

    for name, table in split_tables(players, details).items():
        table.to_csv(PROCESSED_DIR / f"{name}.csv", index=False)
        log.info("%-20s %6d rows", name, len(table))


if __name__ == "__main__":
    main()
