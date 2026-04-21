from sqlalchemy import (
    MetaData, Table, Column,
    Integer, BigInteger, String, Float, Boolean,
    Date, DateTime, SmallInteger,
    ForeignKey, UniqueConstraint,
)

metadata = MetaData()

teams = Table("teams", metadata,
    Column("id", Integer, primary_key=True),          # NHL team ID
    Column("abbrev", String(3), nullable=False),
    Column("name", String(100), nullable=False),
    Column("franchise_id", Integer),
)

seasons = Table("seasons", metadata,
    Column("id", Integer, primary_key=True),           # e.g. 20232024
    Column("start_date", Date),
    Column("end_date", Date),
)

games = Table("games", metadata,
    Column("id", BigInteger, primary_key=True),        # NHL game ID
    Column("season_id", Integer, ForeignKey("seasons.id"), nullable=False),
    Column("game_date", Date, nullable=False),
    Column("game_type", SmallInteger, nullable=False), # 2=regular, 3=playoffs
    Column("home_team_id", Integer, ForeignKey("teams.id"), nullable=False),
    Column("away_team_id", Integer, ForeignKey("teams.id"), nullable=False),
    Column("home_score", SmallInteger),
    Column("away_score", SmallInteger),
    Column("game_state", String(10)),                  # OFF, LIVE, FUT etc.
    Column("venue", String(100)),
)

players = Table("players", metadata,
    Column("id", Integer, primary_key=True),           # NHL player ID
    Column("first_name", String(100)),
    Column("last_name", String(100)),
    Column("position", String(2)),                     # C, L, R, D, G
    Column("shoots_catches", String(1)),               # L or R
    Column("birth_date", Date),
    Column("birth_country", String(3)),
)

# Per-player per-game box score stats
skater_game_stats = Table("skater_game_stats", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("game_id", BigInteger, ForeignKey("games.id"), nullable=False),
    Column("player_id", Integer, ForeignKey("players.id"), nullable=False),
    Column("team_id", Integer, ForeignKey("teams.id"), nullable=False),
    Column("toi_seconds", Integer),                    # time on ice in seconds
    Column("goals", SmallInteger, default=0),
    Column("assists", SmallInteger, default=0),
    Column("shots", SmallInteger, default=0),
    Column("hits", SmallInteger, default=0),
    Column("blocked_shots", SmallInteger, default=0),
    Column("penalty_minutes", SmallInteger, default=0),
    Column("plus_minus", SmallInteger, default=0),
    UniqueConstraint("game_id", "player_id", name="uq_skater_game"),
)

# Every tracked event from play-by-play — this is the analytics foundation
events = Table("events", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("game_id", BigInteger, ForeignKey("games.id"), nullable=False),
    Column("event_id", Integer, nullable=False),       # sequence within game
    Column("period", SmallInteger, nullable=False),
    Column("period_time_seconds", Integer, nullable=False),
    Column("event_type", String(50), nullable=False),  # SHOT, GOAL, HIT etc.
    Column("team_id", Integer, ForeignKey("teams.id")),
    Column("player_id", Integer, ForeignKey("players.id")),
    # Shot-specific fields — null for non-shot events
    Column("shot_type", String(50)),
    Column("x_coord", Float),                          # rink coords (-100 to 100)
    Column("y_coord", Float),
    Column("zone", String(5)),                         # OFF, DEF, NEU
    Column("is_goal", Boolean, default=False),
    Column("distance", Float),                         # computed from coords
    Column("angle", Float),                            # computed from coords
    # Game state at time of event
    Column("home_skaters", SmallInteger),
    Column("away_skaters", SmallInteger),
    UniqueConstraint("game_id", "event_id", name="uq_game_event"),
)