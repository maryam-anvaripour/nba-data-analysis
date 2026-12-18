# Basketball-Reference NBA Dataset & Analysis

A small end-to-end data project built on [Basketball-Reference](https://www.basketball-reference.com/):

1. **Scrape** franchises, players, awards and season totals.
2. **Process** the raw output into clean, normalised tables with stable integer ids.
3. **Load** them into a SQLite database (`database/nba.db`) through SQLAlchemy models.
4. **Analyse** the data with SQL, descriptive statistics and hypothesis tests in a Jupyter notebook.

The processed CSV files and the ready-built database are included, so you can start
analysing right away without scraping anything.

## Dataset at a glance

| Table | Rows | Description |
|---|---:|---|
| `players` | 5,384 | Every NBA/ABA player: height (cm), weight (kg), birth data, debut, career length, career points per game, drafting franchise |
| `season_top_players` | 25,243 | Season totals per player, 1950-2026 (rank, games, points, FG, FT, assists, fouls) |
| `mvp` | 70 | MVP award winners with their season averages |
| `mvp_vote_results` | 364 | Players who received MVP votes, per season |
| `teams` / `team_ids` | 53 | Franchise records: wins/losses, playoff appearances, titles, coach, arena, Hall of Famers, All-Star selections |
| `champion` | 89 | Champion franchise per season |
| `team_players` | 1,022 | Roster of each champion team |
| `colleges`, `high_schools`, `positions` | 367 / 2,521 / 7 | Lookup tables |
| `player_college`, `player_high_school`, `player_position` | | Link tables (a player can have several positions) |

```mermaid
erDiagram
    team_ids ||--|| teams : "team_id"
    team_ids ||--o{ players : "drafted by"
    teams ||--o{ champion : wins
    teams ||--o{ team_players : roster
    players ||--o{ team_players : plays
    players ||--o{ mvp : wins
    players ||--o{ mvp_vote_results : "receives votes"
    players ||--o{ season_top_players : "season stats"
    players ||--o{ player_college : attended
    colleges ||--o{ player_college : ""
    players ||--o{ player_high_school : attended
    high_schools ||--o{ player_high_school : ""
    players ||--o{ player_position : plays
    positions ||--o{ player_position : ""
```

Notes on the data:

- `season_top_players.season` is the **ending year** of the season (`2025` = 2024-25); the other
  season columns (`mvp`, `champion`, `team_players`, `mvp_vote_results`) use the `"2024-25"` format.
- Traded players have one row per team plus a combined `TOT` row on Basketball-Reference.
  Only the first row (the combined one) is kept, so `(player_id, season)` is unique.
- `players.team_id` is the franchise that **drafted** the player (empty for undrafted players).
- Players can list several colleges in one string (e.g. `"Kentucky, Duke"`); these are currently
  stored as a single `college_name`.

## Quick start

```bash
git clone https://github.com/maryam-anvaripour/basketball-Reference
cd basketball-reference

python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .                                      # makes the `bbref` package importable

python -m bbref.database.load                         # (re)build database/nba.db from data/processed/*.csv
jupyter notebook notebooks/data_analysis.ipynb
```

Query the database from anywhere:

```python
import sqlite3, pandas as pd

conn = sqlite3.connect("database/nba.db")
pd.read_sql("""
    SELECT p.player, m.season, m.points
    FROM mvp m JOIN players p ON p.player_id = m.player_id
    ORDER BY m.points DESC LIMIT 5
""", conn)
```

## Project structure

```
.
├── data/
│   ├── processed/        # final tables, one CSV per 
│   ├── interim/          # intermediate files: player 
│   └── raw/              # direct scraper output 
├── database/
│   └── nba.db            # SQLite database built from 
├── notebooks/
│   └── data_analysis.ipynb
├── src/bbref/
│   ├── config.py         # paths and constants
│   ├── scraping/         # teams, players, seasons, 
│   ├── processing/       # build_tables.py: raw -> 
├── pyproject.toml
└── requirements.txt
```

## Refreshing the data (optional)

The scrapers hit Basketball-Reference directly. Please read the site's
[terms of use](https://www.sports-reference.com/termsofuse.html) first, keep request rates low
(the defaults sleep 3-5 s between requests) and do not redistribute scraped data commercially.
The Selenium steps need Google Chrome and a matching ChromeDriver (Selenium 4.6+ downloads one automatically).

```bash
python -m bbref.scraping teams            # franchises         -> processed/teams.csv, team_ids.csv
python -m bbref.scraping players          # A-Z player index   -> raw/players.csv
python -m bbref.scraping player-details   # ~5,400 bio pages   -> raw/player_details_*.csv  (slow)
python -m bbref.scraping seasons          # season totals      -> raw/seasons_top_player.csv
python -m bbref.scraping mvp              # MVP winners        -> raw/mvp.csv

python -m bbref.processing.build_tables   # assign player ids, split into normalised tables

python -m bbref.scraping champions        # needs player ids   -> processed/champions.csv, team_players.csv
python -m bbref.scraping mvp-votes        # needs player ids   -> processed/mvp_vote_results.csv

python -m bbref.database.load             # rebuild database/nba.db
```

> The scrapers rely on the site's current HTML layout and will need updating if it changes.

## Analysis highlights

The notebook (`notebooks/data_analysis.ipynb`) contains SQL queries, distribution plots and
hypothesis tests (α = 0.05). Normality is checked with Shapiro-Wilk first, then a t-test or Mann-Whitney U test is used.

| Question | Test | Result |
|---|---|---|
| Is the height-to-weight ratio of top-20 scorers higher in the two seasons ending 2023-24 than in the two ending 2021-22? | Independent t-test | p = 0.53, no evidence of a change |
| Is the career-length-to-age ratio of the 2023-25 champions' players higher than that of the 2021-23 champions' players? | Mann-Whitney U | p = 0.999; the reverse direction is significant (p = 0.001): recent champion rosters are *less* experienced relative to age |
| Do recent champions have a higher experience-to-age ratio ("innate ability")? | Welch t-test | p = 0.066, not significant |
| Do players from different colleges differ in career scoring average? (colleges with ≥ 20 players) | One-way ANOVA | p < 0.001, significant |
| Do star players of 2000-19 have longer peak periods than those of 1970-89? | Welch t-test | p = 0.63, not significant |

Other results: Luka Dončić appears most often among MVP-vote receivers at point guard for 2019-20 to 2023-24,
and New York is the most common birthplace of MVP winners.

## About this project

This is a group project created during the [Quera](https://quera.ir) data science bootcamp.

**Team members**

- Hosein Akbari
- Maryam Anvaripour
- Ilia Arghadeh
- Amir Harati
- Selva Matini
- Atena Yousef Zadeh
