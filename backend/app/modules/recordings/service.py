"""Recordings and transcription use cases. Each public method is one transaction."""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import audit, storage
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import InsightEntry, Recording, Survey, Transcript
from app.modules.files import receipts
from app.modules.files.domain import Purpose
from app.modules.files.service import FilesService
from app.modules.identity.domain import Action, Actor
from app.modules.recordings import domain, stt
from app.modules.recordings.repository import RecordingsRepository

log = logging.getLogger(__name__)


def transcript_out(t: Transcript | None, survey_id: uuid.UUID | None = None) -> dict | None:
    if t is None:
        return None
    src = ({"type": "recording", "id": t.recording_id, "survey_id": survey_id} if t.recording_id
           else {"type": "voice_note", "id": t.voice_entry_id, "survey_id": survey_id})
    return {"id": t.id, "status": t.status, "provider": t.provider, "language": t.language,
            "segments": t.segments or [], "text": t.text or "", "error": t.error, "source": src,
            "updated_at": t.updated_at}


def recording_out(r: Recording, t: Transcript | None) -> dict:
    return {"id": r.id, "client_id": r.client_id, "survey_id": r.survey_id, "file_id": r.file_id,
            "duration_seconds": r.duration_seconds, "started_at": r.started_at,
            "created_at": r.created_at, "transcript": transcript_out(t, r.survey_id)}


def can_view_survey(actor: Actor, survey: Survey) -> bool:
    return actor.can(Action.VIEW_ALL_SURVEYS) or survey.surveyor_id == actor.user_id


class RecordingsService:
    def __init__(self, session: Session, settings: Settings, store: storage.Storage | None = None,
                 provider: stt.SttProvider | None = None):
        self.s = session
        self.cfg = settings
        self._store = store
        self._provider = provider
        self.repo = RecordingsRepository(session)

    @property
    def store(self) -> storage.Storage:
        return self._store or storage.get_storage()

    def _viewable_survey(self, actor: Actor, survey_id: uuid.UUID) -> Survey:
        sv = self.repo.survey(survey_id)
        if not sv or not can_view_survey(actor, sv):
            raise NotFound("Survey not found")
        return sv

    def _new_transcript(self, **source) -> Transcript:
        return self.repo.add(Transcript(status=domain.initial_status(self.cfg.stt_provider),
                                        provider=self.cfg.stt_provider or "none", segments=[],
                                        text="", **source))

    # ---- recordings -------------------------------------------------------------------------
    def add_recording(self, actor: Actor, survey_id: uuid.UUID, data: dict) -> tuple[dict, bool]:
        existing = self.repo.recording_by_client_id(data["client_id"])
        if existing:
            if existing.survey_id != survey_id:
                raise Conflict("client_id already used", [{"field": "client_id", "issue": "taken"}])
            self._viewable_survey(actor, survey_id)
            return recording_out(existing, self.repo.transcript_for_recording(existing.id)), False
        return receipts.with_rejection_receipt(
            self.s, actor.user_id, data["client_id"], "recording",
            lambda: (self._add_recording(actor, survey_id, data), True))

    def _add_recording(self, actor: Actor, survey_id: uuid.UUID, data: dict) -> dict:
        sv = self._viewable_survey(actor, survey_id)
        if sv.surveyor_id != actor.user_id:
            raise Forbidden("Only the surveyor who took the survey can add its recordings")
        if p := domain.duration_problem(data.get("duration_seconds")):
            raise ValidationFailed("Invalid recording", [{"field": "duration_seconds", "issue": p}])
        FilesService(self.s, self.cfg, self._store).require_usable_file(
            actor, data["file_id"], {Purpose.RECORDING})
        rec = self.repo.add(Recording(client_id=data["client_id"], survey_id=survey_id,
                                      file_id=data["file_id"],
                                      duration_seconds=data.get("duration_seconds"),
                                      started_at=data.get("started_at")))
        t = self._new_transcript(recording_id=rec.id)
        receipts.accept(self.s, actor.user_id, rec.client_id, "recording", rec.id)
        audit.record(self.s, actor, "recording.add", "recording", rec.id, survey_id=survey_id)
        self.s.commit()
        return recording_out(rec, t)

    def list_recordings(self, actor: Actor, survey_id: uuid.UUID) -> list[dict]:
        self._viewable_survey(actor, survey_id)
        return [recording_out(r, t) for r, t in self.repo.recordings_of(survey_id)]

    # ---- transcripts ------------------------------------------------------------------------
    def get_transcript(self, actor: Actor, transcript_id: uuid.UUID) -> dict:
        t = self.repo.transcript(transcript_id)
        if not t:
            raise NotFound("Transcript not found")
        sv, _, _ = self.repo.source_of(t)
        if not sv or sv.deleted or not can_view_survey(actor, sv):
            raise NotFound("Transcript not found")
        return transcript_out(t, sv.id)

    def retry(self, actor: Actor, transcript_id: uuid.UUID) -> dict:
        if not actor.is_admin:
            raise Forbidden("Only admins can retry transcription")
        t = self.repo.transcript(transcript_id, lock=True)
        if not t:
            raise NotFound("Transcript not found")
        sv, _, entry = self.repo.source_of(t)
        if not domain.may_retry(t.status, t.updated_at, datetime.now(UTC)):
            raise Conflict("Transcription is already in progress")
        t.status = domain.initial_status(self.cfg.stt_provider)
        t.provider = self.cfg.stt_provider or "none"
        t.error = None if t.status == domain.PENDING else "No speech-to-text provider is configured"
        t.updated_at = datetime.now(UTC)
        if entry:
            entry.transcript_status = t.status
        audit.record(self.s, actor, "transcript.retry", "transcript", t.id)
        self.s.commit()
        return transcript_out(t, sv.id if sv else None)

    def queue_voice_transcript(self, entry: InsightEntry) -> Transcript:
        """Called by the insights service inside its transaction for a new voice entry."""
        t = self._new_transcript(voice_entry_id=entry.id)
        entry.transcript_status = t.status
        return t

    def voice_transcripts(self, entry_ids: list[uuid.UUID]) -> dict[uuid.UUID, Transcript]:
        out = {}
        for eid in entry_ids:
            if t := self.repo.transcript_for_voice(eid):
                out[eid] = t
        return out

    # ---- background work ------------------------------------------------------------------
    def process_next(self) -> bool:
        """Transcribe one pending transcript. Returns False when nothing is pending."""
        t = self.repo.claim_pending()
        if not t:
            self.s.rollback()
            return False
        sv, f, entry = self.repo.source_of(t)
        try:
            if f is None:
                raise stt.SttError("Audio file is missing")
            provider = self._provider or stt.build_provider(self.cfg)
            t.provider = provider.name
            result = provider.transcribe(self.store.read(f.storage_key), f.content_type,
                                         sv.language if sv else None)
            segs = domain.normalize_segments(result.segments)
            t.segments = segs
            t.text = result.text or domain.join_text(segs)
            t.language = domain.app_language(result.language)
            t.status, t.error = domain.DONE, None
        except stt.SttDisabled as exc:
            t.status, t.error = domain.DISABLED, str(exc)[:1000]
        except Exception as exc:  # noqa: BLE001 - any provider/storage failure marks the transcript failed
            log.exception("transcription failed for %s", t.id)
            t.status, t.error = domain.FAILED, str(exc)[:1000] or exc.__class__.__name__
        t.updated_at = datetime.now(UTC)
        if entry:
            entry.transcript_status = t.status
        self.s.commit()
        return True

    def process_pending(self, max_items: int = 20) -> int:
        n = 0
        while n < max_items and self.process_next():
            n += 1
        return n
