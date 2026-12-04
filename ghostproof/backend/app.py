"""GhostProof Backend: six JSON operations over the shared engine (Requirements 14, 15, 16, 20.3, 20.4).

Runs as one process with one worker (the Run slot is process-local); see render.yaml for the start command.

Environment:
    GHOSTPROOF_ALLOWED_ORIGINS  comma-separated CORS origins (default: none). Browser access only. It is not
                                an authorization or execution-safety control (14.9).
    GHOSTPROOF_SOURCE_REVISION  Evaluated_Source_Revision (falls back to RENDER_GIT_COMMIT, then "unknown").
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Path as PathParam, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from ghostproof.backend.controller import Busy, RunController
from ghostproof.backend.memory import MemoryEvidence
from ghostproof.engine import config, runner
from ghostproof.engine.registry import FixtureRegistry

API = "/api/v1"
FIXTURE_ID_PATTERN = r"^[a-z][a-z0-9_-]{1,63}$"
RUN_ID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"


class ErrorBody(BaseModel):
    error_code: str
    message: str


class BusyBody(ErrorBody):
    active_run_id: str


class RunRequest(BaseModel):
    """Exactly one field. Any other field is rejected (14.1, 14.3)."""
    model_config = ConfigDict(extra="forbid")
    fixture_id: str = Field(pattern=FIXTURE_ID_PATTERN)


class RunStarted(BaseModel):
    run_id: str
    status: str


class RunStatus(BaseModel):
    status: str
    finished_executions: int
    planned_executions: int
    reason: str | None = None
    error_code: str | None = None


class Health(BaseModel):
    version: str
    evaluated_source_revision: str


class FixtureSummary(BaseModel):
    fixture_id: str
    title: str
    description: str
    requirement_ids: list[str]


class FixtureDetail(BaseModel):
    requirements: list[dict[str, str]]
    symbol_associations: list[dict[str, Any]]
    controlled_challenge_description: str
    production_code_sources: dict[str, str]
    scenario_test_sources: dict[str, dict[str, str]]


def _allowed_origins() -> list[str]:
    raw = os.environ.get("GHOSTPROOF_ALLOWED_ORIGINS", "")
    return [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]


def source_revision() -> str:
    return os.environ.get("GHOSTPROOF_SOURCE_REVISION") or os.environ.get("RENDER_GIT_COMMIT") or "unknown"


def remove_stale_run_dirs(root: str | None = None) -> int:
    """Remove leftover ``gp-*`` Disposable_Copy directories from an earlier process (startup only)."""
    base = Path(root or tempfile.gettempdir())
    n = 0
    for p in base.glob("gp-*"):
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
            n += 1
    return n


def _err(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"error_code": code, "message": message}, status_code=status, headers=headers)


R404 = {404: {"model": ErrorBody}}
R422 = {422: {"model": ErrorBody}}


def create_app(
    controller: RunController | None = None,
    registry: FixtureRegistry | None = None,
    *,
    cleanup_stale: bool = False,
    origins: list[str] | None = None,
) -> FastAPI:
    registry = registry or FixtureRegistry()
    fixtures, _ = registry.load_all()   # server-side allowlist (14.2); re-verified at every Run start
    if controller is None:
        memory = MemoryEvidence()
        runner.on_spawn = memory.on_spawn   # lets the Backend verify that each pytest child is in the measured cgroup
        controller = RunController(evaluated_source_revision=source_revision(),
                                   environment_label=os.environ.get("GHOSTPROOF_ENVIRONMENT_LABEL", "hosted"), memory=memory)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if cleanup_stale:
            remove_stale_run_dirs()
        yield

    app = FastAPI(title="GhostProof Backend", version=config.ENGINE_VERSION, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.add_middleware(CORSMiddleware, allow_origins=_allowed_origins() if origins is None else origins,
                       allow_methods=["GET", "POST", "OPTIONS"], allow_headers=[], allow_credentials=False,
                       expose_headers=["Content-Disposition"])
    app.state.controller, app.state.fixtures = controller, fixtures

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", ()) if p != "body") or "request"
        return _err(422, "validation_error", f"invalid request: {where}: {first.get('type', 'invalid')}")

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return _err(404, "not_found", "not found")
        if exc.status_code == 405:
            return _err(405, "method_not_allowed", "method not allowed", {"Allow": "GET, POST, OPTIONS"})
        return _err(exc.status_code, "internal_error" if exc.status_code >= 500 else "validation_error", "request failed")

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        return _err(500, "internal_error", "internal error")

    @app.get(f"{API}/health", response_model=Health)
    def health() -> Health:
        return Health(version=config.ENGINE_VERSION, evaluated_source_revision=source_revision())

    @app.get(f"{API}/fixtures", response_model=list[FixtureSummary])
    def list_fixtures() -> list[FixtureSummary]:
        return [FixtureSummary(fixture_id=f.fixture_id, title=f.manifest.title, description=f.manifest.description,
                               requirement_ids=[r.id for r in f.manifest.requirements])
                for _, f in sorted(app.state.fixtures.items())]

    @app.get(f"{API}/fixtures/{{fixture_id}}", response_model=FixtureDetail, responses=R404)
    def fixture_detail(fixture_id: str) -> FixtureDetail | JSONResponse:
        f = app.state.fixtures.get(fixture_id)
        if f is None:
            return _err(404, "not_found", "fixture not found")
        m = f.manifest

        def text(rel: str) -> str:   # strict UTF-8: decoding the JSON string returns the exact file bytes (K3)
            return f.read(rel).decode("utf-8")

        return FixtureDetail(
            requirements=[{"id": r.id, "text": r.text} for r in m.requirements],
            symbol_associations=[{"requirement_id": a.requirement_id, "symbols": list(a.symbols)} for a in m.symbol_associations],
            controlled_challenge_description=m.controlled_challenges[0].description,
            production_code_sources={p: text(p) for p in m.production_files},
            scenario_test_sources={s.name: {p: text(p) for p in s.test_files} for s in m.scenarios})

    @app.post(f"{API}/runs", status_code=202, response_model=RunStarted, responses={409: {"model": BusyBody}, **R404, **R422})
    def start_run(body: RunRequest) -> RunStarted | JSONResponse:
        if body.fixture_id not in app.state.fixtures:
            return _err(404, "not_found", "fixture not found")
        try:
            run_id = app.state.controller.start(body.fixture_id)
        except Busy as exc:
            return JSONResponse({"error_code": "busy", "message": "another verification is running",
                                 "active_run_id": exc.active_run_id}, status_code=409)
        return RunStarted(run_id=run_id, status="running")

    @app.get(f"{API}/runs/{{run_id}}", response_model=RunStatus, response_model_exclude_none=True, responses={**R404, **R422})
    def run_status(run_id: str = PathParam(pattern=RUN_ID_PATTERN)) -> dict | JSONResponse:
        st = app.state.controller.status(run_id)
        return st if st is not None else _err(404, "not_found", "run not found")

    @app.get(f"{API}/runs/{{run_id}}/report", responses={200: {"content": {"application/json": {}}}, **R404, **R422})
    def run_report(run_id: str = PathParam(pattern=RUN_ID_PATTERN)) -> Response:
        data = app.state.controller.report(run_id)
        if data is None:
            return _err(404, "not_found", "report not found")
        return Response(data, media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="ghostproof-report-{run_id}.json"'})

    return app


app = create_app(cleanup_stale=True)


def openapi_text() -> str:
    """OpenAPI document of the six operations as committed in contracts/openapi.json (16.7)."""
    schema = create_app(controller=RunController(), cleanup_stale=False).openapi()
    return json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
