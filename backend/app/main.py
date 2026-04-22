from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import router
from .db import init_db, session
from .notifications import seed_default_rules


def create_app() -> FastAPI:
    app = FastAPI(title="Event-Driven Incident Management System", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")

    @app.on_event("startup")
    def _startup() -> None:
        init_db()
        with session() as db:
            seed_default_rules(db)

    return app


app = create_app()

