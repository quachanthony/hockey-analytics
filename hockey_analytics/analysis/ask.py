"""
Natural-language hockey analytics powered by Claude.

Usage:
    from hockey_analytics.analysis import ask

    df = ask("Who are the top 10 goal scorers since 2010?")
    df = ask("Compare Landeskog's plus/minus to other captains")
"""
import os
import textwrap

import anthropic
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import text

from hockey_analytics.db.connection import engine

load_dotenv()

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


DB_SCHEMA = textwrap.dedent("""\
    -- NHL teams
    teams (
        id          INTEGER PRIMARY KEY,  -- NHL team ID
        abbrev      VARCHAR(3),           -- e.g. COL, BOS
        name        VARCHAR(100),         -- full name
        franchise_id INTEGER
    )

    -- Seasons
    seasons (
        id          INTEGER PRIMARY KEY,  -- e.g. 20232024
        start_date  DATE,
        end_date    DATE
    )

    -- Games
    games (
        id            BIGINT PRIMARY KEY, -- NHL game ID
        season_id     INTEGER REFERENCES seasons(id),
        game_date     DATE,
        game_type     SMALLINT,           -- 2 = regular season, 3 = playoffs
        home_team_id  INTEGER REFERENCES teams(id),
        away_team_id  INTEGER REFERENCES teams(id),
        home_score    SMALLINT,
        away_score    SMALLINT,
        game_state    VARCHAR(10),        -- OFF = final
        venue         VARCHAR(100)
    )

    -- Players
    players (
        id              INTEGER PRIMARY KEY, -- NHL player ID
        first_name      VARCHAR(100),
        last_name       VARCHAR(100),
        position        VARCHAR(2),          -- C, L, R, D, G
        shoots_catches  VARCHAR(1),          -- L or R
        birth_date      DATE,
        birth_country   VARCHAR(3)
    )

    -- Per-player per-game box score stats
    skater_game_stats (
        id              SERIAL PRIMARY KEY,
        game_id         BIGINT REFERENCES games(id),
        player_id       INTEGER REFERENCES players(id),
        team_id         INTEGER REFERENCES teams(id),
        toi_seconds     INTEGER,          -- time on ice
        goals           SMALLINT,
        assists         SMALLINT,
        shots           SMALLINT,
        hits            SMALLINT,
        blocked_shots   SMALLINT,
        penalty_minutes SMALLINT,
        plus_minus      SMALLINT,
        UNIQUE(game_id, player_id)
    )

    -- Play-by-play events (shot-level analytics foundation)
    events (
        id                  SERIAL PRIMARY KEY,
        game_id             BIGINT REFERENCES games(id),
        event_id            INTEGER,          -- sequence within game
        period              SMALLINT,
        period_time_seconds INTEGER,
        event_type          VARCHAR(50),      -- shot-on-goal, goal, missed-shot, blocked-shot, hit, etc.
        team_id             INTEGER REFERENCES teams(id),
        player_id           INTEGER REFERENCES players(id),
        shot_type           VARCHAR(50),      -- wrist, slap, snap, backhand, tip-in, etc.
        x_coord             FLOAT,            -- rink coordinates
        y_coord             FLOAT,
        zone                VARCHAR(5),       -- OFF, DEF, NEU
        is_goal             BOOLEAN,
        distance            FLOAT,            -- distance to net
        angle               FLOAT,            -- angle to net
        home_skaters        SMALLINT,
        away_skaters        SMALLINT,
        UNIQUE(game_id, event_id)
    )
""")

SYSTEM_PROMPT = textwrap.dedent("""\
    You are a hockey analytics SQL assistant. You translate natural-language
    questions about NHL hockey into PostgreSQL queries.

    DATABASE SCHEMA:
    {schema}

    RULES:
    - Return ONLY the SQL query, no explanation, no markdown fences.
    - Use READ-ONLY queries (SELECT only). Never INSERT, UPDATE, DELETE, DROP, etc.
    - Always use explicit JOINs rather than implicit joins.
    - When asked about a player by name, use ILIKE for case-insensitive matching.
    - For "current season" use season_id = 20252026.
    - game_type = 2 is regular season, game_type = 3 is playoffs.
    - Only include completed games: game_state = 'OFF'.
    - Shots and goals are in the events table. Box score stats are in skater_game_stats.
    - When computing shooting percentage, use events table: goals / shots-on-goal.
    - For team win/loss, compare home_score vs away_score in the games table.
    - Keep queries efficient — use appropriate WHERE clauses and LIMIT when sensible.
    - Default to regular season (game_type = 2) unless playoffs are mentioned.
""").format(schema=DB_SCHEMA)


def ask_sql(question: str) -> str:
    """Send a natural-language question to Claude and get back raw SQL."""
    client = _get_client()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": question}],
    )
    return response.content[0].text.strip()


def ask(question: str, verbose: bool = False) -> pd.DataFrame:
    """Ask a hockey question in plain English, get back a DataFrame.

    Args:
        question: Natural-language hockey analytics question.
        verbose: If True, print the generated SQL before executing.

    Returns:
        pandas DataFrame with the query results.
    """
    sql = ask_sql(question)

    if verbose:
        print(f"Generated SQL:\n{sql}\n")

    # Safety check — only allow SELECT statements
    stripped = sql.lstrip().upper()
    if not stripped.startswith("SELECT") and not stripped.startswith("WITH"):
        raise ValueError(f"Refusing to execute non-SELECT query:\n{sql}")

    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)

    return df
