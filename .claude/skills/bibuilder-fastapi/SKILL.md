---
name: bibuilder-fastapi
description: FastAPI patterns of this repository's API (apps/api) - module layout, thin async routers, services that own the transaction, Pydantic v2 schemas, ApiError, async SQLAlchemy, tests. Must be loaded before editing any Python file under apps/api; a hook blocks the edit until it is.
---

# FastAPI patterns for apps/api

The API is one FastAPI app, modular inside (`docs/foundations.md` §4 and §10 are the authority;
this skill only says how the code applies them). A PreToolUse hook blocks edits under `apps/api`
until this skill is loaded, and a PostToolUse hook runs ruff, import-linter, mypy, the nearest
tests and `tests/unit/test_api_patterns.py` after each edit. A failure there means: redo the
change so it follows these patterns. Never weaken a check or the pattern test to get past it.

## Layout

```
src/bibuilder/
  main.py                 app factory: routers, error handlers
  core/                   config, db, errors; imports no module
  modules/<name>/
    __init__.py           the module's public surface (router + the few functions others need)
    _router.py            HTTP only
    _schemas.py           Pydantic request/response models
    _service.py           use cases: queries, rules, commit
    _models.py            SQLAlchemy models
    _<other>.py           private helpers (e.g. dashboards/_layout.py)
```

- Files starting with `_` are private to their module. Another module imports only from
  `bibuilder.modules.<name>` (its `__init__`), never `bibuilder.modules.<name>._service`.
  import-linter enforces this, and layers `main -> modules -> core`.
- Only `modules/llm` imports the provider SDKs (groq, google).
- Read another module's table without its private model through a lightweight
  `sqlalchemy.table(...)`, as `dashboards/_service.py` does for connections, or ask the module's
  `__init__` for a function.

## Routers (`_router.py`)

- Every handler is `async def`, takes typed parameters, and has a return annotation that is the
  response model: `async def get_dashboard(dashboard_id: int, session: Session) -> DashboardDetail`.
- Session dependency: `Session = Annotated[AsyncSession, Depends(get_session)]`.
- Set `status_code=status.HTTP_201_CREATED` / `HTTP_204_NO_CONTENT` on the decorator.
- The body is one call into `_service`: no `select`, no `session.execute/commit/add` here.
  (Exception: the health probe's `SELECT 1`.)

## Services (`_service.py`)

- `async def verb(session: AsyncSession, ...) -> Schema`: the service loads, checks the rules,
  writes, and calls `await session.commit()` itself. Routers never commit.
- Use SQLAlchemy 2 style: `select(...)`, `await session.execute(...)`, `session.get(...)`,
  `with_for_update=True` when a later write depends on what was read.
- Turn `IntegrityError` from unique constraints into an `ApiError` (e.g. `dashboard_name_taken`).
- Return Pydantic schemas built with `Schema.model_validate(obj)` or explicit fields, not ORM
  objects. No `BaseModel` classes in `_service.py`.

## Errors

- Raise `ApiError(status.HTTP_4xx, "snake_case_code", "Sentence shown to the user.")` from
  `bibuilder.core.errors`. Never `HTTPException` directly.
- The body is `{"detail": {"code", "message", ...extra}}`; `extra` adds fields named for the
  code, such as `dashboards` on `connection_in_use`. The web reads `code`, shows `message`.
- Factor repeated errors into small private functions (`_name_taken(name) -> ApiError`).

## Schemas (`_schemas.py`)

- Pydantic v2 only: `model_config = ConfigDict(...)`, `field_validator` / `model_validator`,
  `model_dump()` / `model_validate()`. No `class Config`, `@validator`, `.dict()`,
  `parse_obj`, `from_orm`.
- Constrain inputs in the type: `Annotated[str, StringConstraints(strip_whitespace=True,
  min_length=1, max_length=120)]`, `Field(ge=..., le=...)`. Name them `XCreate`, `XRename`,
  `XOut`, `XList`, `XDetail`.
- Limits shared with the service live here as constants (e.g. `MAX_CHARTS`).

## Async rules

- Nothing blocking in the event loop: no `requests` (use `httpx.AsyncClient`), no `time.sleep`
  (use `asyncio.sleep`), no sync DB drivers.
- Queries against user databases go through `connections.run_query`, after `sqlguard.guard`.

## Tests

- `tests/api/test_<module>.py`: endpoint behaviour through httpx `AsyncClient` (fixtures in
  `tests/conftest.py`), asserting status code and the `detail.code`.
- `tests/unit/test_<thing>.py`: pure functions (layout, guard, crypto, ...).
- Each acceptance criterion gets a test, error paths included.
- Run everything through `bin/dev`: `bin/dev test api [path]`, `bin/dev lint api`,
  `bin/dev typecheck api`, `bin/dev fmt api`.

## Style

ruff (line length 100, `E,F,I,B,UP,SIM,RUF,ASYNC`) and mypy `--strict` with the Pydantic plugin.
Type everything; prefer `X | None`, `collections.abc` types and `Annotated` dependencies.
