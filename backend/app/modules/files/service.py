"""File use cases: resumable uploads, permission-checked downloads, server-side file creation.

Other modules use `FilesService.require_usable_file` before linking a file_id to their records,
and `FilesService.store_bytes` to save server-generated files (e.g. exports).
"""

import time
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import audit, storage
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import StoredFile, UploadSession
from app.modules.files import domain
from app.modules.files.domain import Purpose
from app.modules.files.repository import FilesRepository
from app.modules.identity.domain import Actor


def upload_out(u: UploadSession, chunk_bytes: int) -> dict:
    return {"upload_id": u.id, "received_bytes": u.received_bytes, "total_bytes": u.total_bytes,
            "chunk_bytes": chunk_bytes, "file_id": u.completed_file_id}


def file_out(f: StoredFile) -> dict:
    return {"id": f.id, "filename": f.filename, "content_type": f.content_type,
            "size_bytes": f.size_bytes, "sha256": f.sha256, "created_at": f.created_at}


class FilesService:
    def __init__(self, session: Session, settings: Settings, store: storage.Storage | None = None):
        self.s = session
        self.cfg = settings
        self.store = store or storage.get_storage()
        self.repo = FilesRepository(session)

    # ---- uploads ------------------------------------------------------------------------
    def start_upload(self, actor: Actor, data: dict) -> tuple[dict, bool]:
        """Idempotent on client_id. Returns (body, created)."""
        existing = self.repo.upload_by_client_id(data["client_id"])
        if existing:
            if existing.owner_id != actor.user_id:
                raise Conflict("client_id already used", [{"field": "client_id", "issue": "taken"}])
            return upload_out(existing, self.cfg.upload_chunk_bytes), False
        purpose = Purpose(data["purpose"])
        problems = []
        if p := domain.content_type_problem(purpose, data["content_type"]):
            problems.append({"field": "content_type", "issue": p})
        if p := domain.size_problem(purpose, data["total_bytes"], self.cfg.max_upload_bytes,
                                    self.cfg.recording_max_upload_bytes):
            problems.append({"field": "total_bytes", "issue": p})
        if problems:
            raise ValidationFailed("Upload not accepted", problems)
        up = self.repo.add(UploadSession(
            client_id=data["client_id"], owner_id=actor.user_id,
            filename=domain.safe_filename(data["filename"]),
            content_type=data["content_type"].strip().lower(), total_bytes=data["total_bytes"],
            received_bytes=0, purpose=purpose.value,
        ))
        self.s.commit()
        return upload_out(up, self.cfg.upload_chunk_bytes), True

    def _own_upload_locked(self, actor: Actor, upload_id: uuid.UUID) -> UploadSession:
        up = self.repo.upload_for_update(upload_id)
        if not up or up.owner_id != actor.user_id:
            raise NotFound("Upload not found")
        return up

    def put_chunk(self, actor: Actor, upload_id: uuid.UUID, offset: int, data: bytes) -> dict:
        up = self._own_upload_locked(actor, upload_id)
        if up.completed_file_id:
            raise Conflict("Upload already completed",
                           [{"field": "received_bytes", "issue": str(up.received_bytes)}])
        problem = domain.chunk_problem(offset, up.received_bytes, len(data), up.total_bytes,
                                       self.cfg.upload_chunk_bytes)
        if problem:
            kind, msg = problem
            if kind == "offset":
                raise Conflict(msg, [{"field": "received_bytes", "issue": str(up.received_bytes)}])
            raise ValidationFailed(msg, [{"field": "body", "issue": msg}])
        self.store.put_chunk(str(up.id), offset, data)
        up.received_bytes = offset + len(data)
        self.s.commit()
        return {"received_bytes": up.received_bytes}

    def complete(self, actor: Actor, upload_id: uuid.UUID) -> dict:
        up = self._own_upload_locked(actor, upload_id)
        if up.completed_file_id:
            return {"file_id": up.completed_file_id}
        if up.received_bytes != up.total_bytes:
            raise Conflict("Upload is incomplete",
                           [{"field": "received_bytes", "issue": str(up.received_bytes)}])
        key = f"files/{datetime.now(UTC):%Y/%m}/{uuid.uuid4()}"
        offsets = self.store.staged_offsets(str(up.id))
        sha = self.store.assemble(str(up.id), offsets, key, up.content_type)
        f = self.repo.add(StoredFile(
            storage_key=key, filename=up.filename, content_type=up.content_type,
            size_bytes=up.total_bytes, sha256=sha, owner_id=actor.user_id,
        ))
        up.completed_file_id = f.id
        audit.record(self.s, actor, "file.upload", "file", f.id, purpose=up.purpose,
                     size_bytes=up.total_bytes)
        self.s.commit()
        return {"file_id": f.id}

    def get_upload(self, actor: Actor, upload_id: uuid.UUID) -> dict:
        up = self._own_upload_locked(actor, upload_id)
        self.s.rollback()
        return upload_out(up, self.cfg.upload_chunk_bytes)

    # ---- server-side files ------------------------------------------------------------------
    def store_bytes(self, actor: Actor, filename: str, content_type: str, data: bytes,
                    purpose: Purpose = Purpose.EXPORT) -> StoredFile:
        """Save a server-generated file. Joins the caller's transaction (caller commits)."""
        import hashlib

        key = f"files/{datetime.now(UTC):%Y/%m}/{uuid.uuid4()}"
        self.store.put(key, data, content_type)
        return self.repo.add(StoredFile(
            storage_key=key, filename=domain.safe_filename(filename), content_type=content_type,
            size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), owner_id=actor.user_id,
        ))

    def require_usable_file(self, actor: Actor, file_id: uuid.UUID, purposes: set[Purpose],
                            field: str = "file_id") -> StoredFile:
        """A client may link only a completed file it uploaded itself, with a matching purpose."""
        f = self.repo.file(file_id)
        if not f or f.owner_id != actor.user_id:
            raise ValidationFailed("Unknown file", [{"field": field, "issue": "not found"}])
        purpose = self.repo.purpose_of(file_id)
        if purpose is None or Purpose(purpose) not in purposes:
            allowed = ", ".join(sorted(p.value for p in purposes))
            raise ValidationFailed("File has the wrong purpose",
                                   [{"field": field, "issue": f"must be uploaded as {allowed}"}])
        return f

    # ---- downloads ------------------------------------------------------------------------
    def _readable(self, actor: Actor, file_id: uuid.UUID) -> StoredFile:
        f = self.repo.file(file_id)
        if not f:
            raise NotFound("File not found")
        allowed = domain.may_read_file(
            is_admin=actor.is_admin, is_owner=f.owner_id == actor.user_id,
            linked_to_own_survey=(not actor.is_admin)
            and self.repo.linked_to_surveys_of(file_id, actor.user_id),
            in_assigned_project_documents=(not actor.is_admin)
            and self.repo.in_assigned_project_documents(file_id, actor.user_id),
        )
        if not allowed:
            raise Forbidden("Not allowed to read this file")
        return f

    def get_file(self, actor: Actor, file_id: uuid.UUID) -> dict:
        return file_out(self._readable(actor, file_id))

    def download_url(self, actor: Actor, file_id: uuid.UUID) -> dict:
        f = self._readable(actor, file_id)
        expires = int(time.time()) + self.cfg.file_url_ttl_seconds
        token = f"{expires}.{storage.sign_file_link(self.cfg, str(f.id), expires)}"
        url = f"{self.cfg.public_base_url.rstrip('/')}/v1/files/{f.id}/download?token={token}"
        return {"url": url, "expires_at": datetime.fromtimestamp(expires, UTC)}

    def open_signed(self, file_id: uuid.UUID, token: str) -> StoredFile:
        """Resolve a signed download link (no bearer token: links are used by <audio>/<img>)."""
        try:
            expires_s, sig = token.split(".", 1)
            expires = int(expires_s)
        except ValueError as exc:
            raise Forbidden("Invalid download link") from exc
        if not storage.verify_file_link(self.cfg, str(file_id), expires, sig):
            raise Forbidden("Download link is invalid or expired")
        f = self.repo.file(file_id)
        if not f:
            raise NotFound("File not found")
        return f

    def stream(self, f: StoredFile, start: int, end: int):
        return self.store.iter_range(f.storage_key, start, end)
