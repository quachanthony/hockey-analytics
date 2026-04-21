import httpx
import time
from hockey_analytics.models.nhl_api import SeasonSchedule, PlayByPlayResponse

BASE_URL = "https://api-web.nhle.com/v1"

# Be a good citizen — don't hammer the API
REQUEST_DELAY = 0.5  # seconds between requests


class NHLClient:
    def __init__(self):
        self.client = httpx.Client(
            base_url=BASE_URL,
            timeout=30.0,
            headers={"User-Agent": "hockey-analytics-pipeline/0.1"},
        )

    def _get(self, path: str) -> dict:
        response = self.client.get(path)
        response.raise_for_status()
        time.sleep(REQUEST_DELAY)
        return response.json()

    def get_season_schedule(self, team: str, season: int) -> SeasonSchedule:
        """
        Fetch full season schedule for a team.
        team: NHL team abbreviation e.g. "COL"
        season: e.g. 20232024
        """
        data = self._get(f"/club-schedule-season/{team}/{season}")
        return SeasonSchedule.model_validate(data)

    def get_play_by_play(self, game_id: int) -> PlayByPlayResponse:
        """Fetch full play-by-play for a single game."""
        data = self._get(f"/gamecenter/{game_id}/play-by-play")
        return PlayByPlayResponse.model_validate(data)

    def get_player(self, player_id: int) -> dict:
        """Fetch player landing page data."""
        return self._get(f"/player/{player_id}/landing")

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
