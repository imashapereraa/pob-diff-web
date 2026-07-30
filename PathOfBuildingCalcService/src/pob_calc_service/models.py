from typing import Any, Literal

from pydantic import BaseModel, Field

from .errors import ErrorPayload


class CalculationRequest(BaseModel):
    build_url: str = Field(alias="buildUrl", min_length=1, max_length=2_048)
    physical_hit_damage: float | None = Field(default=None, alias="physicalHitDamage", ge=0)


class SkillResult(BaseModel):
    socket_group_index: int = Field(alias="socketGroupIndex", ge=1)
    label: str | None = None
    skill_name: str | None = Field(default=None, alias="skillName")
    skill_part: str | None = Field(default=None, alias="skillPart")
    player: dict[str, Any]
    minion: dict[str, Any] | None = None
    warnings: list[dict[str, str]] = Field(default_factory=list)


class CalculationResponse(BaseModel):
    schema_version: str = Field(alias="schemaVersion")
    calculation_status: Literal["partial"] = Field(alias="calculationStatus")
    game_data_version: str = Field(alias="gameDataVersion", min_length=1)
    request_id: str = Field(alias="requestId")
    skills: list[SkillResult]
    warnings: list[dict[str, str]] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    error: ErrorPayload