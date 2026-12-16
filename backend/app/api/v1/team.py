import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.team import schemas as s
from app.modules.team.service import TeamService

router = APIRouter(tags=["team"])
FromDate = Annotated[date | None, Query(alias="from")]
ToDate = Annotated[date | None, Query(alias="to")]


@router.get("/team/performance", response_model=s.PerformanceOut, response_model_by_alias=True)
def performance(actor: ActorDep, session: SessionDep, settings: SettingsDep,
                date_from: FromDate = None,
                date_to: ToDate = None,
                project_id: uuid.UUID | None = None):
    return TeamService(session, settings).performance(actor, date_from, date_to, project_id)


@router.get("/attendance", response_model=s.AttendanceOut, response_model_by_alias=True)
def attendance(actor: ActorDep, session: SessionDep, settings: SettingsDep,
               date_from: FromDate = None,
               date_to: ToDate = None,
               surveyor_id: uuid.UUID | None = None):
    return TeamService(session, settings).attendance(actor, date_from, date_to, surveyor_id)


@router.post("/attendance/export", response_model=s.ExportOut)
def export_attendance(body: s.AttendanceExportRequest, actor: ActorDep, session: SessionDep,
                      settings: SettingsDep):
    """Builds the file synchronously and stores it; download via GET /v1/files/{file_id}/url."""
    return TeamService(session, settings).export_attendance(actor, body.date_from, body.date_to,
                                                            body.surveyor_id, body.format)
