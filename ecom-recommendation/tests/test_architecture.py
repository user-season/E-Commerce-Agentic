"""Regression checks for module responsibilities and dependency direction."""

import ast
from pathlib import Path

APP = Path(__file__).parents[1] / "app"


def test_versioned_router_only_composes_endpoint_routers():
    module = ast.parse((APP / "representation/api/v1/routes.py").read_text(encoding="utf-8"))
    assert not any(isinstance(node, (ast.FunctionDef, ast.ClassDef)) for node in module.body)


def test_application_does_not_import_outer_layers():
    for path in (APP / "application").rglob("*.py"):
        module = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(module):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith(
                    ("fastapi", "sklearn", "app.infrastructure", "app.representation")
                ), str(path)


def test_http_endpoints_do_not_construct_stores_or_run_ml():
    endpoint_dir = APP / "representation/api/v1/endpoints"
    for path in endpoint_dir.glob("*.py"):
        module = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(module):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith(
                    ("sklearn", "app.infrastructure", "app.core.config")
                ), str(path)
