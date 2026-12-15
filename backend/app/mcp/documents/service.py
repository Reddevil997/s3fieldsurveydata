"""Read a stored document as text for Claude. Read-only; permission checked by FilesService."""

import uuid

from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import Settings
from app.core.errors import NotFound
from app.mcp.documents import domain
from app.mcp.documents.repository import DocumentFilesRepository
from app.modules.files.service import FilesService
from app.modules.identity.domain import Actor

MAX_CHARS = 50_000


class DocumentTextService:
    def __init__(self, session: Session, settings: Settings, store: storage.Storage | None = None):
        self.s = session
        self.cfg = settings
        self.store = store or storage.get_storage()

    def read_text(self, actor: Actor, file_id: uuid.UUID, offset: int = 0, max_chars: int = 20_000) -> dict:
        meta = FilesService(self.s, self.cfg, self.store).get_file(actor, file_id)  # raises Forbidden/NotFound
        key = DocumentFilesRepository(self.s).storage_key(file_id)
        if key is None:
            raise NotFound("File not found")
        result = domain.extract_text(self.store.read(key), meta["filename"], meta["content_type"])
        out = {"file": meta, "supported": result.supported, "note": result.note}
        return out | domain.window(result.text, offset, max(1, min(max_chars, MAX_CHARS)))
