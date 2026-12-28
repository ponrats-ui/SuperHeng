"""Isolated retry test for DrawSyncWorkflow -- stand-ins only, no real calls.

Run from the repository root:  python temporal/check.py
It starts a local Temporal dev server, runs the REAL workflow class with
stand-in activities registered under the REAL activity names, makes one
stand-in raise on its first attempt, and asserts completion with exactly two
attempts. It never imports scraper.py and never calls a real service.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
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

from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

import activities
import workflows

ATTEMPTS = {
    "collect_archive_draws": 0,
    "find_gap_dates": 0,
    "collect_gap_draws": 0,
    "save_draws": 0,
}


@activity.defn(name=activities.collect_archive_draws.__name__)
def stand_in_collect_archive_draws(start_date: str, end_date: str) -> dict:
    """Fail on the first attempt, then return one fake draw."""
    ATTEMPTS["collect_archive_draws"] += 1
    if ATTEMPTS["collect_archive_draws"] == 1:
        raise RuntimeError("stand-in: archive fetch failed on its first attempt")
    return {
        "draws": [
            {
                "draw_date": "2025-09-16",
                "first_prize": "123456",
                "bottom_two": "22",
                "source": "stand-in",
            }
        ],
        "missing": [],
        "failures": [],
        "skipped": [],
    }


@activity.defn(name=activities.find_gap_dates.__name__)
def stand_in_find_gap_dates(draws: list) -> list:
    ATTEMPTS["find_gap_dates"] += 1
    return []


@activity.defn(name=activities.collect_gap_draws.__name__)
def stand_in_collect_gap_draws(dates: list) -> list:
    ATTEMPTS["collect_gap_draws"] += 1
    return []


@activity.defn(name=activities.save_draws.__name__)
def stand_in_save_draws(rows: list) -> dict:
    ATTEMPTS["save_draws"] += 1
    return {"written": len(rows), "dropped_duplicates": 0, "dropped_repeated": 0}


async def main() -> None:
    async with await WorkflowEnvironment.start_local(
        dev_server_download_version="v1.10.1",
        dev_server_startup_timeout=timedelta(minutes=1),
    ) as env:
        async with Worker(
            env.client,
            task_queue=workflows.TASK_QUEUE,
            workflows=[workflows.DrawSyncWorkflow],
            activities=[
                stand_in_collect_archive_draws,
                stand_in_find_gap_dates,
                stand_in_collect_gap_draws,
                stand_in_save_draws,
            ],
            activity_executor=ThreadPoolExecutor(),
        ):
            result = await env.client.execute_workflow(
                workflows.DrawSyncWorkflow.run,
                args=["2025-09-01", "2025-09-30"],
                id="check-draw-sync-retry",
                task_queue=workflows.TASK_QUEUE,
            )

    assert result["status"] == "completed", result
    assert result["saved"]["written"] == 1, result
    assert ATTEMPTS["collect_archive_draws"] == 2, ATTEMPTS
    assert ATTEMPTS["save_draws"] == 1, ATTEMPTS

    print("Workflow completed: yes")
    print(f"collect_archive_draws attempts: {ATTEMPTS['collect_archive_draws']}")
    print(f"save_draws attempts: {ATTEMPTS['save_draws']}")
    print("Retry check passed: one stand-in failed once, Temporal retried it, workflow completed.")


if __name__ == "__main__":
    asyncio.run(main())