"""Точка входу FastAPI: фабрика застосунку (docs/architecture.md, розділ 1)."""

import os

from fastapi import FastAPI

from app.database import init_db, resolve_db_path
from app.errors import register_error_handlers
from app.providers import provider_from_env
from app.routes import router
from app.triage import TriageService


def create_app(db_path: str | os.PathLike | None = None, provider=None, provider_name: str | None = None,
               triage_mode: str | None = None) -> FastAPI:
    """provider — об'єкт із generate(prompt) (наприклад, MockLLM); None — з TRIAGE_PROVIDER (типово disabled)."""
    path = resolve_db_path(db_path)
    init_db(path)
    if provider is None and provider_name is None:
        provider, provider_name = provider_from_env()
    mode = triage_mode or os.environ.get("TRIAGE_MODE", "basic")

    app = FastAPI(title="Mini Issue Tracker", version="0.4.0")
    app.state.db_path = path
    app.state.triage = TriageService(provider, source_name=provider_name or "mock", mode=mode)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    register_error_handlers(app)
    app.include_router(router)
    return app


def __getattr__(name: str):
    """Лінивий `app` для `uvicorn app.main:app`: імпорт модуля в тестах не створює data/app.db."""
    if name == "app":
        return create_app()
    raise AttributeError(name)
