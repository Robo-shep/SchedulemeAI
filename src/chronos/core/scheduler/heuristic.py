"""Deterministic greedy earliest-fit scheduling engine.

Tasks are processed in dependency (topological) order, breaking ties by
deadline, then priority, then id, and each task is placed at the earliest
feasible start inside the merged work windows. Blocks are contiguous: a task
is never split across windows in v1.
"""

from __future__ import annotations

import heapq
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from chronos.core.models import (
    ScheduledBlock,
    ScheduleRequest,
    ScheduleResult,
    Task,
    TimeWindow,
    UnscheduledReason,
    UnscheduledTask,
)

_FAR_FUTURE = datetime.max.replace(tzinfo=UTC)


class HeuristicScheduler:
    """Greedy earliest-fit engine; the deterministic baseline for Chronos."""

    name: str = "heuristic"

    def schedule(self, request: ScheduleRequest) -> ScheduleResult:
        """Place every task or report why it could not be placed."""
        free = _merge_windows(request.work_windows)
        ordered, cyclic = _topological_order(request.tasks)
        placed: dict[UUID, ScheduledBlock] = {}
        failed: dict[UUID, UnscheduledReason] = dict.fromkeys(
            cyclic, UnscheduledReason.DEPENDENCY_CYCLE
        )
        for task in ordered:
            _place_task(task, free, placed, failed)
        blocks = tuple(
            sorted(placed.values(), key=lambda block: (block.window.start, block.task_id.int))
        )
        unscheduled = tuple(
            UnscheduledTask(task_id=task_id, reason=reason)
            for task_id, reason in sorted(failed.items(), key=lambda item: item[0].int)
        )
        return ScheduleResult(blocks=blocks, unscheduled=unscheduled)


def _place_task(
    task: Task,
    free: list[TimeWindow],
    placed: dict[UUID, ScheduledBlock],
    failed: dict[UUID, UnscheduledReason],
) -> None:
    """Place ``task`` into ``free`` capacity, or record a failure reason."""
    if any(dep in failed for dep in task.depends_on):
        failed[task.id] = UnscheduledReason.DEPENDENCY_UNSCHEDULED
        return
    earliest = task.earliest_start
    for dep in task.depends_on:
        dep_end = placed[dep].window.end
        if earliest is None or dep_end > earliest:
            earliest = dep_end
    fit = _find_fit(free, task.duration, earliest)
    if fit is None:
        failed[task.id] = UnscheduledReason.NO_CAPACITY
        return
    index, window = fit
    if task.deadline is not None and window.end > task.deadline:
        failed[task.id] = UnscheduledReason.DEADLINE_MISSED
        return
    _carve(free, index, window)
    placed[task.id] = ScheduledBlock(task_id=task.id, window=window)


def _find_fit(
    free: Sequence[TimeWindow], duration: timedelta, earliest: datetime | None
) -> tuple[int, TimeWindow] | None:
    """Return the earliest placement of ``duration`` in ``free``, if any.

    ``free`` must be sorted and disjoint; the earliest fit overall is then
    the first fit found. Returns the index of the hosting free window and
    the placement window.
    """
    for index, window in enumerate(free):
        start = window.start if earliest is None or earliest <= window.start else earliest
        if start + duration <= window.end:
            return index, TimeWindow(start=start, end=start + duration)
    return None


def _carve(free: list[TimeWindow], index: int, placement: TimeWindow) -> None:
    """Remove ``placement`` from the free window at ``index``."""
    window = free.pop(index)
    remainder: list[TimeWindow] = []
    if window.start < placement.start:
        remainder.append(TimeWindow(start=window.start, end=placement.start))
    if placement.end < window.end:
        remainder.append(TimeWindow(start=placement.end, end=window.end))
    free[index:index] = remainder


def _merge_windows(windows: Sequence[TimeWindow]) -> list[TimeWindow]:
    """Merge possibly overlapping windows into sorted disjoint capacity."""
    ordered = sorted(windows, key=lambda window: (window.start, window.end))
    merged: list[TimeWindow] = []
    for window in ordered:
        if merged and window.start <= merged[-1].end:
            if window.end > merged[-1].end:
                merged[-1] = TimeWindow(start=merged[-1].start, end=window.end)
        else:
            merged.append(window)
    return merged


def _order_key(task: Task) -> tuple[datetime, int, int]:
    """Sort key: deadline first, then priority (high first), then id."""
    deadline = task.deadline if task.deadline is not None else _FAR_FUTURE
    return (deadline, -int(task.priority), task.id.int)


def _topological_order(tasks: Sequence[Task]) -> tuple[list[Task], set[UUID]]:
    """Order tasks so dependencies come first; detect cycles.

    Among ready tasks, ties break deterministically by ``_order_key``.
    Returns the ordered acyclic tasks and the ids of tasks caught in cycles.
    """
    by_key: dict[int, Task] = {task.id.int: task for task in tasks}
    waiting: dict[UUID, int] = {task.id: len(task.depends_on) for task in tasks}
    dependents: dict[UUID, list[UUID]] = {task.id: [] for task in tasks}
    for task in tasks:
        for dep in task.depends_on:
            dependents[dep].append(task.id)
    ready = [_order_key(task) for task in tasks if waiting[task.id] == 0]
    heapq.heapify(ready)
    ordered: list[Task] = []
    while ready:
        task = by_key[heapq.heappop(ready)[2]]
        ordered.append(task)
        for dependent_id in sorted(dependents[task.id], key=lambda dep: dep.int):
            waiting[dependent_id] -= 1
            if waiting[dependent_id] == 0:
                heapq.heappush(ready, _order_key(by_key[dependent_id.int]))
    cyclic = {task.id for task in tasks} - {task.id for task in ordered}
    return ordered, cyclic
