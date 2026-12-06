"""DHARANEX Local-Only FastAPI Application & Loopback Uvicorn Launcher.

Security model:
- Primary network security boundary: binds strictly to loopback 127.0.0.1
  (never 0.0.0.0 or external interfaces).
- Additional browser-origin safeguard: explicit CORS allowlist restricted to
  localhost / 127.0.0.1 frontend origins (no wildcard '*' origins).
- Zero outbound HTTP client imports (passes verify_import_boundaries).
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any, Dict, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from dharanex.api.routes import router as api_router
from dharanex.storage.db import get_database_connection, initialize_schema

LOCALHOST_BIND_HOST = "127.0.0.1"
DEFAULT_API_PORT = 8765

# Explicit allowed frontend origins (no wildcards); additional browser-origin safeguard
ALLOWED_FRONTEND_ORIGINS = [
    "http://127.0.0.1:8765",
    "http://localhost:8765",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
]


def create_app(
    db_conn: Optional[sqlite3.Connection] = None,
    db_path: str = "data/dharanex.db",
    frontend_dist_dir: Optional[Path] = None,
) -> FastAPI:
    """Create the local-only DHARANEX FastAPI application."""
    app = FastAPI(
        title="DHARANEX Legal Intelligence API",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_FRONTEND_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Content-Type", "Accept"],
    )

    if db_conn is None:
        conn = get_database_connection(db_path)
        initialize_schema(conn)
        app.state.db_conn = conn
        app.state.owns_conn = True
    else:
        app.state.db_conn = db_conn
        app.state.owns_conn = False

    app.include_router(api_router)

    dist_path = frontend_dist_dir or (
        Path(__file__).resolve().parents[3] / "frontend" / "dist"
    )
    if dist_path.is_dir() and (dist_path / "index.html").is_file():
        app.mount("/", StaticFiles(directory=str(dist_path), html=True), name="frontend")

    return app


def get_uvicorn_config(
    app: FastAPI,
    host: str = LOCALHOST_BIND_HOST,
    port: int = DEFAULT_API_PORT,
) -> Dict[str, Any]:
    """Return validated Uvicorn launch configuration enforcing 127.0.0.1 binding."""
    if host != LOCALHOST_BIND_HOST:
        raise ValueError(
            f"DHARANEX API must bind strictly to {LOCALHOST_BIND_HOST} (refusing host={host!r})"
        )
    return {
        "app": app,
        "host": LOCALHOST_BIND_HOST,
        "port": port,
        "log_level": "info",
    }


def run_local_server(
    db_path: str = "data/dharanex.db",
    host: str = LOCALHOST_BIND_HOST,
    port: int = DEFAULT_API_PORT,
) -> None:
    """Launch Uvicorn strictly on 127.0.0.1."""
    import uvicorn

    app = create_app(db_path=db_path)
    cfg = get_uvicorn_config(app=app, host=host, port=port)
    uvicorn.run(**cfg)
