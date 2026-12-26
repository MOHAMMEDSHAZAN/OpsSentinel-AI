"""Standalone distributed background worker process with graceful SIGTERM/SIGINT shutdown."""

from __future__ import annotations

import logging
import os
import signal
import socket
import time

from app.db.session import SessionLocal
from app.workers.queue import process_next_job, recover_stale_jobs

logger = logging.getLogger("opssentinel.worker")
_SHUTDOWN = False


def _handle_signal(_signum, _frame) -> None:
    global _SHUTDOWN
    _SHUTDOWN = True


def run_worker_loop(poll_interval: float = 2.0) -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    hostname = socket.gethostname()
    worker_id = f"{hostname}-{os.getpid()}"
    logger.info("Starting OpsSentinel background worker %s", worker_id)

    tick = 0
    while not _SHUTDOWN:
        with SessionLocal() as db:
            if tick % 30 == 0:
                recover_stale_jobs(db, stale_seconds=120)
            job = process_next_job(db, worker_id=worker_id, hostname=hostname)
        tick += 1
        if job is None:
            time.sleep(poll_interval)

    logger.info("Worker %s shut down gracefully.", worker_id)


if __name__ == "__main__":
    run_worker_loop()
