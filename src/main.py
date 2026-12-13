from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import documents, projects, sessions, tz
from .config import get_settings
from .db import init_db
from .schemas import HealthRead
from .services.llm import get_provider


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


settings = get_settings()
_configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    logger.info(
        "app_started env=%s provider=%s database=%s storage=%s",
        settings.app_env,
        settings.llm_provider,
        settings.database_url,
        settings.storage_dir,
    )
    yield
    logger.info("app_stopped")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "ИИ-ассистент подготовки технических заданий по ГОСТ 34.602-89. "
        "Работает локально, использует только локальную LLM (Ollama)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Внутренняя ошибка сервера. Подробности записаны в журнал."},
    )


@app.get("/api/v1/health", response_model=HealthRead, tags=["system"])
def health() -> HealthRead:
    return HealthRead(
        status="ok",
        version=settings.app_version,
        llm_provider=get_provider().name,
    )


API_PREFIX = "/api/v1"
app.include_router(projects.router, prefix=API_PREFIX)
app.include_router(documents.router, prefix=API_PREFIX)
app.include_router(sessions.router, prefix=API_PREFIX)
app.include_router(tz.router, prefix=API_PREFIX)


frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.is_dir():  # pragma: no cover - production static build
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
