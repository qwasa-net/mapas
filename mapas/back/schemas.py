"""pydantic schemas."""

from typing import Any

from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    """Base schema configuration."""

    model_config = ConfigDict(from_attributes=True)


class Mapa(BaseSchema):
    """pydantic schema for DB Map model."""

    id: int
    path: str
    projection: int | None = None
    w: int | None = None
    h: int | None = None


class Geo(BaseSchema):
    """pydantic schema for DB Geo model."""

    id: int | None = None
    name: str
    lat: float
    lng: float
    poly: str | None = None
    extra: dict[str, Any] | None = None


class Task(BaseSchema):
    """pydantic schema for API Task."""

    id: int
    ts: int
    text: str
    mapa: Mapa


class Answer(BaseModel):
    """pydantic schema for API Answer (Input)."""

    x: float
    y: float
    task_id: int


class Result(BaseModel):
    """pydantic schema for API Result (Output)."""

    x: float
    y: float
    distance: float
    score: int | None = None
    rc: int
