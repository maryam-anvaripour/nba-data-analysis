"""Build ``database/nba.db`` from the CSV tables in ``data/processed``.

Usage::

    python -m bbref.database.load            # rebuild database/nba.db
    python -m bbref.database.load --db other.db
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from bbref.config import DB_PATH, PROCESSED_DIR
from bbref.database import models as m

log = logging.getLogger(__name__)


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> list of dicts with NaN replaced by ``None``."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


def _ints(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Cast columns to nullable integers (CSV floats such as ``25.0`` -> ``25``)."""
    df = df.copy()
    for col in cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    return df


def _read(name: str, directory: Path) -> pd.DataFrame:
    return pd.read_csv(directory / f"{name}.csv")


def _renamed(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    return df.rename(columns=mapping)[list(mapping.values())]


# Each loader returns (ORM model, DataFrame whose columns match the model's attributes).
def _team_ids(d: Path):
    df = _renamed(_read("team_ids", d), {"team_id": "team_id", "franchise_name": "franchise_name"})
    return m.TeamID, _ints(df, ["team_id"])


def _teams(d: Path):
    df = _renamed(
        _read("teams", d),
        {
            "team_id": "team_id",
            "franchise_name": "franchise_name",
            "location": "location",
            "seasons_played": "seasons_played",
            "seasons_played_FT": "seasons_played_ft",
            "total_matches": "total_matches",
            "total_wins": "total_wins",
            "total_loss": "total_loss",
            "w_l_ratio": "w_l_ratio",
            "playoff_appearances": "playoff_appearances",
            "Championships": "championships",
            "coach": "coach",
            "leageus": "leagues",  # typo fixed in the schema
            "HOF_count": "hof_count",
            "ASG_count": "asg_count",
            "arena_name": "arena_name",
        },
    )
    int_cols = ["team_id", "seasons_played", "total_matches", "total_wins", "total_loss",
                "playoff_appearances", "championships", "hof_count", "asg_count"]
    return m.Team, _ints(df, int_cols)


def _players(d: Path):
    df = _renamed(
        _read("players", d),
        {
            "Player_Id": "player_id",
            "Player": "player",
            "From": "from_year",
            "To": "to_year",
            "Player-additional": "player_additional",
            "shoots": "shoots",
            "height": "height",
            "weight": "weight",
            "born_date": "born_date",
            "born_city_country": "born_city_country",
            "league": "league",
            "nba_debut": "nba_debut",
            "career_length": "career_length",
            "points": "points",
            "death_date": "death_date",
            "age": "age",
            "team_id": "team_id",
        },
    )
    return m.Player, _ints(df, ["player_id", "from_year", "to_year", "team_id"])


def _colleges(d: Path):
    return m.College, _ints(_read("colleges", d), ["college_id"])


def _high_schools(d: Path):
    return m.HighSchool, _ints(_read("high_schools", d), ["high_school_id"])


def _positions(d: Path):
    return m.Position, _ints(_read("positions", d), ["position_id"])


def _player_college(d: Path):
    df = _renamed(_read("player_college", d), {"Player_Id": "player_id", "college_id": "college_id"})
    return m.PlayerCollege, _ints(df, ["player_id", "college_id"]).drop_duplicates()


def _player_high_school(d: Path):
    df = _renamed(_read("player_high_school", d), {"Player_Id": "player_id", "high_school_id": "high_school_id"})
    return m.PlayerHighSchool, _ints(df, ["player_id", "high_school_id"]).drop_duplicates()


def _player_position(d: Path):
    df = _renamed(_read("player_position", d), {"Player_Id": "player_id", "position_id": "position_id"})
    return m.PlayerPosition, _ints(df, ["player_id", "position_id"]).drop_duplicates()


def _mvp(d: Path):
    df = _renamed(
        _read("mvp", d),
        {
            "Player_Id": "player_id",
            "Season": "season",
            "Lg": "league",
            "Age": "age",
            "G": "games",
            "PTS": "points",
            "MP": "minutes_played",
            "TRB": "total_rebounds",
            "AST": "assists",
            "STL": "steals",
            "BLK": "blocks",
            "FG%": "field_goal_percentage",
            "3P%": "three_point_field_goal_percentage",
            "FT%": "free_throw_percentage",
            "WS": "win_shares",
        },
    )
    df = _ints(df, ["player_id", "age", "games"])
    return m.MVP, df.drop_duplicates(["player_id", "season"])


def _season_top_players(d: Path):
    df = _renamed(
        _read("season_top_players", d),
        {
            "Player_Id": "player_id",
            "Rk": "rank",
            "Year": "season",
            "Pos": "position",
            "Age": "age",
            "G": "games",
            "PTS": "points",
            "FG": "field_goals",
            "FGA": "field_goal_attempts",
            "FG%": "field_goal_percentage",
            "FT": "free_throws",
            "FTA": "free_throw_attempts",
            "FT%": "free_throw_percentage",
            "AST": "assists",
            "PF": "personal_fouls",
        },
    )
    int_cols = ["player_id", "rank", "season", "age", "games", "points", "field_goals",
                "field_goal_attempts", "free_throws", "free_throw_attempts", "assists", "personal_fouls"]
    df = _ints(df, int_cols)
    # Traded players have one row per team plus a combined "TOT" row listed first;
    # keep that first row so each (player, season) pair is unique.
    return m.SeasonTopPlayer, df.drop_duplicates(["player_id", "season"], keep="first")


def _champions(d: Path):
    df = _renamed(_read("champions", d), {"season": "season", "team_id": "team_id"})
    return m.Champion, _ints(df, ["team_id"]).drop_duplicates()


def _team_players(d: Path):
    df = _renamed(_read("team_players", d), {"season": "season", "team_id": "team_id", "Player_Id": "player_id"})
    return m.TeamPlayers, _ints(df, ["team_id", "player_id"]).drop_duplicates()


def _mvp_vote_results(d: Path):
    df = _renamed(_read("mvp_vote_results", d), {"season": "season", "Player_Id": "player_id"})
    return m.MvpVoteResults, _ints(df, ["player_id"]).drop_duplicates()


# Order matters only for readability: parents before children.
LOADERS = [
    _team_ids, _teams, _players, _colleges, _high_schools, _positions,
    _player_college, _player_high_school, _player_position,
    _mvp, _season_top_players, _champions, _team_players, _mvp_vote_results,
]


def build_database(db_path: Path = DB_PATH, processed_dir: Path = PROCESSED_DIR) -> Path:
    """Drop and recreate ``db_path`` from the CSV files in ``processed_dir``."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    engine = m.get_engine(f"sqlite:///{db_path.as_posix()}")
    m.create_tables(engine)

    with Session(engine) as session:
        for loader in LOADERS:
            model, df = loader(processed_dir)
            session.bulk_insert_mappings(model, _records(df))
            log.info("%-20s %6d rows", model.__tablename__, len(df))
        session.commit()
    return db_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB_PATH, help="output SQLite file")
    parser.add_argument("--data", type=Path, default=PROCESSED_DIR, help="folder with processed CSV tables")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    path = build_database(args.db, args.data)
    log.info("Database written to %s", path)


if __name__ == "__main__":
    main()
