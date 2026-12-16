from tests.conftest import auth


def test_login_me_logout(client, make_user):
    make_user("admin", username="ada", password="secret123")
    r = client.post("/v1/auth/login", json={"username": "ada", "password": "secret123"})
    assert r.status_code == 200
    token = r.json()["token"]
    assert "users.manage_surveyors" in r.json()["allowed_actions"]
    assert client.get("/v1/auth/me", headers=auth(token)).json()["user"]["username"] == "ada"
    assert client.post("/v1/auth/logout", headers=auth(token)).status_code == 204
    assert client.get("/v1/auth/me", headers=auth(token)).status_code == 401


def test_error_shape_and_lockout(client, make_user):
    make_user("surveyor", username="sam", password="secret123")
    for _ in range(5):
        r = client.post("/v1/auth/login", json={"username": "sam", "password": "wrong"})
    assert r.status_code == 401
    body = r.json()["error"]
    assert set(body) == {"code", "message", "details", "request_id"}
    r = client.post("/v1/auth/login", json={"username": "sam", "password": "secret123"})
    assert r.status_code == 423


def test_all_admin_roles_manage_surveyors(client, make_user):
    for role in ("superroot", "admin", "assistant_admin"):
        _, tok = make_user(role)
        r = client.post("/v1/users", headers=auth(tok), json={
            "username": f"s-{role}", "full_name": "S", "role": "surveyor", "password": "abc12345"})
        assert r.status_code == 201, r.text
        uid = r.json()["id"]
        assert client.patch(f"/v1/users/{uid}", headers=auth(tok),
                            json={"full_name": "New"}).json()["full_name"] == "New"
        assert client.post(f"/v1/users/{uid}/deactivate", headers=auth(tok)).status_code == 200
        assert client.delete(f"/v1/users/{uid}", headers=auth(tok)).status_code == 204


def test_role_boundaries(client, make_user):
    root, _ = make_user("superroot")
    _, asst = make_user("assistant_admin")
    _, adm = make_user("admin")
    _, sv = make_user("surveyor")
    # Every admin role creates every non-superroot role.
    for who, tok in (("asst", asst), ("adm", adm)):
        for role in ("admin", "assistant_admin", "surveyor"):
            body = {"username": f"{who}-{role}".replace("_", "-"), "full_name": "X", "role": role,
                    "password": "abc12345"}
            assert client.post("/v1/users", headers=auth(tok), json=body).status_code == 201
    # Nobody creates or manages a superroot through the API; surveyors manage nobody.
    body = {"username": "x-root", "full_name": "X", "role": "superroot", "password": "abc12345"}
    assert client.post("/v1/users", headers=auth(adm), json=body).status_code == 403
    assert client.post(f"/v1/users/{root.id}/reset-password", headers=auth(asst),
                       json={"new_password": "abc12345"}).status_code == 403
    assert client.get("/v1/users", headers=auth(sv)).status_code == 403


def test_assistant_admin_resets_admin_password(client, make_user):
    target, _ = make_user("admin", username="boss", password="old12345")
    _, asst = make_user("assistant_admin")
    r = client.post(f"/v1/users/{target.id}/reset-password", headers=auth(asst),
                    json={"new_password": "temp9876"})
    assert r.status_code == 204
    login = client.post("/v1/auth/login", json={"username": "boss", "password": "temp9876"}).json()
    assert login["user"]["must_change_password"] is True
    tok = login["token"]
    assert client.post("/v1/auth/change-password", headers=auth(tok), json={
        "current_password": "temp9876", "new_password": "fresh4321"}).status_code == 204
    assert client.get("/v1/auth/me", headers=auth(tok)).json()["user"]["must_change_password"] is False


def test_deactivated_user_session_revoked(client, make_user):
    _, adm = make_user("admin")
    sv, svtok = make_user("surveyor")
    client.post(f"/v1/users/{sv.id}/deactivate", headers=auth(adm))
    assert client.get("/v1/auth/me", headers=auth(svtok)).status_code == 401


def test_pagination(client, make_user):
    _, adm = make_user("admin")
    for i in range(5):
        client.post("/v1/users", headers=auth(adm), json={
            "username": f"p{i}x", "full_name": "P", "role": "surveyor", "password": "abc12345"})
    r = client.get("/v1/users?role=surveyor&limit=2", headers=auth(adm)).json()
    assert len(r["items"]) == 2 and r["next_cursor"]
    r2 = client.get(f"/v1/users?role=surveyor&limit=10&cursor={r['next_cursor']}",
                    headers=auth(adm)).json()
    assert len(r2["items"]) == 3 and r2["next_cursor"] is None
