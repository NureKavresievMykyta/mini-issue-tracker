"""Точка входу FastAPI: фабрика застосунку (docs/architecture.md, розділ 1)."""

import os

from fastapi import FastAPI

from app.database import init_db, resolve_db_path
from app.errors import register_error_handlers
from app.routes import router


def create_app(db_path: str | os.PathLike | None = None) -> FastAPI:
    path = resolve_db_path(db_path)
    init_db(path)

    app = FastAPI(title="Mini Issue Tracker", version="0.2.0")
    app.state.db_path = path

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
