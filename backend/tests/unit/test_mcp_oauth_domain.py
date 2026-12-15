"""Unit tests for the connector's OAuth rules (app/mcp/oauth/domain.py)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.mcp.oauth import domain as d
from app.modules.identity.domain import Role

VERIFIER = "a" * 43 + "-._~bcd"


def test_redirect_uri_rules():
    assert d.redirect_uri_problem("https://claude.ai/api/mcp/auth_callback") is None
    assert d.redirect_uri_problem("http://localhost:6274/cb") is None
    assert d.redirect_uri_problem("http://127.0.0.1/cb") is None
    assert d.redirect_uri_problem("http://evil.example/cb") is not None
    assert d.redirect_uri_problem("https://x.example/cb#frag") is not None
    assert d.redirect_uri_problem("/relative") is not None
    assert d.redirect_uri_problem("javascript:alert(1)") is not None


def test_registration_validation():
    assert d.validate_registration(["https://a.example/cb"], "none") == []
    assert d.validate_registration([], "none")
    assert d.validate_registration(["https://a.example/cb"], "private_key_jwt")
    assert d.validate_registration(["https://a.example/cb"] * 11, "none")


def test_choose_redirect_uri_exact_match():
    reg = ["https://a.example/cb", "https://b.example/cb"]
    assert d.choose_redirect_uri("https://b.example/cb", reg) == "https://b.example/cb"
    with pytest.raises(d.OAuthProblem):
        d.choose_redirect_uri("https://b.example/cb/", reg)
    with pytest.raises(d.OAuthProblem):
        d.choose_redirect_uri(None, reg)
    assert d.choose_redirect_uri(None, reg[:1]) == reg[0]


def test_scope_rules():
    assert d.normalize_scope(None) == "fieldsurvey"
    assert d.normalize_scope("fieldsurvey") == "fieldsurvey"
    with pytest.raises(d.OAuthProblem) as e:
        d.normalize_scope("fieldsurvey admin")
    assert e.value.error == "invalid_scope"


def test_resource_must_be_this_server():
    url = "https://s.example/mcp"
    assert d.check_resource(None, url) == url
    assert d.check_resource("https://s.example/mcp/", url) == url
    with pytest.raises(d.OAuthProblem) as e:
        d.check_resource("https://other.example/mcp", url)
    assert e.value.error == "invalid_target"


def test_pkce_s256_only():
    challenge = d.s256(VERIFIER)
    d.check_pkce_challenge(challenge, "S256")
    with pytest.raises(d.OAuthProblem):
        d.check_pkce_challenge(challenge, "plain")
    with pytest.raises(d.OAuthProblem):
        d.check_pkce_challenge(challenge, None)
    with pytest.raises(d.OAuthProblem):
        d.check_pkce_challenge(None, "S256")
    assert d.verify_pkce(VERIFIER, challenge)
    assert not d.verify_pkce(VERIFIER + "x", challenge)
    assert not d.verify_pkce("short", d.s256("short"))
    assert not d.verify_pkce(None, challenge)


def test_rfc7636_example():
    assert d.s256("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_only_admin_roles_may_connect():
    assert d.may_connect(Role.SUPERROOT)
    assert d.may_connect(Role.ADMIN)
    assert d.may_connect(Role.ASSISTANT_ADMIN)
    assert not d.may_connect(Role.SURVEYOR)


def test_expiry():
    now = datetime.now(UTC)
    assert d.is_expired(now, now)
    assert not d.is_expired(now + timedelta(seconds=1), now)


def test_add_query_keeps_existing_params():
    url = d.add_query("https://a.example/cb?x=1", {"code": "c d", "state": None})
    assert url == "https://a.example/cb?x=1&code=c+d"
