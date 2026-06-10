# Chronos

Chronos is a scheduling system built around a deterministic optimizer. Every decision about
*where* a task lands on your calendar is made by transparent heuristics and an OR-Tools CP-SAT
solver — never by a language model. The LLM layer is strictly user-experience glue: it parses
natural-language requests, explains the schedule, and writes summaries, and every AI feature
has a rule-based fallback so the system works fully with AI disabled. The same property-test
suite enforces the schedule invariants (no overlaps, work windows, deadlines, dependency order)
for both the heuristic and the CP-SAT engines.

Chronos is Telegram-native. The primary interface is a conversational bot, with a CLI, a REST
API, and a web dashboard as peers — all of them thin adapters over one shared service layer
running inside a single asyncio daemon. You can capture a task from your phone in one message,
inspect the plan from a terminal, or glance at the dashboard, and they all see the same state
because none of them owns any logic of its own.

Chronos is local-first. Your data lives in a SQLite database on your own machine, the daemon
runs as one local process, and nothing leaves your computer unless you turn on an LLM provider.
All timestamps are stored in UTC and converted at the edges using your timezone, so the system
behaves predictably wherever you run it.

## Development setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12.

```sh
uv sync                  # create .venv and install all deps (incl. dev)
uv run pytest            # run tests
uv run ruff check .      # lint
uv run ruff format .     # format
uv run mypy              # strict type-check of src/chronos/core
uv run lint-imports      # enforce architecture contracts
uv run pre-commit install  # install git hooks (ruff + ruff-format)
```

Project rules live in [CLAUDE.md](CLAUDE.md); design decisions in [docs/adr/](docs/adr/).
