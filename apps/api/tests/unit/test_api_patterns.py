"""FastAPI patterns this codebase keeps, checked on the source tree.

Rules and reasons are in .claude/skills/bibuilder-fastapi/SKILL.md. Import boundaries between
modules are import-linter's job, not this file's.
"""

import ast
from pathlib import Path

import pytest

import bibuilder

SRC = Path(bibuilder.__file__).parent
FILES = sorted(SRC.rglob("*.py"))
ERRORS_FILE = SRC / "core" / "errors.py"
# The health probe's whole job is one SELECT 1, so its router talks to the database itself.
THIN_ROUTER_EXEMPT = {SRC / "modules" / "health" / "_router.py"}

ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "api_route"}
SESSION_WORK = {"execute", "scalar", "scalars", "commit", "flush", "add", "delete", "refresh"}
PYDANTIC_V1_METHODS = {"parse_obj", "parse_raw", "from_orm"}
PYDANTIC_V1_DECORATORS = {"validator", "root_validator"}


def _rel(path: Path, base: Path = SRC) -> str:
    return str(path.relative_to(base.parent))


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), filename=str(path))


def _is_route(decorator: ast.expr) -> bool:
    return (
        isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Attribute)
        and decorator.func.attr in ROUTE_METHODS
    )


def _bases_basemodel(node: ast.ClassDef) -> bool:
    names = {b.id if isinstance(b, ast.Name) else getattr(b, "attr", "") for b in node.bases}
    return "BaseModel" in names


def _violations(path: Path, base: Path = SRC) -> list[str]:
    tree = _tree(path)
    thin_router = path.name == "_router.py" and path not in THIN_ROUTER_EXEMPT
    found: list[str] = []

    def add(node: ast.AST, message: str) -> None:
        found.append(f"{_rel(path, base)}:{getattr(node, 'lineno', 0)}: {message}")

    for node in ast.walk(tree):
        if path != ERRORS_FILE and (
            (isinstance(node, ast.Name) and node.id == "HTTPException")
            or (isinstance(node, ast.Attribute) and node.attr == "HTTPException")
            or (isinstance(node, ast.alias) and node.name == "HTTPException")
        ):
            add(node, "raise ApiError from bibuilder.core.errors, not HTTPException")

        if isinstance(node, ast.FunctionDef) and any(map(_is_route, node.decorator_list)):
            add(node, f"route handler {node.name}() must be `async def`")

        if (
            isinstance(node, ast.AsyncFunctionDef)
            and any(map(_is_route, node.decorator_list))
            and node.returns is None
        ):
            add(node, f"route handler {node.name}() needs a return annotation (response model)")

        if isinstance(node, ast.Import | ast.ImportFrom):
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and node.module:
                modules.append(node.module)
            if any(m == "requests" or m.startswith("requests.") for m in modules):
                add(node, "`requests` blocks the event loop; use httpx.AsyncClient")
            if thin_router and any(
                m.startswith("sqlalchemy") and m != "sqlalchemy.ext.asyncio" for m in modules
            ):
                add(node, "routers stay thin: queries belong in the module's _service.py")

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        ):
            target, attr = node.func.value.id, node.func.attr
            if target == "time" and attr == "sleep":
                add(node, "time.sleep blocks the event loop; use asyncio.sleep")
            if thin_router and target == "session" and attr in SESSION_WORK:
                add(node, f"session.{attr}() in a router: move it to the module's _service.py")

        if isinstance(node, ast.ClassDef) and _bases_basemodel(node):
            if path.name == "_service.py":
                add(node, f"schema {node.name} belongs in _schemas.py, not _service.py")
            for item in node.body:
                if isinstance(item, ast.ClassDef) and item.name == "Config":
                    add(item, f"{node.name}: use model_config = ConfigDict(...) (Pydantic v2)")
                for deco in getattr(item, "decorator_list", []):
                    name = getattr(deco.func if isinstance(deco, ast.Call) else deco, "id", "")
                    if name in PYDANTIC_V1_DECORATORS:
                        add(deco, f"@{name} is Pydantic v1: use field_validator/model_validator")

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if attr in PYDANTIC_V1_METHODS or (attr == "dict" and not node.args):
                add(node, f".{attr}() is Pydantic v1: use model_dump/model_validate")

    return found


@pytest.mark.parametrize("path", FILES, ids=_rel)
def test_follows_api_patterns(path: Path) -> None:
    assert _violations(path) == []


def test_checker_catches_each_rule(tmp_path: Path) -> None:
    bad = tmp_path / "_router.py"
    bad.write_text(
        "import time\n"
        "import requests\n"
        "from fastapi import HTTPException\n"
        "from sqlalchemy import select\n"
        "from pydantic import BaseModel, validator\n"
        "class Out(BaseModel):\n"
        "    class Config:\n"
        "        orm_mode = True\n"
        "    @validator('x')\n"
        "    def check(cls, v): return v\n"
        "@router.get('')\n"
        "def sync_route(session):\n"
        "    time.sleep(1)\n"
        "    session.commit()\n"
        "    return Out().dict()\n"
        "@router.get('/a')\n"
        "async def no_annotation():\n"
        "    raise HTTPException(404)\n"
    )
    messages = "\n".join(_violations(bad, base=tmp_path))
    for expected in (
        "ApiError",
        "must be `async def`",
        "return annotation",
        "`requests`",
        "routers stay thin",
        "time.sleep",
        "session.commit()",
        "model_config",
        "@validator",
        ".dict()",
    ):
        assert expected in messages
