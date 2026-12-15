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
    else:
        sys.exit("usage: python -m app.cli bootstrap")


if __name__ == "__main__":
    main()
