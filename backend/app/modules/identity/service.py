"""Identity use cases. Each public method is one transaction."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, Locked, NotFound, Unauthenticated, ValidationFailed
from app.core.pagination import build_page
from app.core.security import hash_password, new_token, token_digest, verify_password
from app.models.identity import LoginAttempt, User, UserSession, UserStatus
from app.modules.identity import domain
from app.modules.identity.domain import Actor, Role
from app.modules.identity.repository import IdentityRepository


def user_out(u: User) -> dict:
    return {
        "id": u.id, "username": u.username, "full_name": u.full_name, "phone": u.phone,
        "role": u.role.value, "status": u.status.value,
        "must_change_password": u.must_change_password,
        "preferred_language": u.preferred_language, "created_at": u.created_at,
    }


class IdentityService:
    def __init__(self, session: Session, settings: Settings):
        self.s = session
        self.cfg = settings
        self.repo = IdentityRepository(session)

    # ---- authentication -------------------------------------------------
    def login(self, username: str, password: str, client: str = "web") -> dict:
        now = datetime.now(UTC)
        user = self.repo.by_username(username.strip().lower())
        if user and user.locked_until and user.locked_until > now:
            raise Locked("Account temporarily locked after repeated failed logins")
        ok = bool(user and user.status == UserStatus.ACTIVE
                  and verify_password(user.password_hash, password))
        self.s.add(LoginAttempt(username=username[:64], succeeded=ok))
        if not ok:
            if user:
                user.failed_logins += 1
                if user.failed_logins >= self.cfg.login_max_failures:
                    user.locked_until = now + timedelta(minutes=self.cfg.login_lockout_minutes)
                    user.failed_logins = 0
            self.s.commit()
            raise Unauthenticated("Invalid username or password")
        user.failed_logins = 0
        user.locked_until = None
        token = new_token()
        expires = now + timedelta(hours=self.cfg.session_ttl_hours)
        self.repo.add_session(UserSession(user_id=user.id, token_digest=token_digest(token),
                                          client=client, expires_at=expires))
        audit.record(self.s, Actor(user.id, user.role, client), "auth.login", "user", user.id)
        self.s.commit()
        return {"token": token, "expires_at": expires, "user": user_out(user),
                "allowed_actions": sorted(a.value for a in domain.allowed_actions(user.role))}

    def authenticate(self, token: str, via: str = "app") -> Actor:
        sess = self.repo.session_by_digest(token_digest(token))
        now = datetime.now(UTC)
        if not sess or sess.revoked_at or sess.expires_at <= now:
            raise Unauthenticated("Session expired or invalid")
        user = self.repo.get(sess.user_id)
        if not user or user.status != UserStatus.ACTIVE:
            raise Unauthenticated("Account is not active")
        return Actor(user.id, user.role, via)

    def logout(self, token: str) -> None:
        sess = self.repo.session_by_digest(token_digest(token))
        if sess and not sess.revoked_at:
            sess.revoked_at = datetime.now(UTC)
            self.s.commit()

    def me(self, actor: Actor) -> dict:
        user = self._get(actor.user_id)
        return {"user": user_out(user),
                "allowed_actions": sorted(a.value for a in domain.allowed_actions(user.role))}

    def change_password(self, actor: Actor, current: str, new: str) -> None:
        user = self._get(actor.user_id)
        if not verify_password(user.password_hash, current):
            raise ValidationFailed("Current password is incorrect",
                                   [{"field": "current_password", "issue": "incorrect"}])
        self._check_password(new, "new_password")
        user.password_hash = hash_password(new)
        user.must_change_password = False
        audit.record(self.s, actor, "user.change_password", "user", user.id)
        self.s.commit()

    # ---- account management --------------------------------------------
    def list_users(self, actor: Actor, role, status, q, cursor, limit) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to list users")
        rows, lim = self.repo.list(role, status, q, cursor, limit)
        return build_page(rows, lim, user_out)

    def get_user(self, actor: Actor, user_id: uuid.UUID) -> dict:
        if not actor.is_admin and actor.user_id != user_id:
            raise Forbidden("Not allowed to view this user")
        return user_out(self._get(user_id))

    def create_user(self, actor: Actor, data: dict) -> dict:
        role = Role(data["role"])
        if not domain.may_manage(actor, role):
            raise Forbidden(f"Not allowed to create {role.value} accounts")
        username = data["username"].strip().lower()
        if p := domain.username_problem(username):
            raise ValidationFailed("Invalid username", [{"field": "username", "issue": p}])
        self._check_password(data["password"], "password")
        if self.repo.by_username(username):
            raise Conflict("Username already exists", [{"field": "username", "issue": "taken"}])
        user = self.repo.add(User(
            username=username, full_name=data["full_name"].strip(), phone=data.get("phone"),
            role=role, password_hash=hash_password(data["password"]),
            preferred_language=data.get("preferred_language", "en"),
            created_by_id=actor.user_id, must_change_password=True,
        ))
        audit.record(self.s, actor, "user.create", "user", user.id, role=role.value)
        self.s.commit()
        return user_out(user)

    def update_user(self, actor: Actor, user_id: uuid.UUID, data: dict) -> dict:
        user = self._managed(actor, user_id)
        for k in ("full_name", "phone", "preferred_language"):
            if data.get(k) is not None:
                setattr(user, k, data[k])
        audit.record(self.s, actor, "user.update", "user", user.id, fields=list(data))
        self.s.commit()
        return user_out(user)

    def set_status(self, actor: Actor, user_id: uuid.UUID, active: bool) -> dict:
        user = self._managed(actor, user_id)
        user.status = UserStatus.ACTIVE if active else UserStatus.DEACTIVATED
        if not active:
            self.repo.revoke_all_sessions(user.id, datetime.now(UTC))
        audit.record(self.s, actor, "user.activate" if active else "user.deactivate", "user", user.id)
        self.s.commit()
        return user_out(user)

    def delete_user(self, actor: Actor, user_id: uuid.UUID) -> None:
        """Soft delete: the account can no longer log in; collected data stays attributed."""
        user = self._managed(actor, user_id)
        user.status = UserStatus.DELETED
        user.username = f"deleted-{user.id.hex[:8]}-{user.username}"[:64]
        self.repo.revoke_all_sessions(user.id, datetime.now(UTC))
        audit.record(self.s, actor, "user.delete", "user", user.id)
        self.s.commit()

    def reset_password(self, actor: Actor, user_id: uuid.UUID, new_password: str) -> None:
        user = self._managed(actor, user_id)
        self._check_password(new_password, "new_password")
        user.password_hash = hash_password(new_password)
        user.must_change_password = True
        user.locked_until = None
        user.failed_logins = 0
        self.repo.revoke_all_sessions(user.id, datetime.now(UTC))
        audit.record(self.s, actor, "user.reset_password", "user", user.id)
        self.s.commit()

    def bootstrap_superroot(self, username: str, password: str) -> bool:
        """Create the first superroot if none exists. Returns True if created."""
        from sqlalchemy import select
        if self.s.scalar(select(User).where(User.role == Role.SUPERROOT)):
            return False
        self._check_password(password, "password")
        self.repo.add(User(username=username.lower(), full_name="Superroot", role=Role.SUPERROOT,
                           password_hash=hash_password(password), must_change_password=False))
        self.s.commit()
        return True

    # ---- helpers ---------------------------------------------------------
    def _get(self, user_id: uuid.UUID) -> User:
        user = self.repo.get(user_id)
        if not user or user.status == UserStatus.DELETED:
            raise NotFound("User not found")
        return user

    def _managed(self, actor: Actor, user_id: uuid.UUID) -> User:
        user = self._get(user_id)
        if user.id == actor.user_id:
            raise Forbidden("Use your own profile settings to change your account")
        if not domain.may_manage(actor, user.role):
            raise Forbidden(f"Not allowed to manage {user.role.value} accounts")
        return user

    def _check_password(self, pw: str, field: str) -> None:
        if p := domain.password_problem(pw, self.cfg.password_min_length):
            raise ValidationFailed("Weak password", [{"field": field, "issue": p}])
