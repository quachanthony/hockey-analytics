"""
Ingest multiple seasons of COL games.

Usage:
    uv run scripts/ingest_all_seasons.py --team COL --start 19961997 --end 20252026
"""
import argparse
import sys
from hockey_analytics.db.connection import get_conn
from hockey_analytics.ingest.client import NHLClient
from hockey_analytics.ingest.games import upsert_game, ingest_play_by_play, ensure_team, ensure_season


def season_range(start: int, end: int) -> list[int]:
    """Generate NHL season IDs: 19961997, 19971998, ..., 20252026."""
    seasons = []
    first_year = start // 10000
    last_year = end // 10000
    for y in range(first_year, last_year + 1):
        seasons.append(y * 10000 + y + 1)
    return seasons


def main(team: str, start: int, end: int):
    seasons = season_range(start, end)
    print(f"Ingesting {len(seasons)} seasons for {team}: {seasons[0]} → {seasons[-1]}")

    with NHLClient() as client:
        for season in seasons:
            print(f"\n{'='*60}")
            print(f"Season {season}")
            print(f"{'='*60}")

            try:
                schedule = client.get_season_schedule(team, season)
            except Exception as e:
                print(f"  SKIP — failed to fetch schedule: {e}")
                continue

            completed = [g for g in schedule.games if g.game_state == "OFF"]
            print(f"  {len(completed)} completed games")

            if not completed:
                continue

            with get_conn() as conn:
                # Seed season and teams first, then commit so rollbacks
                # on individual games don't lose this setup
                ensure_season(conn, season)
                seen_teams = set()
                for g in schedule.games:
                    for t in (g.home_team, g.away_team):
                        if t.id not in seen_teams:
                            ensure_team(conn, t.id, t.abbrev, t.name)
                            seen_teams.add(t.id)
                conn.commit()

                for i, game in enumerate(completed, 1):
                    print(f"  [{i}/{len(completed)}] Game {game.id} — {game.game_date}", end=" ")
                    try:
                        upsert_game(conn, game)
                        pbp = client.get_play_by_play(game.id)
                        event_count = ingest_play_by_play(conn, pbp, client=client)
                        conn.commit()
                        print(f"→ {event_count} events")
                    except Exception as e:
                        print(f"→ ERROR: {e}")
                        conn.rollback()
                        continue

            print(f"  Season {season} complete.")

    print("\nAll done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--team", default="COL")
    parser.add_argument("--start", type=int, default=19961997)
    parser.add_argument("--end", type=int, default=20252026)
    args = parser.parse_args()
    main(args.team, args.start, args.end)
