"""Field Insights use cases. Each public method is one transaction."""

import uuid

from sqlalchemy.orm import Session

from app.core import audit, storage
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import Attachment, InsightEntry, InsightRevision, Survey
from app.modules.files import receipts
from app.modules.files.domain import Purpose
from app.modules.files.service import FilesService
from app.modules.identity.domain import Action, Actor
from app.modules.insights import domain
from app.modules.insights.repository import InsightsRepository
from app.modules.recordings.service import RecordingsService


def _author(u) -> dict:
    return {"id": u.id, "full_name": u.full_name, "role": u.role.value} if u else None


def attachment_out(a: Attachment, f) -> dict:
    return {"id": a.id, "client_id": a.client_id, "entry_id": a.entry_id, "file_id": a.file_id,
            "filename": f.filename, "content_type": f.content_type, "size_bytes": f.size_bytes,
            "caption": a.caption, "created_at": a.created_at}


class InsightsService:
    def __init__(self, session: Session, settings: Settings, store: storage.Storage | None = None):
        self.s = session
        self.cfg = settings
        self._store = store
        self.repo = InsightsRepository(session)

    # ---- helpers ----------------------------------------------------------------------------
    def _is_admin(self, actor: Actor) -> bool:
        return actor.can(Action.VIEW_ALL_SURVEYS)

    def _viewable_survey(self, actor: Actor, survey_id: uuid.UUID) -> Survey:
        sv = self.repo.survey(survey_id)
        if not sv or not domain.may_view(is_admin=self._is_admin(actor),
                                         is_survey_owner=sv.surveyor_id == actor.user_id):
            raise NotFound("Survey not found")
        return sv

    def _viewable_entry(self, actor: Actor, entry_id: uuid.UUID, lock: bool = False) -> InsightEntry:
        e = self.repo.entry(entry_id, lock=lock)
        if not e:
            raise NotFound("Insight entry not found")
        self._viewable_survey(actor, e.survey_id)
        return e

    def _render(self, entries: list[InsightEntry]) -> list[dict]:
        ids = [e.id for e in entries]
        atts: dict[uuid.UUID, list[dict]] = {i: [] for i in ids}
        for a, f in self.repo.attachments_of(ids):
            atts[a.entry_id].append(attachment_out(a, f))
        users = self.repo.users({e.author_id for e in entries})
        voice = RecordingsService(self.s, self.cfg, self._store).voice_transcripts(
            [e.id for e in entries if e.kind == "voice"])
        out = []
        for e in entries:
            t = voice.get(e.id)
            out.append({
                "id": e.id, "client_id": e.client_id, "survey_id": e.survey_id,
                "author": _author(users.get(e.author_id)), "parent_id": e.parent_id, "kind": e.kind,
                "text": "" if e.deleted else e.text,
                "audio_file_id": None if e.deleted else e.audio_file_id,
                "transcript_status": e.transcript_status,
                "transcript": ({"id": t.id, "status": t.status, "language": t.language, "text": t.text}
                               if t and not e.deleted else None),
                "revision": e.revision, "deleted": e.deleted,
                "attachments": [] if e.deleted else atts[e.id],
                "created_at": e.created_at, "updated_at": e.updated_at,
            })
        return out

    def _one(self, e: InsightEntry) -> dict:
        return self._render([e])[0]

    # ---- queries ----------------------------------------------------------------------------
    def list_entries(self, actor: Actor, survey_id: uuid.UUID) -> list[dict]:
        self._viewable_survey(actor, survey_id)
        entries = self.repo.entries_of(survey_id)
        live_parents = {e.parent_id for e in entries if e.parent_id and not e.deleted}
        shown = [e for e in entries if domain.visible_in_thread(e.deleted, e.id in live_parents)]
        return self._render(shown)

    def revisions(self, actor: Actor, entry_id: uuid.UUID) -> list[dict]:
        e = self._viewable_entry(actor, entry_id)
        revs = self.repo.revisions(e.id)
        users = self.repo.users({r.edited_by_id for r in revs})
        return [{"revision": r.revision, "text": r.text, "edited_by": _author(users.get(r.edited_by_id)),
                 "edited_at": r.edited_at} for r in revs]

    # ---- writes -----------------------------------------------------------------------------
    def create_entry(self, actor: Actor, survey_id: uuid.UUID, data: dict) -> tuple[dict, bool]:
        existing = self.repo.entry_by_client_id(data["client_id"])
        if existing:
            if existing.survey_id != survey_id or existing.author_id != actor.user_id:
                raise Conflict("client_id already used", [{"field": "client_id", "issue": "taken"}])
            return self._one(existing), False
        return receipts.with_rejection_receipt(
            self.s, actor.user_id, data["client_id"], "insight",
            lambda: (self._create_entry(actor, survey_id, data), True))

    def _create_entry(self, actor: Actor, survey_id: uuid.UUID, data: dict) -> dict:
        sv = self._viewable_survey(actor, survey_id)
        parent_id = data.get("parent_id")
        if not domain.may_post(is_admin=self._is_admin(actor),
                               is_survey_owner=sv.surveyor_id == actor.user_id,
                               is_reply=parent_id is not None):
            raise Forbidden("Admins can reply to Field Insights entries but not start new ones")
        attachments = data.get("attachments") or []
        problems = domain.entry_problems(data["kind"], data.get("text"), data.get("audio_file_id"),
                                         len(attachments))
        if parent_id is not None:
            parent = self.repo.entry(parent_id)
            if not parent or parent.survey_id != survey_id or parent.deleted:
                problems.append({"field": "parent_id", "issue": "not an entry of this survey"})
        if problems:
            raise ValidationFailed("Invalid Field Insights entry", problems)
        files = FilesService(self.s, self.cfg, self._store)
        if data.get("audio_file_id"):
            files.require_usable_file(actor, data["audio_file_id"], {Purpose.VOICE_NOTE},
                                      field="audio_file_id")
        for i, a in enumerate(attachments):
            files.require_usable_file(actor, a["file_id"], {Purpose.ATTACHMENT},
                                      field=f"attachments.{i}.file_id")
            if self.repo.attachment_by_client_id(a["client_id"]):
                raise Conflict("Attachment client_id already used",
                               [{"field": f"attachments.{i}.client_id", "issue": "taken"}])
        text = (data.get("text") or "").strip()
        e = self.repo.add(InsightEntry(
            client_id=data["client_id"], survey_id=survey_id, author_id=actor.user_id,
            parent_id=parent_id, kind=data["kind"], text=text,
            audio_file_id=data.get("audio_file_id"), transcript_status="none", revision=1,
        ))
        self.repo.add(InsightRevision(entry_id=e.id, revision=1, text=text, edited_by_id=actor.user_id))
        for a in attachments:
            self.repo.add(Attachment(client_id=a["client_id"], entry_id=e.id, file_id=a["file_id"],
                                     caption=(a.get("caption") or "").strip()))
            receipts.accept(self.s, actor.user_id, a["client_id"], "attachment", e.id)
        if e.kind == "voice":
            RecordingsService(self.s, self.cfg, self._store).queue_voice_transcript(e)
        receipts.accept(self.s, actor.user_id, e.client_id, "insight", e.id)
        audit.record(self.s, actor, "insight.create", "insight", e.id, survey_id=survey_id, kind=e.kind)
        self.s.commit()
        return self._one(e)

    def edit_entry(self, actor: Actor, entry_id: uuid.UUID, text: str) -> dict:
        e = self._viewable_entry(actor, entry_id, lock=True)
        if not domain.may_edit(is_author=e.author_id == actor.user_id, deleted=e.deleted):
            raise Forbidden("Only the author can edit this entry")
        if p := domain.edit_problem(e.kind, text, self.repo.count_attachments(e.id) > 0):
            raise ValidationFailed("Invalid text", [{"field": "text", "issue": p}])
        new = text.strip()
        if new != e.text:
            e.revision += 1
            e.text = new
            self.repo.add(InsightRevision(entry_id=e.id, revision=e.revision, text=new,
                                          edited_by_id=actor.user_id))
            audit.record(self.s, actor, "insight.edit", "insight", e.id, revision=e.revision)
        self.s.commit()
        return self._one(e)

    def delete_entry(self, actor: Actor, entry_id: uuid.UUID) -> None:
        e = self._viewable_entry(actor, entry_id, lock=True)
        if not domain.may_delete(is_author=e.author_id == actor.user_id, is_admin=self._is_admin(actor)):
            raise Forbidden("Only the author or an admin can delete this entry")
        if not e.deleted:
            e.deleted = True
            audit.record(self.s, actor, "insight.delete", "insight", e.id)
        self.s.commit()

    def add_attachment(self, actor: Actor, entry_id: uuid.UUID, data: dict) -> tuple[dict, bool]:
        existing = self.repo.attachment_by_client_id(data["client_id"])
        if existing:
            if existing.entry_id != entry_id:
                raise Conflict("client_id already used", [{"field": "client_id", "issue": "taken"}])
            self._viewable_entry(actor, entry_id)
            f = FilesService(self.s, self.cfg, self._store).repo.file(existing.file_id)
            return attachment_out(existing, f), False
        return receipts.with_rejection_receipt(
            self.s, actor.user_id, data["client_id"], "attachment",
            lambda: (self._add_attachment(actor, entry_id, data), True))

    def _add_attachment(self, actor: Actor, entry_id: uuid.UUID, data: dict) -> dict:
        e = self._viewable_entry(actor, entry_id, lock=True)
        if not domain.may_attach(is_author=e.author_id == actor.user_id, deleted=e.deleted):
            raise Forbidden("Only the author can add attachments to this entry")
        if self.repo.count_attachments(e.id) >= domain.MAX_ATTACHMENTS:
            raise ValidationFailed("Too many attachments",
                                   [{"field": "file_id", "issue": f"at most {domain.MAX_ATTACHMENTS} per entry"}])
        f = FilesService(self.s, self.cfg, self._store).require_usable_file(
            actor, data["file_id"], {Purpose.ATTACHMENT})
        a = self.repo.add(Attachment(client_id=data["client_id"], entry_id=e.id, file_id=f.id,
                                     caption=(data.get("caption") or "").strip()))
        receipts.accept(self.s, actor.user_id, a.client_id, "attachment", a.id)
        audit.record(self.s, actor, "insight.attach", "attachment", a.id, entry_id=e.id)
        self.s.commit()
        return attachment_out(a, f)

    def remove_attachment(self, actor: Actor, attachment_id: uuid.UUID) -> None:
        a = self.repo.attachment(attachment_id)
        if not a:
            raise NotFound("Attachment not found")
        e = self._viewable_entry(actor, a.entry_id)
        if not domain.may_remove_attachment(is_entry_author=e.author_id == actor.user_id,
                                            is_admin=self._is_admin(actor)):
            raise Forbidden("Only the entry's author or an admin can remove attachments")
        self.s.delete(a)
        audit.record(self.s, actor, "insight.detach", "attachment", attachment_id, entry_id=e.id)
        self.s.commit()
