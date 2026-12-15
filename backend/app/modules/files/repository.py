import uuid

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import (
    Attachment,
    Document,
    InsightEntry,
    ProjectAssignment,
    Recording,
    StoredFile,
    Survey,
    UploadSession,
)


class FilesRepository:
    def __init__(self, session: Session):
        self.s = session

    def upload_by_client_id(self, client_id: uuid.UUID) -> UploadSession | None:
        return self.s.scalar(select(UploadSession).where(UploadSession.client_id == client_id))

    def upload_for_update(self, upload_id: uuid.UUID) -> UploadSession | None:
        return self.s.scalar(select(UploadSession).where(UploadSession.id == upload_id).with_for_update())

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def file(self, file_id: uuid.UUID) -> StoredFile | None:
        return self.s.get(StoredFile, file_id)

    def purpose_of(self, file_id: uuid.UUID) -> str | None:
        return self.s.scalar(select(UploadSession.purpose).where(UploadSession.completed_file_id == file_id))

    def linked_to_surveys_of(self, file_id: uuid.UUID, surveyor_id: uuid.UUID) -> bool:
        own = (Survey.surveyor_id == surveyor_id) & (Survey.deleted.is_(False))
        via_attachment = exists().where(
            Attachment.file_id == file_id, Attachment.entry_id == InsightEntry.id,
            InsightEntry.survey_id == Survey.id, own)
        via_voice = exists().where(
            InsightEntry.audio_file_id == file_id, InsightEntry.survey_id == Survey.id, own)
        via_recording = exists().where(
            Recording.file_id == file_id, Recording.survey_id == Survey.id, own)
        return bool(self.s.scalar(select(via_attachment | via_voice | via_recording)))

    def in_assigned_project_documents(self, file_id: uuid.UUID, surveyor_id: uuid.UUID) -> bool:
        q = exists().where(
            Document.file_id == file_id, ProjectAssignment.project_id == Document.project_id,
            ProjectAssignment.surveyor_id == surveyor_id, ProjectAssignment.active.is_(True))
        return bool(self.s.scalar(select(q)))
