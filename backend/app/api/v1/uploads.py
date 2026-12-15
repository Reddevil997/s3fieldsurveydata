"""Uploads (resumable, chunked) and permission-checked file downloads."""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.files import domain
from app.modules.files import schemas as s
from app.modules.files.service import FilesService

router = APIRouter(tags=["files"])


async def raw_body(request: Request) -> bytes:
    return await request.body()


@router.post("/uploads", response_model=s.UploadOut, status_code=status.HTTP_201_CREATED)
def start_upload(body: s.StartUploadRequest, response: Response, actor: ActorDep,
                 session: SessionDep, settings: SettingsDep):
    out, created = FilesService(session, settings).start_upload(actor, body.model_dump())
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.get("/uploads/{upload_id}", response_model=s.UploadOut)
def get_upload(upload_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return FilesService(session, settings).get_upload(actor, upload_id)


@router.put("/uploads/{upload_id}", response_model=s.ChunkOut)
def put_chunk(upload_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep,
              data: Annotated[bytes, Depends(raw_body)], offset: int = Query(ge=0)):
    return FilesService(session, settings).put_chunk(actor, upload_id, offset, data)


@router.post("/uploads/{upload_id}/complete", response_model=s.CompleteOut)
def complete_upload(upload_id: uuid.UUID, actor: ActorDep, session: SessionDep,
                    settings: SettingsDep):
    return FilesService(session, settings).complete(actor, upload_id)


@router.get("/files/{file_id}", response_model=s.FileOut)
def get_file(file_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return FilesService(session, settings).get_file(actor, file_id)


@router.get("/files/{file_id}/url", response_model=s.FileUrlOut)
def file_url(file_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return FilesService(session, settings).download_url(actor, file_id)


@router.get("/files/{file_id}/download", response_class=StreamingResponse,
            responses={200: {"content": {"application/octet-stream": {}}}, 206: {}, 416: {}})
def download(file_id: uuid.UUID, request: Request, session: SessionDep, settings: SettingsDep,
             token: str = Query(min_length=10, max_length=200)):
    """Signed-link download (no bearer token, so <audio>/<img> can use it). Supports one byte
    range, which iPhone Safari requires for audio playback."""
    svc = FilesService(session, settings)
    f = svc.open_signed(file_id, token)
    size = f.size_bytes
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(f.filename)}",
        "Cache-Control": "private, max-age=300",
    }
    try:
        rng = domain.parse_range(request.headers.get("range"), size)
    except ValueError:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
    start, end = rng if rng else (0, size - 1)
    headers["Content-Length"] = str(end - start + 1)
    code = 200
    if rng:
        code = 206
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    if size == 0:
        return Response(status_code=200, headers=headers, media_type=f.content_type)
    return StreamingResponse(svc.stream(f, start, end), status_code=code, headers=headers,
                             media_type=f.content_type)
