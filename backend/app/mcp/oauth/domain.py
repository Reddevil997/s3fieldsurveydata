"""OAuth 2.1 rules for the Claude connector.

Pure Python: no FastAPI, SQLAlchemy or MCP imports. Every rule here has a unit test in
tests/unit/test_mcp_oauth_domain.py.
"""

import base64
import hashlib
import hmac
import re
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.modules.identity.domain import Action, Role, can

SCOPE = "fieldsurvey"
SUPPORTED_SCOPES = frozenset({SCOPE})
CODE_CHALLENGE_METHOD = "S256"
_VERIFIER_RE = re.compile(r"^[A-Za-z0-9\-._~]{43,128}$")
_CHALLENGE_RE = re.compile(r"^[A-Za-z0-9\-_]{43}$")
_LOOPBACK = {"localhost", "127.0.0.1", "[::1]", "::1"}
MAX_REDIRECT_URIS = 10


class OAuthProblem(Exception):
    """An OAuth protocol error (RFC 6749 section 5.2 / 4.1.2.1)."""

    def __init__(self, error: str, description: str):
        super().__init__(description)
        self.error = error
        self.description = description


def redirect_uri_problem(uri: str) -> str | None:
    """Redirect URIs must be absolute https URLs (http only for loopback), without fragments."""
    try:
        parts = urlsplit(uri)
    except ValueError:
        return "not a valid URL"
    if parts.fragment:
        return "must not contain a fragment"
    if not parts.netloc or not parts.hostname:
        return "must be an absolute URL"
    if parts.scheme == "https":
        return None
    if parts.scheme == "http" and parts.hostname in _LOOPBACK:
        return None
    return "must use https (http is allowed only for localhost)"


def validate_registration(redirect_uris: list[str], auth_method: str) -> list[str]:
    problems: list[str] = []
    if not redirect_uris:
        problems.append("redirect_uris: at least one is required")
    if len(redirect_uris) > MAX_REDIRECT_URIS:
        problems.append(f"redirect_uris: at most {MAX_REDIRECT_URIS}")
    for uri in redirect_uris:
        if p := redirect_uri_problem(uri):
            problems.append(f"redirect_uris: {uri} {p}")
    if auth_method not in ("none", "client_secret_post", "client_secret_basic"):
        problems.append("token_endpoint_auth_method: must be none, client_secret_post or client_secret_basic")
    return problems


def choose_redirect_uri(requested: str | None, registered: list[str]) -> str:
    """Exact match against the registered list; may be omitted only when exactly one is registered."""
    if requested is None or requested == "":
        if len(registered) == 1:
            return registered[0]
        raise OAuthProblem("invalid_request", "redirect_uri is required")
    if requested not in registered:
        raise OAuthProblem("invalid_request", "redirect_uri is not registered for this client")
    return requested


def normalize_scope(requested: str | None) -> str:
    """Unknown scopes are an error; an empty request gets the single supported scope."""
    if not requested or not requested.strip():
        return SCOPE
    scopes = set(requested.split())
    unknown = scopes - SUPPORTED_SCOPES
    if unknown:
        raise OAuthProblem("invalid_scope", f"unsupported scope: {' '.join(sorted(unknown))}")
    return " ".join(sorted(scopes))


def check_resource(requested: str | None, resource_url: str) -> str:
    """RFC 8707: the only resource this server issues tokens for is its own MCP endpoint."""
    if requested is None or requested == "":
        return resource_url
    if requested.rstrip("/") != resource_url.rstrip("/"):
        raise OAuthProblem("invalid_target", "tokens are only issued for this server's MCP endpoint")
    return resource_url


def check_pkce_challenge(challenge: str | None, method: str | None) -> None:
    if not challenge:
        raise OAuthProblem("invalid_request", "code_challenge is required (PKCE)")
    if (method or "plain") != CODE_CHALLENGE_METHOD:
        raise OAuthProblem("invalid_request", "code_challenge_method must be S256")
    if not _CHALLENGE_RE.match(challenge):
        raise OAuthProblem("invalid_request", "code_challenge is malformed")


def s256(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def verify_pkce(verifier: str | None, challenge: str) -> bool:
    if not verifier or not _VERIFIER_RE.match(verifier):
        return False
    return hmac.compare_digest(s256(verifier), challenge)


def may_connect(role: Role) -> bool:
    """Only the three admin roles may connect Claude."""
    return can(role, Action.USE_CONNECTOR)


def is_expired(expires_at: datetime, now: datetime) -> bool:
    return expires_at <= now


def add_query(uri: str, params: dict[str, str | None]) -> str:
    """Append parameters to a redirect URI, keeping any query it already has."""
    parts = urlsplit(uri)
    query = parse_qsl(parts.query, keep_blank_values=True)
    query += [(k, v) for k, v in params.items() if v is not None]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
