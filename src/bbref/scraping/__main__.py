"""Command line entry point: ``python -m bbref.scraping <step>``.

Run the steps in this order (later steps read the output of earlier ones)::

    teams -> players -> player-details -> seasons -> mvp -> champions -> mvp-votes
    then:  python -m bbref.processing.build_tables
"""

import argparse
import logging


def main() -> None:
    steps = {
        "teams": "franchise table",
        "players": "A-Z player index",
        "player-details": "biography of every player (slow: ~5,400 pages)",
        "seasons": "season totals 1950-present",
        "mvp": "MVP award winners",
        "champions": "champions and their rosters (needs processed player ids)",
        "mvp-votes": "MVP vote candidates per season (needs processed player ids)",
    }
    parser = argparse.ArgumentParser(prog="python -m bbref.scraping", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=steps, help="; ".join(f"{k}: {v}" for k, v in steps.items()))
    parser.add_argument("--delay", type=float, default=None, help="seconds between requests (HTTP scrapers)")
    parser.add_argument("--workers", type=int, default=6, help="parallel browsers for player-details")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    kwargs = {} if args.delay is None else {"delay": args.delay}

    if args.step == "teams":
        from bbref.scraping.teams import scrape_teams
        scrape_teams(**kwargs)
    elif args.step == "players":
        from bbref.scraping.players import scrape_player_index
        scrape_player_index()
    elif args.step == "player-details":
        from bbref.scraping.players import scrape_player_details
        scrape_player_details(workers=args.workers)
    elif args.step == "seasons":
        from bbref.scraping.seasons import scrape_season_totals
        scrape_season_totals()
    elif args.step == "mvp":
        from bbref.scraping.seasons import scrape_mvp
        scrape_mvp()
    elif args.step == "champions":
        from bbref.scraping.champions import scrape_champions
        scrape_champions(**kwargs)
    elif args.step == "mvp-votes":
        from bbref.scraping.champions import scrape_mvp_votes
        scrape_mvp_votes(**kwargs)


if __name__ == "__main__":
    main()
