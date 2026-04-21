import math
from sqlalchemy import Connection
from sqlalchemy.dialects.postgresql import insert
from hockey_analytics.db.schema import teams, seasons, players, games, events
from hockey_analytics.models.nhl_api import GameSummary, PlayByPlayResponse, PlayByPlayEvent

SHOT_EVENTS = {"shot-on-goal", "goal", "missed-shot", "blocked-shot"}


def ensure_team(conn: Connection, team_id: int, abbrev: str, name: str | None = None) -> None:
    """Insert a team if it doesn't already exist."""
    conn.execute(
        insert(teams)
        .values(id=team_id, abbrev=abbrev, name=name or abbrev)
        .on_conflict_do_nothing(index_elements=["id"])
    )


def ensure_season(conn: Connection, season_id: int) -> None:
    """Insert a season if it doesn't already exist."""
    conn.execute(
        insert(seasons)
        .values(id=season_id)
        .on_conflict_do_nothing(index_elements=["id"])
    )


def upsert_game(conn: Connection, game: GameSummary) -> None:
    """Insert or update a game row from a schedule entry."""
    conn.execute(
        insert(games)
        .values(
            id=game.id,
            season_id=game.season,
            game_date=game.game_date,
            game_type=game.game_type,
            home_team_id=game.home_team.id,
            away_team_id=game.away_team.id,
            home_score=game.home_team.score,
            away_score=game.away_team.score,
            game_state=game.game_state,
        )
        .on_conflict_do_update(
            index_elements=["id"],
            set_={
                "home_score": game.home_team.score,
                "away_score": game.away_team.score,
                "game_state": game.game_state,
            },
        )
    )


def _compute_distance_and_angle(x: float, y: float) -> tuple[float, float]:
    """
    Compute shot distance and angle from net.
    NHL rink: net is at x=+/-89, y=0.
    We normalize so the shooting team is always going right (positive x).
    """
    net_x = 89.0
    dx = abs(abs(x) - net_x)
    dy = abs(y)
    distance = math.sqrt(dx**2 + dy**2)
    angle = math.degrees(math.atan2(dy, dx)) if distance > 0 else 0.0
    return round(distance, 2), round(angle, 2)


def _parse_skater_counts(event: PlayByPlayEvent) -> tuple[int | None, int | None]:
    """Extract home/away skater counts from event details if available."""
    if event.details is None:
        return None, None
    home = event.details.get("homeSkaters")
    away = event.details.get("awaySkaters")
    return home, away


def _ensure_players(conn: Connection, pbp: PlayByPlayResponse, client=None) -> None:
    """Seed player rows for any player IDs referenced in play-by-play."""
    player_ids = set()
    for play in pbp.plays:
        pid = play.shooter_id
        if pid:
            player_ids.add(pid)
    for pid in player_ids:
        if client:
            try:
                data = client.get_player(pid)
                conn.execute(
                    insert(players)
                    .values(
                        id=pid,
                        first_name=data.get("firstName", {}).get("default"),
                        last_name=data.get("lastName", {}).get("default"),
                        position=data.get("position"),
                        shoots_catches=data.get("shootsCatches"),
                        birth_date=data.get("birthDate"),
                        birth_country=data.get("birthCountry"),
                    )
                    .on_conflict_do_nothing(index_elements=["id"])
                )
            except Exception:
                conn.execute(
                    insert(players)
                    .values(id=pid)
                    .on_conflict_do_nothing(index_elements=["id"])
                )
        else:
            conn.execute(
                insert(players)
                .values(id=pid)
                .on_conflict_do_nothing(index_elements=["id"])
            )


def ingest_play_by_play(conn: Connection, pbp: PlayByPlayResponse, client=None) -> int:
    """
    Parse and insert all events from a play-by-play response.
    Returns count of events inserted.
    """
    _ensure_players(conn, pbp, client=client)

    rows = []
    for play in pbp.plays:
        distance, angle = None, None

        if play.x_coord is not None:
            distance, angle = _compute_distance_and_angle(
                play.x_coord, play.y_coord or 0.0
            )

        home_skaters, away_skaters = _parse_skater_counts(play)

        rows.append({
            "game_id": pbp.id,
            "event_id": play.event_id,
            "period": play.period,
            "period_time_seconds": play.period_time_seconds,
            "event_type": play.event_type,
            "team_id": play.team_id,
            "player_id": play.shooter_id,
            "shot_type": play.shot_type,
            "x_coord": play.x_coord,
            "y_coord": play.y_coord,
            "zone": play.zone_code,
            "is_goal": play.event_type == "goal",
            "distance": distance,
            "angle": angle,
            "home_skaters": home_skaters,
            "away_skaters": away_skaters,
        })

    if rows:
        conn.execute(
            insert(events)
            .values(rows)
            .on_conflict_do_nothing(constraint="uq_game_event")
        )

    return len(rows)
