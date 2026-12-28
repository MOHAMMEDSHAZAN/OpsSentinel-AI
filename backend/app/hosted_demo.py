"""Single-process, same-origin public demo entrypoint for constrained hosting."""
from __future__ import annotations

import asyncio
import logging
import os
import socket
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app as api
from app.workers.queue import process_next_job, recover_stale_jobs

logger = logging.getLogger(__name__)


class SpaFiles(StaticFiles):
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or Path(path).suffix:
                raise
            return await super().get_response("index.html", scope)


async def job_loop(stop: asyncio.Event) -> None:
    hostname = socket.gethostname()
    worker_id = f"hosted-demo-{hostname}-{os.getpid()}"
    tick = 0

    def work(recover: bool) -> None:
        with SessionLocal() as db:
            if recover:
                recover_stale_jobs(db, stale_seconds=120)
            process_next_job(db, worker_id=worker_id, hostname=hostname)

    while not stop.is_set():
        try:
            await asyncio.to_thread(work, tick % 30 == 0)
        except Exception:
            logger.exception("Demo job processing failed; retrying")
        tick += 1
        try:
            await asyncio.wait_for(stop.wait(), timeout=2)
        except TimeoutError:
            pass


original_lifespan = api.router.lifespan_context


@asynccontextmanager
async def lifespan(application):
    async with original_lifespan(application):
        stop = asyncio.Event()
        task = asyncio.create_task(job_loop(stop))
        try:
            yield
        finally:
            stop.set()
            await task


if not get_settings().is_public_demo:
    raise RuntimeError("Hosted demo requires PUBLIC_DEMO_MODE=true")

api.router.lifespan_context = lifespan
frontend = Starlette(routes=[Mount("/", app=SpaFiles(
    directory=os.environ.get("DEMO_FRONTEND_DIR", "/app/ui"), html=True
))])


async def app(scope, receive, send):
    """Serve assets without consuming the API's per-IP request budget."""
    path = scope.get("path", "")
    is_api = path.startswith(("/api/", "/docs", "/redoc")) or path in {"/openapi.json", "/metrics"}
    target = api if scope["type"] != "http" or is_api else frontend
    await target(scope, receive, send)
