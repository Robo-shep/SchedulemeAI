# Chronos — Project Constitution

## What this is
Local-first scheduling system. Deterministic core (heuristics + OR-Tools CP-SAT does
ALL schedule placement), LLM layer is UX-only (NL parsing, explanations, summaries)
with a mandatory rule-based fallback. Interfaces (Telegram/CLI/REST/dashboard) are
thin adapters over a shared service layer. Single asyncio daemon process in v1.

## Hard architecture rules (violating these fails review)
1. src/chronos/core/ does NO I/O: no DB, no network, no filesystem, no SQLAlchemy
   imports. Pure logic on Pydantic models. Enforced by import-linter.
2. Adapters (telegram/api/cli) never touch the DB directly — services only.
   The CLI talks to the REST API, never to repositories.
3. The LLM never decides WHERE a task is scheduled. It only parses/explains.
4. Every AI feature must work with AI disabled (rule-based fallback path).
5. All timestamps stored UTC; convert at the edges using user timezone (zoneinfo).
6. Schedule invariants (no overlap, inside work windows, deadlines, dependency
   order) are enforced by the shared property-test suite in
   tests/core/scheduler/test_invariants.py — both engines must pass it.

## Stack (do not substitute without an ADR)
Python 3.12 · uv · Pydantic v2 · SQLAlchemy 2 async + aiosqlite + Alembic ·
aiogram 3 · FastAPI/uvicorn · APScheduler 4 · ortools CP-SAT · LiteLLM ·
Typer + Rich · matplotlib (Agg) · dateparser + python-dateutil.

## Layout
src/chronos/{core/{models.py,scheduler/,services/,events.py},db/,ai/,
adapters/{telegram/,api/,cli/},jobs/,viz/,dashboard/,config.py,daemon.py,__main__.py}
tests/ mirrors src. docs/adr/ for decisions.

## Standards
- ruff (lint+format), mypy --strict on core/, type hints everywhere,
  Google docstrings, functions ≤50 lines, Pydantic at every boundary.
- pytest + pytest-asyncio + hypothesis; coverage ≥80% on core/.
- Conventional commits. Never commit secrets; config via CHRONOS_* env / TOML.

## Session conduct
- Stay strictly within the scope of the prompt you were given.
- Do not refactor unrelated code. Do not add dependencies not in the prompt.
- Do not begin the next phase. End by printing: files changed, how to run tests,
  and any decisions you made that the human should review.
