import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_size=5,
    echo=False,  # Set True to log all SQL — useful for debugging
)

def get_conn():
    """Context manager for a single connection. Use for ingestion scripts."""
    return engine.connect()
