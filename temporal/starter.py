"""Start one DrawSyncWorkflow run.

WARNING: the worker executes the REAL activities. This fetches live Sanook and
Myhora pages and upserts rows into Supabase using SUPABASE_URL / SUPABASE_KEY
from the environment. The upsert on (lottery_type, draw_date) makes re-runs
idempotent, but real network and database calls do happen.

Run from the service folder (superheng-app/backend):
    python temporal/starter.py --from 2025-09-01 --to 2025-09-30
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from datetime import date, timedelta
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

import workflows


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Start one Temporal draw-sync workflow run.")
    today = date.today()
    parser.add_argument(
        "--from",
        dest="start",
        type=date.fromisoformat,
        default=today - timedelta(days=30),
        help="First date of the window (ISO-8601, default: 30 days ago).",
    )
    parser.add_argument(
        "--to",
        dest="end",
        type=date.fromisoformat,
        default=today,
        help="Last date of the window (ISO-8601, default: today).",
    )
    return parser


async def main() -> None:
    args = _build_parser().parse_args()
    start_date, end_date = args.start.isoformat(), args.end.isoformat()
    if end_date < start_date:
        raise SystemExit("--to is before --from")

    config = ClientConfig.load_client_connect_config()
    config.setdefault("target_host", "localhost:7233")
    client = await Client.connect(**config)

    workflow_id = f"draw-sync-{start_date}-{end_date}"
    handle = await client.start_workflow(
        workflows.DrawSyncWorkflow.run,
        args=[start_date, end_date],
        id=workflow_id,
        task_queue=workflows.TASK_QUEUE,
    )
    print(f"Started workflow {workflow_id} on queue {workflows.TASK_QUEUE!r}")
    print(f"Track it at http://localhost:8233/namespaces/default/workflows/{workflow_id}")
    result = await handle.result()
    print("Result:", result)


if __name__ == "__main__":
    asyncio.run(main())