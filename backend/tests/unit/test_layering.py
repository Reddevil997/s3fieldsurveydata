"""Architecture guard: domain modules stay free of web and persistence frameworks."""

import ast
import pathlib

FORBIDDEN = ("fastapi", "sqlalchemy", "geoalchemy2", "starlette", "app.models", "mcp")
ROOT = pathlib.Path(__file__).resolve().parents[2] / "app" / "modules"


def test_domain_modules_are_framework_free():
    offenders = []
    for f in ROOT.glob("*/domain.py"):
        tree = ast.parse(f.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            offenders += [f"{f.parent.name}: {n}" for n in names if n.startswith(FORBIDDEN)]
    assert offenders == []


def test_routers_do_not_touch_repositories_or_models():
    api = ROOT.parent / "api" / "v1"
    offenders = []
    for f in api.glob("*.py"):
        src = f.read_text()
        if ".repository" in src or "app.models" in src:
            offenders.append(f.name)
    assert offenders == []
