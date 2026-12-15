import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.identity import User, UserSession
from app.models.oauth import OAuthAuthorizationCode, OAuthClient, OAuthRefreshToken


class OAuthRepository:
    def __init__(self, session: Session):
        self.s = session

    # clients
    def add_client(self, client: OAuthClient) -> OAuthClient:
        self.s.add(client)
        self.s.flush()
        return client

    def client(self, client_id: str) -> OAuthClient | None:
        return self.s.scalar(select(OAuthClient).where(OAuthClient.client_id == client_id))

    # codes
    def add_code(self, code: OAuthAuthorizationCode) -> None:
        self.s.add(code)

    def code_for_update(self, digest: str) -> OAuthAuthorizationCode | None:
        return self.s.scalar(
            select(OAuthAuthorizationCode).where(OAuthAuthorizationCode.code_digest == digest).with_for_update()
        )

    # refresh tokens
    def add_refresh(self, token: OAuthRefreshToken) -> None:
        self.s.add(token)

    def refresh_for_update(self, digest: str) -> OAuthRefreshToken | None:
        return self.s.scalar(
            select(OAuthRefreshToken).where(OAuthRefreshToken.token_digest == digest).with_for_update()
        )

    def revoke_refresh_for(self, user_id: uuid.UUID, client_id: str, at: datetime) -> None:
        self.s.execute(
            update(OAuthRefreshToken)
            .where(OAuthRefreshToken.user_id == user_id, OAuthRefreshToken.client_id == client_id,
                   OAuthRefreshToken.revoked_at.is_(None))
            .values(revoked_at=at)
        )

    # access tokens are user sessions with client="mcp"
    def add_access_session(self, sess: UserSession) -> None:
        self.s.add(sess)

    def session_by_digest(self, digest: str) -> UserSession | None:
        return self.s.scalar(select(UserSession).where(UserSession.token_digest == digest))

    def user(self, user_id: uuid.UUID) -> User | None:
        return self.s.get(User, user_id)
