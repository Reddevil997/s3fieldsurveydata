import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.locations import schemas as s
from app.modules.locations.service import LocationService

router = APIRouter(tags=["locations"])


@router.post("/workdays/check-in", response_model=s.WorkDayOut, status_code=status.HTTP_201_CREATED)
def check_in(body: s.CheckInRequest, response: Response, actor: ActorDep, session: SessionDep,
             settings: SettingsDep):
    out, created = LocationService(session, settings).check_in(
        actor, body.client_id, body.at, body.location.model_dump())
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.post("/workdays/check-out", response_model=s.WorkDayOut, status_code=status.HTTP_201_CREATED)
def check_out(body: s.CheckOutRequest, response: Response, actor: ActorDep, session: SessionDep,
              settings: SettingsDep):
    out, created = LocationService(session, settings).check_out(
        actor, body.client_id, body.at, body.location.model_dump() if body.location else None)
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.get("/workdays/current", response_model=s.WorkDayOut)
def current_work_day(actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return LocationService(session, settings).current(actor)


@router.post("/locations/batch", response_model=s.LocationBatchResponse)
def record_points(body: s.LocationBatchRequest, actor: ActorDep, session: SessionDep,
                  settings: SettingsDep):
    return LocationService(session, settings).record_batch(
        actor, [p.model_dump() for p in body.points])


@router.get("/locations/live", response_model=list[s.LivePosition])
def live_positions(actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return LocationService(session, settings).live(actor)


@router.get("/locations/history", response_model=s.HistoryResponse)
def location_history(actor: ActorDep, session: SessionDep, settings: SettingsDep,
                     day: Annotated[date, Query(alias="date")], surveyor_id: uuid.UUID | None = None):
    return LocationService(session, settings).history(actor, surveyor_id, day)


@router.get("/locations/coverage", response_model=s.FeatureCollection)
def coverage(actor: ActorDep, session: SessionDep, settings: SettingsDep,
             project_id: uuid.UUID | None = None, surveyor_id: uuid.UUID | None = None,
             date_from: Annotated[date | None, Query(alias="from")] = None,
             date_to: Annotated[date | None, Query(alias="to")] = None):
    return LocationService(session, settings).coverage(actor, project_id, surveyor_id, date_from, date_to)
