import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.recordings import schemas as s
from app.modules.recordings.service import RecordingsService

router = APIRouter(tags=["recordings"])


@router.post("/surveys/{survey_id}/recordings", response_model=s.RecordingOut,
             status_code=status.HTTP_201_CREATED)
def add_recording(survey_id: uuid.UUID, body: s.AddRecordingRequest, response: Response,
                  actor: ActorDep, session: SessionDep, settings: SettingsDep):
    out, created = RecordingsService(session, settings).add_recording(actor, survey_id, body.model_dump())
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.get("/surveys/{survey_id}/recordings", response_model=list[s.RecordingOut])
def list_recordings(survey_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return RecordingsService(session, settings).list_recordings(actor, survey_id)


@router.get("/transcripts/{transcript_id}", response_model=s.TranscriptOut)
def get_transcript(transcript_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return RecordingsService(session, settings).get_transcript(actor, transcript_id)


@router.post("/transcripts/{transcript_id}/retry", response_model=s.TranscriptOut)
def retry_transcript(transcript_id: uuid.UUID, actor: ActorDep, session: SessionDep,
                     settings: SettingsDep):
    return RecordingsService(session, settings).retry(actor, transcript_id)
