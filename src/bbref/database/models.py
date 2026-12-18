"""SQLAlchemy ORM models describing the NBA database schema."""

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import declarative_base

from bbref.config import DB_URL

Base = declarative_base()


def get_engine(url: str = DB_URL):
    """Return a SQLAlchemy engine (defaults to ``database/nba.db``)."""
    return create_engine(url, echo=False)


# --------------------------------------------------------------------------- #
# Teams
# --------------------------------------------------------------------------- #
class TeamID(Base):
    """Lookup table: franchise id -> franchise name."""

    __tablename__ = "team_ids"

    team_id = Column(Integer, primary_key=True)
    franchise_name = Column(String)


class Team(Base):
    """Franchise-level statistics."""

    __tablename__ = "teams"

    team_id = Column(Integer, ForeignKey("team_ids.team_id"), primary_key=True)
    franchise_name = Column(String)
    location = Column(String)

    seasons_played = Column(Integer)
    seasons_played_ft = Column(String)  # e.g. "1949-50 to 2025-26"

    total_matches = Column(Integer)
    total_wins = Column(Integer)
    total_loss = Column(Integer)
    w_l_ratio = Column(String)

    playoff_appearances = Column(Integer)
    championships = Column(Integer)

    coach = Column(String)
    leagues = Column(String)  # stringified list, e.g. "['NBA']"

    hof_count = Column(Integer)
    asg_count = Column(Integer)

    arena_name = Column(String)


# --------------------------------------------------------------------------- #
# Players
# --------------------------------------------------------------------------- #
class Player(Base):
    __tablename__ = "players"

    player_id = Column(Integer, primary_key=True)
    player = Column(String)

    from_year = Column(Integer)
    to_year = Column(Integer)

    player_additional = Column(String)  # Basketball-Reference slug, e.g. "jamesle01"

    shoots = Column(String)

    height = Column(Float)  # cm
    weight = Column(Float)  # kg

    born_date = Column(String)
    born_city_country = Column(String)

    league = Column(String)
    nba_debut = Column(String)

    career_length = Column(String)  # e.g. "5 year"
    points = Column(Float)  # career points per game

    death_date = Column(String)
    age = Column(Float)

    team_id = Column(Integer, ForeignKey("team_ids.team_id"))  # drafting franchise


class College(Base):
    __tablename__ = "colleges"

    college_id = Column(Integer, primary_key=True)
    college_name = Column(String)


class HighSchool(Base):
    __tablename__ = "high_schools"

    high_school_id = Column(Integer, primary_key=True)
    high_school_name = Column(String)


class Position(Base):
    __tablename__ = "positions"

    position_id = Column(Integer, primary_key=True)
    position_name = Column(String)


class PlayerCollege(Base):
    __tablename__ = "player_college"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.player_id"))
    college_id = Column(Integer, ForeignKey("colleges.college_id"))

    __table_args__ = (UniqueConstraint("player_id", "college_id"),)


class PlayerHighSchool(Base):
    __tablename__ = "player_high_school"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.player_id"))
    high_school_id = Column(Integer, ForeignKey("high_schools.high_school_id"))

    __table_args__ = (UniqueConstraint("player_id", "high_school_id"),)


class PlayerPosition(Base):
    __tablename__ = "player_position"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.player_id"))
    position_id = Column(Integer, ForeignKey("positions.position_id"), nullable=True)

    __table_args__ = (UniqueConstraint("player_id", "position_id"),)


# --------------------------------------------------------------------------- #
# Awards and seasons
# --------------------------------------------------------------------------- #
class MVP(Base):
    """League MVP award winners with their season averages."""

    __tablename__ = "mvp"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.player_id"), nullable=False)
    season = Column(String, nullable=False)  # e.g. "2024-25"
    league = Column(String)
    age = Column(Integer)
    games = Column(Integer)
    points = Column(Float)
    minutes_played = Column(Float)
    total_rebounds = Column(Float)
    assists = Column(Float)
    steals = Column(Float)
    blocks = Column(Float)
    field_goal_percentage = Column(Float)
    three_point_field_goal_percentage = Column(Float)
    free_throw_percentage = Column(Float)
    win_shares = Column(Float)

    __table_args__ = (UniqueConstraint("player_id", "season", name="uq_mvp_player_season"),)


class MvpVoteResults(Base):
    """Players who received MVP votes in a given season."""

    __tablename__ = "mvp_vote_results"

    id = Column(Integer, primary_key=True)
    season = Column(String, nullable=False)  # e.g. "2024-25"
    player_id = Column(Integer, ForeignKey("players.player_id"))

    __table_args__ = (UniqueConstraint("player_id", "season", name="uq_vote_player_season"),)


class SeasonTopPlayer(Base):
    """Season totals leaderboard (one row per player per season)."""

    __tablename__ = "season_top_players"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.player_id"), nullable=False)
    rank = Column(Integer)
    season = Column(Integer, nullable=False)  # ending year, e.g. 2025 = 2024-25
    position = Column(String)
    age = Column(Integer)
    games = Column(Integer)
    points = Column(Float)
    field_goals = Column(Integer)
    field_goal_attempts = Column(Integer)
    field_goal_percentage = Column(Float)
    free_throws = Column(Integer)
    free_throw_attempts = Column(Integer)
    free_throw_percentage = Column(Float)
    assists = Column(Integer)
    personal_fouls = Column(Integer)

    __table_args__ = (UniqueConstraint("player_id", "season", name="uq_player_season"),)


# --------------------------------------------------------------------------- #
# Team / season relations
# --------------------------------------------------------------------------- #
class Champion(Base):
    __tablename__ = "champion"

    id = Column(Integer, primary_key=True)
    season = Column(String, nullable=False)  # e.g. "2024-25"
    team_id = Column(Integer, ForeignKey("teams.team_id"))


class TeamPlayers(Base):
    """Roster of the champion team of each season."""

    __tablename__ = "team_players"

    id = Column(Integer, primary_key=True)
    season = Column(String, nullable=False)  # e.g. "2024-25"
    team_id = Column(Integer, ForeignKey("teams.team_id"))
    player_id = Column(Integer, ForeignKey("players.player_id"))


def create_tables(engine=None) -> None:
    """Create all tables (no-op for tables that already exist)."""
    Base.metadata.create_all(engine or get_engine())
