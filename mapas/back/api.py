"""API points."""

import datetime as dt
import os

import schemas
import settings
from db import GeoManager, db
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=settings.get("api_prefix", "/api"))

media_base = settings.get("media_base")


@router.get("/task", response_model=schemas.Task)
async def get_any_task(
    session: AsyncSession = Depends(db.get_session),
) -> schemas.Task:
    """
    Get random task from the database.
    """

    geo = await GeoManager.get_geo(session, None)

    if not geo:
        raise HTTPException(status_code=404, detail="No tasks available")

    if geo.mapa.path and media_base:
        geo.mapa.path = os.path.join(media_base, geo.mapa.path)

    return schemas.Task(
        ts=int(dt.datetime.now(dt.timezone.utc).timestamp()),
        id=geo.id,
        text=geo.name,
        mapa=geo.mapa,
    )


@router.post("/answer", response_model=schemas.Result)
async def check_answer(
    answer: schemas.Answer,
    session: AsyncSession = Depends(db.get_session),
) -> schemas.Result:
    """
    Check the Answer.
    Fetch the geo point, calculate distance and score.
    """

    geo = await GeoManager.get_geo(session, answer.task_id)

    if not geo:
        raise HTTPException(status_code=404, detail="Task not found")

    lng0, lat0 = geo.project_lnglat(answer.x, answer.y)
    distance = geo.distance(lng0, lat0)
    x, y = geo.project_xy()

    score = 1 if distance < 200 else 0

    return schemas.Result(
        rc=0,
        score=score,
        distance=distance,
        x=x,
        y=y,
    )
