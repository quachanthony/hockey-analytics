from pydantic import BaseModel, Field
from typing import Optional
from datetime import date


class TeamSummary(BaseModel):
    id: int
    abbrev: str
    name: Optional[str] = None  # not always present in schedule responses
    score: Optional[int] = None


class GameSummary(BaseModel):
    id: int = Field(alias="id")
    season: int
    game_type: int = Field(alias="gameType")
    game_date: date = Field(alias="gameDate")
    game_state: str = Field(alias="gameState")
    home_team: TeamSummary = Field(alias="homeTeam")
    away_team: TeamSummary = Field(alias="awayTeam")
    venue: Optional[dict | str] = None

    model_config = {"populate_by_name": True}

    @property
    def venue_name(self) -> Optional[str]:
        if isinstance(self.venue, dict):
            return self.venue.get("default")
        return self.venue


class SeasonSchedule(BaseModel):
    games: list[GameSummary]


# --- Play by play models ---

class PeriodDescriptor(BaseModel):
    number: int
    period_type: str = Field(alias="periodType")

    model_config = {"populate_by_name": True}


class PlayByPlayEvent(BaseModel):
    event_id: int = Field(alias="eventId")
    period_descriptor: PeriodDescriptor = Field(alias="periodDescriptor")
    time_in_period: str = Field(alias="timeInPeriod")   # "MM:SS"
    event_type: str = Field(alias="typeDescKey")
    details: Optional[dict] = None

    model_config = {"populate_by_name": True}

    @property
    def period(self) -> int:
        return self.period_descriptor.number

    @property
    def period_time_seconds(self) -> int:
        parts = self.time_in_period.split(":")
        return int(parts[0]) * 60 + int(parts[1])

    @property
    def team_id(self) -> Optional[int]:
        if self.details:
            return self.details.get("eventOwnerTeamId")
        return None

    @property
    def shooter_id(self) -> Optional[int]:
        if not self.details:
            return None
        return (
            self.details.get("shootingPlayerId")
            or self.details.get("scoringPlayerId")
        )

    @property
    def x_coord(self) -> Optional[float]:
        return self.details.get("xCoord") if self.details else None

    @property
    def y_coord(self) -> Optional[float]:
        return self.details.get("yCoord") if self.details else None

    @property
    def zone_code(self) -> Optional[str]:
        return self.details.get("zoneCode") if self.details else None

    @property
    def shot_type(self) -> Optional[str]:
        return self.details.get("shotType") if self.details else None


class PlayByPlayResponse(BaseModel):
    id: int
    season: int
    game_type: int = Field(alias="gameType")
    home_team: TeamSummary = Field(alias="homeTeam")
    away_team: TeamSummary = Field(alias="awayTeam")
    plays: list[PlayByPlayEvent]

    model_config = {"populate_by_name": True}
