"""OAuth 2.1 use cases for the Claude connector. Each public method is one transaction.

Passwords are checked by IdentityService.login (lockout, login attempts, audit), so the identity
module stays the single owner of authentication rules.
"""

import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import AppError, Unauthenticated
from app.core.security import new_token, token_digest
from app.mcp.config import MCPSettings
from app.mcp.oauth import domain
from app.mcp.oauth.domain import OAuthProblem
from app.mcp.oauth.repository import OAuthRepository
from app.models.identity import UserSession, UserStatus
from app.models.oauth import OAuthAuthorizationCode, OAuthClient, OAuthRefreshToken
from app.modules.identity.domain import Actor
from app.modules.identity.service import IdentityService

MCP_CLIENT = "mcp"


class LoginFailed(Exception):
    """Shown on the authorize form; never redirected to the client."""


class OAuthService:
    def __init__(self, session: Session, settings: Settings, mcp_settings: MCPSettings):
        self.s = session
        self.cfg = settings
        self.mcfg = mcp_settings
        self.repo = OAuthRepository(session)

    # ---- discovery ------------------------------------------------------
    @property
    def issuer(self) -> str:
        return self.cfg.public_base_url.rstrip("/")

    @property
    def resource_url(self) -> str:
        return f"{self.issuer}/mcp"

    def authorization_server_metadata(self) -> dict:
        i = self.issuer
        return {
            "issuer": i,
            "authorization_endpoint": f"{i}/oauth/authorize",
            "token_endpoint": f"{i}/oauth/token",
            "registration_endpoint": f"{i}/oauth/register",
            "revocation_endpoint": f"{i}/oauth/revoke",
            "scopes_supported": sorted(domain.SUPPORTED_SCOPES),
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": [domain.CODE_CHALLENGE_METHOD],
            "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
            "revocation_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
            "authorization_response_iss_parameter_supported": True,
        }

    def protected_resource_metadata(self) -> dict:
        return {
            "resource": self.resource_url,
            "authorization_servers": [self.issuer],
            "scopes_supported": sorted(domain.SUPPORTED_SCOPES),
            "bearer_methods_supported": ["header"],
            "resource_name": "Field Survey",
        }

    # ---- dynamic client registration (RFC 7591) ---------------------------
    def register_client(self, data: dict) -> dict:
        uris = [str(u) for u in data.get("redirect_uris") or []]
        method = data.get("token_endpoint_auth_method") or "client_secret_post"
        if problems := domain.validate_registration(uris, method):
            raise OAuthProblem("invalid_redirect_uri" if any(p.startswith("redirect") for p in problems)
                               else "invalid_client_metadata", "; ".join(problems))
        grants = data.get("grant_types") or ["authorization_code", "refresh_token"]
        if not set(grants) <= {"authorization_code", "refresh_token"}:
            raise OAuthProblem("invalid_client_metadata", "grant_types: only authorization_code and refresh_token")
        secret = None if method == "none" else secrets.token_urlsafe(32)
        client = self.repo.add_client(OAuthClient(
            client_id=secrets.token_urlsafe(24),
            client_secret_digest=token_digest(secret) if secret else None,
            client_name=(data.get("client_name") or "Unnamed client")[:200],
            redirect_uris=uris,
        ))
        audit.record(self.s, None, "connector.client_register", "oauth_client", client.client_id,
                     client_name=client.client_name)
        self.s.commit()
        out = {
            "client_id": client.client_id,
            "client_id_issued_at": int(client.created_at.timestamp()),
            "client_name": client.client_name,
            "redirect_uris": uris,
            "grant_types": grants,
            "response_types": ["code"],
            "token_endpoint_auth_method": method,
            "scope": domain.SCOPE,
        }
        if secret:
            out |= {"client_secret": secret, "client_secret_expires_at": 0}
        return out

    # ---- authorization endpoint -------------------------------------------
    def check_client_and_redirect(self, client_id: str | None, redirect_uri: str | None) -> tuple[OAuthClient, str]:
        """Failures here must be shown to the user, never redirected (RFC 6749 4.1.2.1)."""
        client = self.repo.client(client_id or "")
        if not client:
            raise OAuthProblem("invalid_client", "Unknown client. Remove and re-add the connector in Claude.")
        return client, domain.choose_redirect_uri(redirect_uri, list(client.redirect_uris))

    def check_authorization_request(self, params: dict) -> dict:
        """Validates the rest of the request. Raises OAuthProblem, which the caller redirects."""
        if params.get("response_type") != "code":
            raise OAuthProblem("unsupported_response_type", "response_type must be code")
        domain.check_pkce_challenge(params.get("code_challenge"), params.get("code_challenge_method"))
        return {
            "scope": domain.normalize_scope(params.get("scope")),
            "resource": domain.check_resource(params.get("resource"), self.resource_url),
        }

    def authorize(self, params: dict, username: str, password: str) -> str:
        """Checks the app login and returns the redirect URL carrying a fresh code."""
        client, redirect_uri = self.check_client_and_redirect(params.get("client_id"), params.get("redirect_uri"))
        checked = self.check_authorization_request(params)
        identity = IdentityService(self.s, self.cfg)
        try:
            login = identity.login(username, password, client=MCP_CLIENT)
        except AppError as exc:
            raise LoginFailed(exc.message) from exc
        identity.logout(login["token"])  # the login only proves the password; tokens come from /oauth/token
        user = login["user"]
        role = domain.Role(user["role"])
        if not domain.may_connect(role):
            raise LoginFailed("Only Superroot, Admin and Assistant Admin accounts can connect Claude.")
        if user["must_change_password"]:
            raise LoginFailed("Change your temporary password in the app first, then connect again.")
        code = new_token()
        now = datetime.now(UTC)
        self.repo.add_code(OAuthAuthorizationCode(
            code_digest=token_digest(code), client_id=client.client_id, user_id=user["id"],
            redirect_uri=redirect_uri, code_challenge=params["code_challenge"], scope=checked["scope"],
            resource=checked["resource"],
            expires_at=now + timedelta(seconds=self.mcfg.authorization_code_ttl_seconds),
        ))
        audit.record(self.s, Actor(user["id"], role, MCP_CLIENT), "connector.authorize", "oauth_client",
                     client.client_id, client_name=client.client_name)
        self.s.commit()
        return domain.add_query(redirect_uri, {"code": code, "state": params.get("state"), "iss": self.issuer})

    # ---- token endpoint ----------------------------------------------------
    def token(self, form: dict, basic_auth: tuple[str, str] | None = None) -> dict:
        client = self._authenticate_client(form, basic_auth)
        grant = form.get("grant_type")
        if grant == "authorization_code":
            return self._exchange_code(client, form)
        if grant == "refresh_token":
            return self._refresh(client, form)
        raise OAuthProblem("unsupported_grant_type", "grant_type must be authorization_code or refresh_token")

    def _exchange_code(self, client: OAuthClient, form: dict) -> dict:
        now = datetime.now(UTC)
        code = self.repo.code_for_update(token_digest(form.get("code") or ""))
        if not code or code.client_id != client.client_id:
            raise OAuthProblem("invalid_grant", "authorization code is invalid")
        if code.used_at is not None:
            # A replayed code means it leaked: revoke what it produced (RFC 6749 4.1.2).
            self.repo.revoke_refresh_for(code.user_id, client.client_id, now)
            self.s.commit()
            raise OAuthProblem("invalid_grant", "authorization code was already used")
        if domain.is_expired(code.expires_at, now):
            raise OAuthProblem("invalid_grant", "authorization code has expired")
        if (form.get("redirect_uri") or code.redirect_uri) != code.redirect_uri:
            raise OAuthProblem("invalid_grant", "redirect_uri does not match the authorization request")
        if not domain.verify_pkce(form.get("code_verifier"), code.code_challenge):
            raise OAuthProblem("invalid_grant", "PKCE verification failed")
        domain.check_resource(form.get("resource"), self.resource_url)
        code.used_at = now
        self._require_connectable_user(code.user_id)
        out = self._issue(client.client_id, code.user_id, code.scope, code.resource, now)
        self.s.commit()
        return out

    def _refresh(self, client: OAuthClient, form: dict) -> dict:
        now = datetime.now(UTC)
        old = self.repo.refresh_for_update(token_digest(form.get("refresh_token") or ""))
        if not old or old.client_id != client.client_id or old.revoked_at or domain.is_expired(old.expires_at, now):
            raise OAuthProblem("invalid_grant", "refresh token is invalid or expired")
        scope = old.scope
        if form.get("scope"):
            scope = domain.normalize_scope(form["scope"])
            if not set(scope.split()) <= set(old.scope.split()):
                raise OAuthProblem("invalid_scope", "cannot widen scope on refresh")
        old.revoked_at = now
        self._require_connectable_user(old.user_id)
        out = self._issue(client.client_id, old.user_id, scope, old.resource, now)
        self.s.commit()
        return out

    def _require_connectable_user(self, user_id) -> None:
        user = self.repo.user(user_id)
        if not user or user.status != UserStatus.ACTIVE or not domain.may_connect(user.role):
            self.s.commit()  # keep the code/refresh token consumed
            raise OAuthProblem("invalid_grant", "the account can no longer use the connector")

    def _issue(self, client_id: str, user_id, scope: str, resource: str | None, now: datetime) -> dict:
        access, refresh = new_token(), new_token()
        self.repo.add_access_session(UserSession(
            user_id=user_id, token_digest=token_digest(access), client=MCP_CLIENT,
            expires_at=now + timedelta(seconds=self.mcfg.access_token_ttl_seconds),
        ))
        self.repo.add_refresh(OAuthRefreshToken(
            token_digest=token_digest(refresh), client_id=client_id, user_id=user_id, scope=scope,
            resource=resource, expires_at=now + timedelta(days=self.mcfg.refresh_token_ttl_days),
        ))
        return {"access_token": access, "token_type": "Bearer",
                "expires_in": self.mcfg.access_token_ttl_seconds, "refresh_token": refresh, "scope": scope}

    def _authenticate_client(self, form: dict, basic_auth: tuple[str, str] | None) -> OAuthClient:
        client_id, secret = (basic_auth if basic_auth else (form.get("client_id"), form.get("client_secret")))
        client = self.repo.client(client_id or "")
        if not client:
            raise OAuthProblem("invalid_client", "unknown client")
        if client.client_secret_digest:
            if not secret or not secrets.compare_digest(token_digest(secret), client.client_secret_digest):
                raise OAuthProblem("invalid_client", "client authentication failed")
        return client

    # ---- revocation (RFC 7009) -------------------------------------------
    def revoke(self, form: dict, basic_auth: tuple[str, str] | None = None) -> None:
        client = self._authenticate_client(form, basic_auth)
        digest = token_digest(form.get("token") or "")
        now = datetime.now(UTC)
        if (rt := self.repo.refresh_for_update(digest)) and rt.client_id == client.client_id:
            rt.revoked_at = rt.revoked_at or now
        elif (sess := self.repo.session_by_digest(digest)) and sess.client == MCP_CLIENT:
            sess.revoked_at = sess.revoked_at or now
        self.s.commit()  # unknown tokens are not an error (RFC 7009 2.2)

    # ---- resource server ---------------------------------------------------
    def actor_for_access_token(self, token: str) -> Actor:
        """The caller behind an MCP bearer token. Only connector tokens of admin roles are accepted."""
        sess = self.repo.session_by_digest(token_digest(token))
        if not sess or sess.client != MCP_CLIENT:
            raise Unauthenticated("Not a connector token")
        actor = IdentityService(self.s, self.cfg).authenticate(token, via=MCP_CLIENT)
        if not domain.may_connect(actor.role):
            raise Unauthenticated("This account can no longer use the connector")
        return actor

    def access_token_expiry(self, token: str) -> datetime | None:
        sess = self.repo.session_by_digest(token_digest(token))
        return sess.expires_at if sess else None
