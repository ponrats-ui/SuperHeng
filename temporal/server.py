"""Local Temporal dev server with the Web UI (development only).

Run from the repository root:  python temporal/server.py
Web UI: http://localhost:8233
The dev server keeps workflow history in memory only; it is lost on exit.
Stop it with Ctrl+C or SIGTERM.
"""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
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

from temporalio.testing import WorkflowEnvironment


async def main() -> None:
    env = await WorkflowEnvironment.start_local(
        dev_server_download_version="v1.10.1",
        dev_server_startup_timeout=timedelta(minutes=1),
        port=7233,
        ui=True,
        ui_port=8233,
    )
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    try:
        loop.add_signal_handler(signal.SIGTERM, stop.set)
    except (NotImplementedError, RuntimeError, ValueError):
        try:
            signal.signal(signal.SIGTERM, lambda *_: loop.call_soon_threadsafe(stop.set))
        except (ValueError, OSError):
            pass
    try:
        print("Temporal dev server ready. Web UI: http://localhost:8233", flush=True)
        await stop.wait()
    finally:
        await env.shutdown()
        print("Temporal dev server stopped.", flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass