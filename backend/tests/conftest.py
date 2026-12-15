"""Shared fixtures.

Integration tests run against a real PostgreSQL + PostGIS database named by FS_TEST_DATABASE_URL
(default: the local docker-compose database, database `fieldsurvey_test`). The schema is built
with Alembic once per session and every table is truncated between tests.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

TEST_DB = os.environ.get(
    "FS_TEST_DATABASE_URL", "postgresql+psycopg://postgres:pg@localhost:5432/fieldsurvey_test"
)
os.environ["FS_DATABASE_URL"] = TEST_DB
os.environ.setdefault("FS_STORAGE_BACKEND", "local")
os.environ.setdefault("FS_LOCAL_STORAGE_DIR", "/tmp/fieldsurvey-test-files")


@pytest.fixture(scope="session")
def migrated_db():
    admin_url = TEST_DB.rsplit("/", 1)[0] + "/postgres"
    name = TEST_DB.rsplit("/", 1)[1]
    eng = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        c.execute(text(f'CREATE DATABASE "{name}"'))
    eng.dispose()
    from alembic import command
    from alembic.config import Config

    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "migrations"))
    command.upgrade(cfg, "head")
    yield TEST_DB


@pytest.fixture
def db(migrated_db):
    import app.models  # noqa: F401
    from app.core.db import Base, get_engine, session_factory

    eng = get_engine()
    with eng.begin() as c:
        names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        c.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    s = session_factory()()
    yield s
    s.close()


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import create_app

    return TestClient(create_app())


@pytest.fixture
def make_user(db):
    """Create a user directly (bypassing permissions) and return (user, token)."""
    from app.core.config import get_settings
    from app.core.security import hash_password
    from app.models.identity import User
    from app.modules.identity.domain import Role
    from app.modules.identity.service import IdentityService

    def _make(role: str = "surveyor", username: str | None = None, password: str = "pass1234!"):
        username = username or f"{role[:4]}-{uuid.uuid4().hex[:6]}"
        u = User(username=username, full_name=username.title(), role=Role(role),
                 password_hash=hash_password(password), must_change_password=False)
        db.add(u)
        db.commit()
        out = IdentityService(db, get_settings()).login(username, password)
        return u, out["token"]

    return _make


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
