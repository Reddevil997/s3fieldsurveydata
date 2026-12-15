import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models.identity import User, UserSession, UserStatus


class IdentityRepository:
    def __init__(self, session: Session):
        self.s = session

    def get(self, user_id: uuid.UUID) -> User | None:
        return self.s.get(User, user_id)

    def by_username(self, username: str) -> User | None:
        return self.s.scalar(select(User).where(User.username == username))

    def add(self, user: User) -> User:
        self.s.add(user)
        self.s.flush()
        return user

    def list(self, role: str | None, status: str | None, q: str | None, cursor, limit):
        stmt = select(User).where(User.status != UserStatus.DELETED)
        if role:
            stmt = stmt.where(User.role == role)
        if status:
            stmt = stmt.where(User.status == status)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where((User.username.ilike(like)) | (User.full_name.ilike(like)))
        stmt, lim = paginate(stmt, User.created_at, User.id, cursor, limit)
        return list(self.s.scalars(stmt)), lim

    def add_session(self, sess: UserSession) -> None:
        self.s.add(sess)

    def session_by_digest(self, digest: str) -> UserSession | None:
        return self.s.scalar(select(UserSession).where(UserSession.token_digest == digest))

    def revoke_all_sessions(self, user_id: uuid.UUID, at: datetime) -> None:
        self.s.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=at)
        )
