"""Temporal worker for the lottery draw sync.

Run from the repository root:  python temporal/worker.py
Needs the app environment (scraper.py dependencies) because the real activities
import scraper when they run.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import temporalio  # noqa: F401
except ImportError:
    _venv_dir = Path(__file__).resolve().parent.parent / "superheng-app" / "backend" / ".venv"
    _venv_python = _venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if (
        os.path.normcase(os.path.abspath(sys.prefix)) != os.path.normcase(str(_venv_dir))
        and _venv_python.exists()
    ):
        raise SystemExit(subprocess.call([str(_venv_python), *sys.argv]))
    raise SystemExit("temporalio is not installed. Run: pip install -r requirements.txt")

from temporalio.client import Client
from temporalio.envconfig import ClientConfig
from temporalio.worker import Worker

import activities
import workflows


async def main() -> None:
    config = ClientConfig.load_client_connect_config()
    config.setdefault("target_host", "localhost:7233")
    client = await Client.connect(**config)
    worker = Worker(
        client,
        task_queue=workflows.TASK_QUEUE,
        workflows=[workflows.DrawSyncWorkflow],
        activities=[
            activities.collect_archive_draws,
            activities.find_gap_dates,
            activities.collect_gap_draws,
            activities.save_draws,
        ],
        activity_executor=ThreadPoolExecutor(),
    )
    print(f"Worker listening on task queue {workflows.TASK_QUEUE!r} at {config['target_host']}")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())