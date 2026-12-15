from fastapi import APIRouter

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.exports.schemas import ExportRequest, ExportResponse
from app.modules.exports.service import ExportService

router = APIRouter(tags=["exports"])


@router.post("/exports", response_model=ExportResponse)
def create_export(body: ExportRequest, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    """Builds the export synchronously and stores it; download via GET /v1/files/{file_id}/url."""
    return ExportService(session, settings).build(actor, body.project_id, body.date_from, body.date_to,
                                                  body.format)
