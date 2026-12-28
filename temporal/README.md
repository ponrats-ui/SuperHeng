# Temporal durable workflow: sync Thai lottery draws into Supabase

Process: **sync lottery draw results for a date window into the `lottery_draws`
table**, owned by `superheng-app/backend/scraper.py` (the `scraper.py` CLI
pipeline that runs `collect_*` -> gap fill -> clean -> `upsert_rows`).

## What Temporal does

When a step fails, Temporal retries it. When the process crashes, the workflow resumes from the last saved step instead of starting over. Temporal calls this durable execution, and it is open source (MIT).

## The process, as numbered activities

1. **collect_archive_draws** - wraps `scraper.collect_sanook_archive(start, end)`.
   Walks the Sanook archive pages for the window and parses each draw.
   Retryable failure: HTTP/network errors and `ScrapeError` while reading pages.
   Timeout: 10 minutes (`start_to_close_timeout`), above the slowest archive walk.
2. **find_gap_dates** - wraps `scraper.find_missing_draw_dates(draws)`.
   Pure spacing check that returns the dates a second source should be asked
   about. No network and no retryable external failure.
3. **collect_gap_draws** - wraps `scraper.collect_myhora(dates)`.
   Probes Myhora for each missing date. Retryable failure: HTTP/network errors
   while fetching per-date pages. Timeout: 5 minutes.
4. **save_draws** - wraps `scraper.drop_repeated_prize_pairs`,
   `scraper.dedupe`, `scraper.create_supabase_client` and
   `scraper.upsert_rows`. Cleans the rows and upserts them into
   `lottery_draws` on the `(lottery_type, draw_date)` conflict target.
   Retryable failure: Supabase/database or transport errors (`IngestionError`).
   Timeout: 2 minutes. Idempotent: the upsert conflict target is the
   idempotency key, so a retried save cannot duplicate or double-apply a draw.

The workflow is `DrawSyncWorkflow` in `temporal/workflows.py`. It awaits each
activity with `workflow.execute_activity(..., retry_policy=RetryPolicy(maximum_attempts=5))`.
The workflow itself is deterministic: network, file and database calls live only
in the activities.

## Files in this folder

- `temporal/activities.py` - `@activity.defn` wrappers. Each wrapper imports the
  real `scraper` functions inside its body, so the test needs no app
  dependencies. Inputs and results are plain dicts/lists of public draw data only.
- `temporal/workflows.py` - `@workflow.defn` class `DrawSyncWorkflow` with
  retries, and the task queue name `superheng-draw-sync`.
- `temporal/worker.py` - connects a `Client` and runs a `Worker` on the task
  queue with a `ThreadPoolExecutor` for the blocking scraper code.
- `temporal/starter.py` - connects a `Client` and starts one `DrawSyncWorkflow` run.
- `temporal/server.py` - starts the local Temporal dev server with the Web UI at
  http://localhost:8233 and stays running. Development only; history is kept
  in memory and is lost on exit.
- `temporal/check.py` - isolated retry test. It starts a local dev server, runs
  the real workflow with stand-in activities under the real activity names,
  makes one stand-in fail once, and asserts completion and exactly two attempts.
  No real service is called.

## Developer commands

Run all commands from the repository root (each entry script relaunches through
the backend virtualenv at `superheng-app/backend/.venv` when needed):

```powershell
# 1. Isolated retry test (stand-ins only, no real calls)
python temporal/check.py

# 2. Local Temporal server + Web UI at http://localhost:8233 (dev only)
python temporal/server.py

# 3. Worker (second terminal)
python temporal/worker.py

# 4. Starter (third terminal) - REAL effects, see warning below
python temporal/starter.py --from 2025-09-01 --to 2025-09-30
```

### Warning about the starter

`python temporal/starter.py` runs the **real** activities. It fetches live
Sanook/Myhora lottery pages over the network and writes rows to the Supabase
`lottery_draws` table using `SUPABASE_URL` and `SUPABASE_KEY` from the
environment. The upsert on `(lottery_type, draw_date)` makes re-runs
idempotent, but the real network and database calls do happen. Do not run the
starter, worker or server in any automated check.

### Idempotency and secrets

- The workflow id includes the date window (`draw-sync-<from>-<to>`), and the
  database upsert is keyed on `(lottery_type, draw_date)`. A retried workflow
  or activity therefore converges on the same row instead of adding a second.
- No secret, hash or token is stored in a workflow input or result. The
  Supabase credentials are read from the environment inside `scraper.py`
  during the `save_draws` activity only.

## What changed

The application code is unchanged until you wire the workflow in. This folder
is the only addition, plus the `temporalio` line in
`superheng-app/backend/requirements.txt`. The existing `scraper.py` CLI still
works as before.

## Learn more

- Temporal Python tutorials: https://learn.temporal.io/getting_started/python/
- Web UI: http://localhost:8233
- Optional Temporal developer skill: `npx skills add temporalio/skill-temporal-developer`