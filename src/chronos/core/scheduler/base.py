"""Engine interface shared by all scheduling engines."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from chronos.core.models import ScheduleRequest, ScheduleResult


@runtime_checkable
class SchedulerEngine(Protocol):
    """A deterministic engine that places tasks into work windows.

    Engines must be pure functions of the request: the same request always
    yields the same result. Infeasible tasks are reported in the result with
    a reason; ``schedule`` never raises for them.
    """

    name: str

    def schedule(self, request: ScheduleRequest) -> ScheduleResult:
        """Compute placements for every task in ``request``."""
        ...
