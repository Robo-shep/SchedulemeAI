# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Project skeleton: `src/chronos` package layout, mirrored `tests/` tree.
- Project constitution (`CLAUDE.md`) and ADRs 001–002.
- Tooling: uv project, ruff (lint + format), mypy strict on `core/`,
  import-linter purity contract for `core/`, pre-commit hooks.
- CI workflow (GitHub Actions) on Ubuntu/Windows/macOS with Python 3.12.
- Core domain models: `Task`, `TimeWindow`, `ScheduleRequest`/`ScheduleResult`,
  priorities, statuses, and unscheduled reasons (all UTC, frozen Pydantic).
- Domain events: `TaskScheduled`, `TaskUnscheduled`, `ScheduleComputed`.
- Deterministic heuristic scheduling engine (greedy earliest-fit,
  dependency-aware topological ordering, cycle detection).
- Shared schedule-invariant property suite in
  `tests/core/scheduler/test_invariants.py` (hypothesis), plus unit tests;
  CI now enforces >=80% coverage on `chronos.core`.
