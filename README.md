# Hockey Analytics

NHL analytics pipeline and natural-language query tool. Ingests game schedules, box scores, and play-by-play data from the NHL API, then lets you ask questions in plain English powered by Claude.

## Setup

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL (or use the included Docker Compose)

### Database

```bash
docker compose up -d
```

### Install dependencies

```bash
uv sync
```

### Environment

Copy `.env.example` and fill in your keys:

```bash
cp .env.example .env
```

Required variables:
- `DATABASE_URL` — PostgreSQL connection string
- `ANTHROPIC_API_KEY` — for the natural-language query tool

### Run migrations

```bash
uv run alembic upgrade head
```

## Data ingestion

```bash
# Ingest all seasons for a single team
uv run scripts/ingest_all_seasons.py --team COL --start 19961997 --end 20252026

# Ingest all NHL teams (excludes COL)
uv run scripts/ingest_all_teams.py

# Resume if interrupted
uv run scripts/ingest_all_teams.py --resume-from MTL
```

## Analysis

Launch the exploration notebook:

```bash
uv run jupyter notebook notebooks/exploration.ipynb
```

Or use the `ask()` function directly:

```python
from hockey_analytics.analysis import ask

df = ask("Who are the top 10 goal scorers since 2010?")
df = ask("Compare Landeskog's plus/minus to other captains", verbose=True)
```

## Project structure

```
hockey_analytics/
  analysis/     # Natural-language query tool (ask → Claude → SQL → DataFrame)
  db/           # Database connection and schema
  ingest/       # NHL API client and data ingestion
  models/       # Pydantic models for API responses
scripts/        # CLI entry points for ingestion
notebooks/      # Jupyter notebooks for exploration
alembic/        # Database migrations
```
