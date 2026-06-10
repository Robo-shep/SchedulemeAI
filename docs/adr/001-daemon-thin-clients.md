# ADR 001: Single asyncio daemon with thin clients

## Status
Accepted (2026-06-10)

## Context
Chronos serves four interfaces (Telegram bot, CLI, REST API, web dashboard) over one local
SQLite database. Running each interface as its own process would mean duplicated business
logic, competing writers on SQLite, and complex coordination for background jobs (reminders,
re-planning) — heavy for a local-first, single-user v1.

## Decision
Run one asyncio daemon process hosting the service layer, the DB, the scheduler jobs
(APScheduler), the aiogram bot, and the FastAPI app. Interfaces are thin adapters over the
shared services; the CLI is a pure REST client and never touches repositories.

## Consequences
- One writer on SQLite; no cross-process locking or IPC.
- Business logic lives once, in services; adapters stay trivially small.
- The daemon is a single point of failure and must be running for the CLI to work.
- Scaling beyond one machine/user would require revisiting this (out of scope for v1).
