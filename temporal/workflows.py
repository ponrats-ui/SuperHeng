"""The durable workflow for the lottery draw sync (see README.md).

The workflow is deterministic: it only awaits activities, in a fixed order.
Network, file and database calls live in activities.py.
"""

from __future__ import annotations

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    import activities

TASK_QUEUE = "superheng-draw-sync"


def _retry_policy() -> RetryPolicy:
    return RetryPolicy(maximum_attempts=5)


@workflow.defn
class DrawSyncWorkflow:
    """Sync Thai lottery draws for [start_date, end_date] into Supabase."""

    @workflow.run
    async def run(self, start_date: str, end_date: str) -> dict:
        collected = await workflow.execute_activity(
            activities.collect_archive_draws,
            args=[start_date, end_date],
            start_to_close_timeout=timedelta(minutes=10),
            retry_policy=_retry_policy(),
        )
        rows = list(collected["draws"])

        gap_dates = await workflow.execute_activity(
            activities.find_gap_dates,
            args=[rows],
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=_retry_policy(),
        )
        if gap_dates:
            gap_rows = await workflow.execute_activity(
                activities.collect_gap_draws,
                args=[gap_dates],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=_retry_policy(),
            )
            rows.extend(gap_rows)

        saved = await workflow.execute_activity(
            activities.save_draws,
            args=[rows],
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=_retry_policy(),
        )
        return {
            "status": "completed",
            "start_date": start_date,
            "end_date": end_date,
            "archive_draws": len(collected["draws"]),
            "gap_dates": gap_dates,
            "saved": saved,
        }