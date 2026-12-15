import uuid

from sqlalchemy.orm import Session

from app.models.recordings import StoredFile


class DocumentFilesRepository:
    def __init__(self, session: Session):
        self.s = session

    def storage_key(self, file_id: uuid.UUID) -> str | None:
        f = self.s.get(StoredFile, file_id)
        return f.storage_key if f else None
