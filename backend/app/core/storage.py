"""Binary storage for uploads, recordings, attachments, documents and exports.

Two backends behind one interface, chosen by `FS_STORAGE_BACKEND`:
- `s3`: any S3-compatible store (MinIO in the Docker stack) via boto3.
- `local`: a directory on disk (tests and single-machine installs).

Chunked uploads write each chunk as a staging object (`staging/<upload_id>/<offset>`); `assemble`
concatenates them into the final object and returns its SHA-256. Downloads are always proxied
through the API (`/v1/files/{id}/content` with a signed, short-lived link), so the object store
never has to be reachable from phones.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import shutil
import tempfile
import time
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO, Protocol

from app.core.config import Settings, get_settings

READ_BLOCK = 1024 * 1024


class Storage(Protocol):
    def put(self, key: str, data: bytes | BinaryIO, content_type: str) -> None: ...
    def put_chunk(self, upload_id: str, offset: int, data: bytes) -> None: ...
    def staged_offsets(self, upload_id: str) -> list[int]: ...
    def assemble(self, upload_id: str, offsets: list[int], key: str, content_type: str) -> str: ...
    def discard_staging(self, upload_id: str, offsets: list[int]) -> None: ...
    def read(self, key: str) -> bytes: ...
    def iter_range(self, key: str, start: int, end: int) -> Iterator[bytes]: ...
    def delete(self, key: str) -> None: ...


def staging_key(upload_id: str, offset: int) -> str:
    return f"staging/{upload_id}/{offset:015d}"


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("storage key escapes the storage root")
        return p

    def put(self, key: str, data: bytes | BinaryIO, content_type: str) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".part")
        with open(tmp, "wb") as f:
            if isinstance(data, bytes | bytearray):
                f.write(data)
            else:
                shutil.copyfileobj(data, f, READ_BLOCK)
        os.replace(tmp, p)

    def put_chunk(self, upload_id: str, offset: int, data: bytes) -> None:
        self.put(staging_key(upload_id, offset), data, "application/octet-stream")

    def staged_offsets(self, upload_id: str) -> list[int]:
        d = self._path(f"staging/{upload_id}")
        if not d.is_dir():
            return []
        return sorted(int(p.name) for p in d.iterdir() if p.name.isdigit())

    def assemble(self, upload_id: str, offsets: list[int], key: str, content_type: str) -> str:
        digest = hashlib.sha256()
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".part")
        with open(tmp, "wb") as out:
            for off in sorted(offsets):
                with open(self._path(staging_key(upload_id, off)), "rb") as f:
                    while block := f.read(READ_BLOCK):
                        digest.update(block)
                        out.write(block)
        os.replace(tmp, p)
        self.discard_staging(upload_id, offsets)
        return digest.hexdigest()

    def discard_staging(self, upload_id: str, offsets: list[int]) -> None:
        shutil.rmtree(self._path(f"staging/{upload_id}"), ignore_errors=True)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def iter_range(self, key: str, start: int, end: int) -> Iterator[bytes]:
        with open(self._path(key), "rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                block = f.read(min(READ_BLOCK, remaining))
                if not block:
                    break
                remaining -= len(block)
                yield block

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3Storage:
    def __init__(self, cfg: Settings):
        import boto3
        from botocore.config import Config

        self.bucket = cfg.s3_bucket
        self.client = boto3.client(
            "s3", endpoint_url=cfg.s3_endpoint_url or None, aws_access_key_id=cfg.s3_access_key,
            aws_secret_access_key=cfg.s3_secret_key, region_name=cfg.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        self._bucket_ready = False

    def _ensure_bucket(self) -> None:
        if self._bucket_ready:
            return
        from botocore.exceptions import ClientError

        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.client.create_bucket(Bucket=self.bucket)
        self._bucket_ready = True

    def put(self, key: str, data: bytes | BinaryIO, content_type: str) -> None:
        self._ensure_bucket()
        if isinstance(data, bytes | bytearray):
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        else:
            self.client.upload_fileobj(data, self.bucket, key, ExtraArgs={"ContentType": content_type})

    def put_chunk(self, upload_id: str, offset: int, data: bytes) -> None:
        self.put(staging_key(upload_id, offset), data, "application/octet-stream")

    def staged_offsets(self, upload_id: str) -> list[int]:
        offsets: list[int] = []
        for page in self.client.get_paginator("list_objects_v2").paginate(
                Bucket=self.bucket, Prefix=f"staging/{upload_id}/"):
            offsets += [int(o["Key"].rsplit("/", 1)[1]) for o in page.get("Contents", [])]
        return sorted(offsets)

    def assemble(self, upload_id: str, offsets: list[int], key: str, content_type: str) -> str:
        digest = hashlib.sha256()
        with tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024) as buf:
            for off in sorted(offsets):
                body = self.client.get_object(Bucket=self.bucket, Key=staging_key(upload_id, off))["Body"]
                for block in body.iter_chunks(READ_BLOCK):
                    digest.update(block)
                    buf.write(block)
            buf.seek(0)
            self.put(key, buf, content_type)
        self.discard_staging(upload_id, offsets)
        return digest.hexdigest()

    def discard_staging(self, upload_id: str, offsets: list[int]) -> None:
        keys = [{"Key": staging_key(upload_id, off)} for off in offsets]
        for i in range(0, len(keys), 1000):
            self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": keys[i:i + 1000]})

    def read(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def iter_range(self, key: str, start: int, end: int) -> Iterator[bytes]:
        body = self.client.get_object(Bucket=self.bucket, Key=key, Range=f"bytes={start}-{end}")["Body"]
        yield from body.iter_chunks(READ_BLOCK)

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)


def build_storage(cfg: Settings) -> Storage:
    if cfg.storage_backend == "local":
        return LocalStorage(cfg.local_storage_dir)
    if cfg.storage_backend == "s3":
        return S3Storage(cfg)
    raise ValueError(f"Unknown FS_STORAGE_BACKEND {cfg.storage_backend!r} (use 's3' or 'local')")


@lru_cache
def get_storage() -> Storage:
    return build_storage(get_settings())


# ---- signed download links ------------------------------------------------------------------

def _signing_key(cfg: Settings) -> bytes:
    secret = cfg.file_url_secret or f"{cfg.s3_secret_key}|{cfg.database_url}"
    return hashlib.sha256(secret.encode()).digest()


def sign_file_link(cfg: Settings, file_id: str, expires_at: int) -> str:
    msg = f"{file_id}|{expires_at}".encode()
    return hmac.new(_signing_key(cfg), msg, hashlib.sha256).hexdigest()


def verify_file_link(cfg: Settings, file_id: str, expires_at: int, signature: str) -> bool:
    if expires_at < int(time.time()):
        return False
    return hmac.compare_digest(sign_file_link(cfg, file_id, expires_at), signature)
