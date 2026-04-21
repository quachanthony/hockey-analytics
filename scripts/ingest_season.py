"""
Entry point: ingest a full season of games for a team.

Usage:
    uv run scripts/ingest_season.py --team COL --season 20232024
"""
import argparse
from hockey_analytics.db.connection import get_conn
from hockey_analytics.ingest.client import NHLClient
from hockey_analytics.ingest.games import upsert_game, ingest_play_by_play, ensure_team, ensure_season


def main(team: str, season: int):
    with NHLClient() as client:
        print(f"Fetching {team} schedule for {season}...")
        schedule = client.get_season_schedule(team, season)

        # Only process completed games — no point fetching PBP for future games
        completed = [g for g in schedule.games if g.game_state == "OFF"]
        print(f"Found {len(completed)} completed games")

        with get_conn() as conn:
            # Seed season and all teams referenced in the schedule
            ensure_season(conn, season)
            seen_teams = set()
            for g in schedule.games:
                for t in (g.home_team, g.away_team):
                    if t.id not in seen_teams:
                        ensure_team(conn, t.id, t.abbrev, t.name)
                        seen_teams.add(t.id)
            conn.commit()

            for i, game in enumerate(completed, 1):
                print(f"[{i}/{len(completed)}] Game {game.id} — {game.game_date}", end=" ")
                try:
                    upsert_game(conn, game)
                    pbp = client.get_play_by_play(game.id)
                    event_count = ingest_play_by_play(conn, pbp, client=client)
                    conn.commit()
                    print(f"→ {event_count} events")
                except Exception as e:
                    print(f"→ ERROR: {e}")
                    conn.rollback()

    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--team", default="COL")
    parser.add_argument("--season", type=int, default=20232024)
    args = parser.parse_args()
    main(args.team, args.season)
