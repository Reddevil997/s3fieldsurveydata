import uuid

from tests.conftest import auth


def upload(client, token, data: bytes, purpose="attachment", content_type="image/jpeg",
           filename="photo.jpg", chunk=None):
    """Run the full resumable flow; returns file_id."""
    cid = str(uuid.uuid4())
    r = client.post("/v1/uploads", headers=auth(token), json={
        "client_id": cid, "filename": filename, "content_type": content_type,
        "total_bytes": len(data), "purpose": purpose})
    assert r.status_code == 201, r.text
    up = r.json()
    chunk = chunk or up["chunk_bytes"]
    off = 0
    while off < len(data):
        part = data[off:off + chunk]
        r = client.put(f"/v1/uploads/{up['upload_id']}?offset={off}", headers={
            **auth(token), "Content-Type": "application/octet-stream"}, content=part)
        assert r.status_code == 200, r.text
        off = r.json()["received_bytes"]
    r = client.post(f"/v1/uploads/{up['upload_id']}/complete", headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["file_id"]


def test_chunked_upload_resume_and_download(client, make_user):
    _, tok = make_user("surveyor")
    data = bytes(range(256)) * 40  # 10240 bytes
    cid = str(uuid.uuid4())
    body = {"client_id": cid, "filename": "../rec.webm", "content_type": "audio/webm",
            "total_bytes": len(data), "purpose": "recording"}
    r = client.post("/v1/uploads", headers=auth(tok), json=body)
    assert r.status_code == 201
    up = r.json()
    assert up["received_bytes"] == 0 and up["chunk_bytes"] > 0
    # idempotent start
    r = client.post("/v1/uploads", headers=auth(tok), json=body)
    assert r.status_code == 200 and r.json()["upload_id"] == up["upload_id"]
    uid = up["upload_id"]
    h = {**auth(tok), "Content-Type": "application/octet-stream"}
    assert client.put(f"/v1/uploads/{uid}?offset=0", headers=h, content=data[:4000]).json() == {
        "received_bytes": 4000}
    # a repeated (already received) chunk is refused with the current offset so the client resumes
    r = client.put(f"/v1/uploads/{uid}?offset=0", headers=h, content=data[:4000])
    assert r.status_code == 409
    assert r.json()["error"]["details"] == [{"field": "received_bytes", "issue": "4000"}]
    assert client.get(f"/v1/uploads/{uid}", headers=auth(tok)).json()["received_bytes"] == 4000
    # completing early is refused
    assert client.post(f"/v1/uploads/{uid}/complete", headers=auth(tok)).status_code == 409
    client.put(f"/v1/uploads/{uid}?offset=4000", headers=h, content=data[4000:])
    r = client.post(f"/v1/uploads/{uid}/complete", headers=auth(tok))
    file_id = r.json()["file_id"]
    # complete is idempotent
    assert client.post(f"/v1/uploads/{uid}/complete", headers=auth(tok)).json()["file_id"] == file_id
    meta = client.get(f"/v1/files/{file_id}", headers=auth(tok)).json()
    assert meta["filename"] == "rec.webm" and meta["size_bytes"] == len(data)

    link = client.get(f"/v1/files/{file_id}/url", headers=auth(tok)).json()
    path = link["url"].split("://", 1)[1].split("/", 1)[1]
    r = client.get("/" + path)
    assert r.status_code == 200 and r.content == data
    assert r.headers["content-type"].startswith("audio/webm")
    r = client.get("/" + path, headers={"Range": "bytes=100-199"})
    assert r.status_code == 206 and r.content == data[100:200]
    assert r.headers["content-range"] == f"bytes 100-199/{len(data)}"
    assert client.get("/" + path, headers={"Range": "bytes=99999-"}).status_code == 416
    # tampered token
    assert client.get("/" + path[:-2] + "00").status_code == 403


def test_upload_validation_and_ownership(client, make_user):
    _, tok = make_user("surveyor")
    _, other = make_user("surveyor")
    _, adm = make_user("admin")
    r = client.post("/v1/uploads", headers=auth(tok), json={
        "client_id": str(uuid.uuid4()), "filename": "x.exe", "content_type": "application/x-msdownload",
        "total_bytes": 10**12, "purpose": "attachment"})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert fields == {"content_type", "total_bytes"}

    file_id = upload(client, tok, b"hello world", chunk=4)
    # another surveyor cannot read it or its upload; an admin can
    assert client.get(f"/v1/files/{file_id}/url", headers=auth(other)).status_code == 403
    assert client.get(f"/v1/files/{file_id}/url", headers=auth(adm)).status_code == 200


def test_oversized_chunk_rejected(client, make_user):
    _, tok = make_user("surveyor")
    r = client.post("/v1/uploads", headers=auth(tok), json={
        "client_id": str(uuid.uuid4()), "filename": "a.txt", "content_type": "text/plain",
        "total_bytes": 5, "purpose": "document"})
    uid = r.json()["upload_id"]
    r = client.put(f"/v1/uploads/{uid}?offset=0", headers={**auth(tok), "Content-Type": "application/octet-stream"},
                   content=b"123456")
    assert r.status_code == 422
