"""Temporal activities for the lottery draw sync (see README.md).

Each @activity.defn wrapper imports the real scraper functions inside its body,
so importing this module -- and running temporal/check.py with stand-ins --
needs none of the app's dependencies (requests, beautifulsoup4, supabase).
Only public draw data (dates and prize numbers) crosses the workflow boundary;
no secret, hash or token is ever stored in an activity input or result.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Any

from temporalio import activity

_BACKEND_DIR = Path(__file__).resolve().parent.parent / "superheng-app" / "backend"


def _scraper() -> Any:
    """Import the service's scraper.py lazily, only when the real activity runs."""
    backend = str(_BACKEND_DIR)
    if backend not in sys.path:
        sys.path.insert(0, backend)
    import scraper  # type: ignore  # sibling module of the backend service

    return scraper


def _draws_to_payload(draws: Any) -> list[dict[str, str]]:
    return [
        {
            "draw_date": draw.draw_date,
            "first_prize": draw.first_prize,
            "bottom_two": draw.bottom_two,
            "source": draw.source,
        }
        for draw in draws
    ]


def _payload_to_draws(rows: list[dict[str, str]]) -> Any:
    scraper = _scraper()
    return [
        scraper.ScrapedDraw(
            draw_date=row["draw_date"],
            first_prize=row["first_prize"],
            bottom_two=row["bottom_two"],
            source=row.get("source", "workflow"),
        )
        for row in rows
    ]


@activity.defn
def collect_archive_draws(start_date: str, end_date: str) -> dict[str, Any]:
    """Step 1: walk the Sanook archive for the window and parse each draw."""
    scraper = _scraper()
    collection = scraper.collect_sanook_archive(
        date.fromisoformat(start_date), date.fromisoformat(end_date)
    )
    return {
        "draws": _draws_to_payload(collection.draws),
        "missing": list(collection.missing),
        "failures": [list(failure) for failure in collection.failures],
        "skipped": list(collection.skipped),
    }


@activity.defn
def find_gap_dates(draws: list[dict[str, str]]) -> list[str]:
    """Step 2: infer dates missing from the collected spacing."""
    scraper = _scraper()
    missing_dates = scraper.find_missing_draw_dates(_payload_to_draws(draws))
    return [day.isoformat() for day in missing_dates]


@activity.defn
def collect_gap_draws(dates: list[str]) -> list[dict[str, str]]:
    """Step 3: probe Myhora for the missing dates."""
    scraper = _scraper()
    collection = scraper.collect_myhora([date.fromisoformat(value) for value in dates])
    return _draws_to_payload(collection.draws)


@activity.defn
def save_draws(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Step 4: drop repeated draws, dedupe and upsert into lottery_draws."""
    scraper = _scraper()
    kept, repeated = scraper.drop_repeated_prize_pairs(_payload_to_draws(rows))
    prepared, dropped = scraper.dedupe([draw.as_row() for draw in kept])
    summary = {
        "written": 0,
        "dropped_duplicates": int(dropped),
        "dropped_repeated": len(repeated),
    }
    if not prepared:
        return summary
    client = scraper.create_supabase_client()
    try:
        written = scraper.upsert_rows(client, prepared)
    finally:
        session = getattr(getattr(client, "postgrest", None), "session", None)
        if callable(getattr(session, "close", None)):
            session.close()
    summary["written"] = int(written)
    return summary