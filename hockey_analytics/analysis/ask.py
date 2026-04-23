"""
Hockey analytics query helpers.

Usage:
    from hockey_analytics.analysis import query

    df = query("SELECT * FROM teams ORDER BY abbrev")
    df = query("SELECT count(*) FROM games")
"""
import pandas as pd
from sqlalchemy import text

from hockey_analytics.db.connection import engine


def query(sql: str) -> pd.DataFrame:
    """Run a read-only SQL query and return a DataFrame.

    Args:
        sql: A PostgreSQL SELECT query.

    Returns:
        pandas DataFrame with the query results.
    """
    stripped = sql.lstrip().upper()
    if not stripped.startswith("SELECT") and not stripped.startswith("WITH"):
        raise ValueError(f"Refusing to execute non-SELECT query:\n{sql}")

    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)
