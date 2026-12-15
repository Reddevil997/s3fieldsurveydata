import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InsightEntry, Recording, StoredFile, Survey, Transcript


class RecordingsRepository:
    def __init__(self, session: Session):
        self.s = session

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def survey(self, survey_id: uuid.UUID) -> Survey | None:
        sv = self.s.get(Survey, survey_id)
        return sv if sv and not sv.deleted else None

    def recording_by_client_id(self, client_id: uuid.UUID) -> Recording | None:
        return self.s.scalar(select(Recording).where(Recording.client_id == client_id))

    def recordings_of(self, survey_id: uuid.UUID) -> list[tuple[Recording, Transcript | None]]:
        stmt = (select(Recording, Transcript).outerjoin(Transcript, Transcript.recording_id == Recording.id)
                .where(Recording.survey_id == survey_id).order_by(Recording.created_at, Recording.id))
        return [(r, t) for r, t in self.s.execute(stmt).all()]

    def transcript(self, transcript_id: uuid.UUID, lock: bool = False) -> Transcript | None:
        stmt = select(Transcript).where(Transcript.id == transcript_id)
        if lock:
            stmt = stmt.with_for_update()
        return self.s.scalar(stmt)

    def transcript_for_recording(self, recording_id: uuid.UUID) -> Transcript | None:
        return self.s.scalar(select(Transcript).where(Transcript.recording_id == recording_id))

    def transcript_for_voice(self, entry_id: uuid.UUID) -> Transcript | None:
        return self.s.scalar(select(Transcript).where(Transcript.voice_entry_id == entry_id))

    def claim_pending(self) -> Transcript | None:
        """Lock the oldest pending transcript; concurrent workers skip locked rows."""
        stmt = (select(Transcript).where(Transcript.status == "pending")
                .order_by(Transcript.updated_at).limit(1).with_for_update(skip_locked=True))
        return self.s.scalar(stmt)

    def source_of(self, t: Transcript) -> tuple[Survey | None, StoredFile | None, InsightEntry | None]:
        """(survey, audio file, voice entry or None) for a transcript."""
        if t.recording_id:
            rec = self.s.get(Recording, t.recording_id)
            if not rec:
                return None, None, None
            return self.s.get(Survey, rec.survey_id), self.s.get(StoredFile, rec.file_id), None
        entry = self.s.get(InsightEntry, t.voice_entry_id)
        if not entry:
            return None, None, None
        f = self.s.get(StoredFile, entry.audio_file_id) if entry.audio_file_id else None
        return self.s.get(Survey, entry.survey_id), f, entry
