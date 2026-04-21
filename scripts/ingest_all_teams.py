"""
Ingest all seasons for every NHL team (excluding COL, already ingested).

Iterates through each team and each season from 19951996 → 20252026,
fetching schedules and play-by-play data. Teams that didn't exist in
early seasons will be skipped gracefully via the API error handler.

Usage:
    uv run scripts/ingest_all_teams.py
    uv run scripts/ingest_all_teams.py --start 20202021 --end 20252026
    uv run scripts/ingest_all_teams.py --resume-from MTL
"""
import argparse
import sys
from hockey_analytics.db.connection import get_conn
from hockey_analytics.ingest.client import NHLClient
from hockey_analytics.ingest.games import upsert_game, ingest_play_by_play, ensure_team, ensure_season


# All current NHL team abbreviations, excluding COL (already ingested).
# Teams that didn't exist in earlier seasons (e.g. VGK before 2017, SEA
# before 2021) will simply return empty/error responses from the API and
# get skipped.
ALL_TEAMS = [
    # Original / long-standing franchises first
    "ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI",
    "DAL", "DET", "EDM", "FLA", "LAK", "MIN", "MTL",
    "NJD", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT",
    "SJS", "STL", "TBL", "TOR", "UTA", "VAN", "WPG", "WSH",
    # Expansion teams last
    "VGK",  # entered 2017-2018
    "SEA",  # entered 2021-2022
]


def season_range(start: int, end: int) -> list[int]:
    """Generate NHL season IDs: 19951996, 19961997, ..., 20252026."""
    seasons = []
    first_year = start // 10000
    last_year = end // 10000
    for y in range(first_year, last_year + 1):
        seasons.append(y * 10000 + y + 1)
    return seasons


def ingest_team(client: NHLClient, team: str, seasons: list[int]):
    """Ingest all seasons for a single team."""
    for season in seasons:
        print(f"\n  Season {season}")

        try:
            schedule = client.get_season_schedule(team, season)
        except Exception as e:
            print(f"    SKIP — failed to fetch schedule: {e}")
            continue

        completed = [g for g in schedule.games if g.game_state == "OFF"]
        print(f"    {len(completed)} completed games")

        if not completed:
            continue

        with get_conn() as conn:
            ensure_season(conn, season)
            seen_teams = set()
            for g in schedule.games:
                for t in (g.home_team, g.away_team):
                    if t.id not in seen_teams:
                        ensure_team(conn, t.id, t.abbrev, t.name)
                        seen_teams.add(t.id)
            conn.commit()

            for i, game in enumerate(completed, 1):
                print(f"    [{i}/{len(completed)}] Game {game.id} — {game.game_date}", end=" ")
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

        print(f"    Season {season} complete.")


def main(start: int, end: int, resume_from: str | None = None):
    seasons = season_range(start, end)
    teams = ALL_TEAMS

    if resume_from:
        resume_from = resume_from.upper()
        if resume_from not in teams:
            print(f"Unknown team abbreviation: {resume_from}")
            sys.exit(1)
        idx = teams.index(resume_from)
        teams = teams[idx:]
        print(f"Resuming from {resume_from} ({len(teams)} teams remaining)")

    print(f"Ingesting {len(seasons)} seasons for {len(teams)} teams")
    print(f"Seasons: {seasons[0]} → {seasons[-1]}")
    print(f"Teams: {', '.join(teams)}")

    with NHLClient() as client:
        for team_idx, team in enumerate(teams, 1):
            print(f"\n{'='*60}")
            print(f"[{team_idx}/{len(teams)}] Team: {team}")
            print(f"{'='*60}")

            ingest_team(client, team, seasons)

            print(f"\nTeam {team} complete.")

    print("\nAll teams ingested.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=19951996)
    parser.add_argument("--end", type=int, default=20252026)
    parser.add_argument(
        "--resume-from",
        type=str,
        default=None,
        help="Team abbreviation to resume from (e.g. MTL) if a previous run was interrupted",
    )
    args = parser.parse_args()
    main(args.start, args.end, args.resume_from)
