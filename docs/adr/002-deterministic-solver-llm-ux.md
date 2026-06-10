# ADR 002: Deterministic solver for placement; LLM for UX only

## Status
Accepted (2026-06-10)

## Context
Scheduling must be correct, explainable, and reproducible: no overlaps, respect work windows,
deadlines, and dependency order. LLMs are excellent at parsing natural language but are
non-deterministic and cannot guarantee constraints, and the system must remain usable offline
or with AI disabled.

## Decision
All schedule placement is computed by a deterministic core: heuristics plus an OR-Tools CP-SAT
solver, both validated by one shared property-test suite of invariants. The LLM layer (via
LiteLLM) only parses natural language, explains decisions, and writes summaries — and every
AI feature has a mandatory rule-based fallback.

## Consequences
- Schedules are reproducible and testable; invariants are enforced by property tests.
- Chronos works fully with AI disabled; the LLM is an optional UX enhancement.
- NL parsing quality is capped by the rule-based fallback when no LLM is configured.
- Core stays pure (no I/O), which import-linter enforces mechanically.
