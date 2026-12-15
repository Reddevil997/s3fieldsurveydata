"""Operational commands: python -m app.cli bootstrap"""

import sys

from app.core.config import get_settings
from app.core.db import session_factory
from app.modules.identity.service import IdentityService


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "bootstrap":
        cfg = get_settings()
        if not cfg.bootstrap_password:
            sys.exit("Set FS_BOOTSTRAP_PASSWORD")
        with session_factory()() as s:
            created = IdentityService(s, cfg).bootstrap_superroot(cfg.bootstrap_username,
                                                                  cfg.bootstrap_password)
        print("superroot created" if created else "superroot already exists")
    elif cmd == "init-jobs":
        # Apply the Procrastinate job-queue schema once (idempotent).
        from sqlalchemy import text

        from app.core.db import get_engine
        from app.jobs.app import app as jobs_app

        with get_engine().connect() as c:
            exists = c.execute(text("select to_regclass('procrastinate_jobs')")).scalar()
        if exists:
            print("job schema already present")
        else:
            with jobs_app.open():
                jobs_app.schema_manager.apply_schema()
            print("job schema applied")
    else:
        sys.exit("usage: python -m app.cli bootstrap|init-jobs")


if __name__ == "__main__":
    main()
