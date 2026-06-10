"""Shared schedule-invariant property suite (CLAUDE.md rule 6).

Every scheduling engine must pass this suite unchanged. Register new engines
in ``ENGINES`` as they are implemented; the CP-SAT engine joins in a later
phase.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from chronos.core.models import (
    Priority,
    ScheduleRequest,
    ScheduleResult,
    Task,
    TimeWindow,
)
from chronos.core.scheduler import HeuristicScheduler, SchedulerEngine

ENGINES: list[SchedulerEngine] = [HeuristicScheduler()]

_ANCHOR = datetime(2026, 1, 5, 8, 0, tzinfo=UTC)

engines = pytest.mark.parametrize("engine", ENGINES, ids=lambda engine: engine.name)


@st.composite
def work_windows(draw: st.DrawFn) -> tuple[TimeWindow, ...]:
    """Generate sorted, disjoint work windows separated by real gaps."""
    count = draw(st.integers(min_value=0, max_value=5))
    windows: list[TimeWindow] = []
    cursor = _ANCHOR
    for _ in range(count):
        gap = draw(st.integers(min_value=1, max_value=240))
        length = draw(st.integers(min_value=30, max_value=480))
        start = cursor + timedelta(minutes=gap)
        end = start + timedelta(minutes=length)
        windows.append(TimeWindow(start=start, end=end))
        cursor = end
    return tuple(windows)


@st.composite
def task_sets(draw: st.DrawFn) -> tuple[Task, ...]:
    """Generate tasks forming a DAG (edges only point to earlier tasks)."""
    count = draw(st.integers(min_value=0, max_value=7))
    tasks: list[Task] = []
    for index in range(count):
        deps: frozenset[UUID] = frozenset()
        if tasks:
            candidates = [task.id for task in tasks]
            deps = frozenset(draw(st.sets(st.sampled_from(candidates), max_size=3)))
        deadline_minutes = draw(st.none() | st.integers(min_value=30, max_value=20_000))
        earliest_minutes = draw(st.none() | st.integers(min_value=0, max_value=10_000))
        tasks.append(
            Task(
                id=draw(st.uuids(version=4)),
                title=f"task-{index}",
                duration=timedelta(minutes=draw(st.integers(min_value=15, max_value=240))),
                priority=draw(st.sampled_from(list(Priority))),
                deadline=(
                    _ANCHOR + timedelta(minutes=deadline_minutes)
                    if deadline_minutes is not None
                    else None
                ),
                earliest_start=(
                    _ANCHOR + timedelta(minutes=earliest_minutes)
                    if earliest_minutes is not None
                    else None
                ),
                depends_on=deps,
            )
        )
    return tuple(tasks)


@st.composite
def requests(draw: st.DrawFn) -> ScheduleRequest:
    """Generate a full scheduling request."""
    return ScheduleRequest(tasks=draw(task_sets()), work_windows=draw(work_windows()))


def _windows_by_task(result: ScheduleResult) -> dict[UUID, TimeWindow]:
    return {block.task_id: block.window for block in result.blocks}


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_every_task_accounted_for_exactly_once(
    engine: SchedulerEngine, request_: ScheduleRequest
) -> None:
    """Each task is either scheduled or unscheduled, never both or neither."""
    result = engine.schedule(request_)
    scheduled_ids = [block.task_id for block in result.blocks]
    unscheduled_ids = [item.task_id for item in result.unscheduled]
    assert len(scheduled_ids) == len(set(scheduled_ids))
    assert len(unscheduled_ids) == len(set(unscheduled_ids))
    assert set(scheduled_ids) & set(unscheduled_ids) == set()
    assert set(scheduled_ids) | set(unscheduled_ids) == {task.id for task in request_.tasks}


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_blocks_do_not_overlap(engine: SchedulerEngine, request_: ScheduleRequest) -> None:
    """No two scheduled blocks share any time."""
    result = engine.schedule(request_)
    blocks = result.blocks
    for i, first in enumerate(blocks):
        for second in blocks[i + 1 :]:
            assert not first.window.overlaps(second.window)


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_blocks_inside_work_windows(engine: SchedulerEngine, request_: ScheduleRequest) -> None:
    """Every block lies entirely within a work window."""
    result = engine.schedule(request_)
    for block in result.blocks:
        assert any(window.contains(block.window) for window in request_.work_windows)


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_durations_preserved(engine: SchedulerEngine, request_: ScheduleRequest) -> None:
    """A scheduled block is exactly as long as the task's duration."""
    result = engine.schedule(request_)
    durations = {task.id: task.duration for task in request_.tasks}
    for block in result.blocks:
        assert block.window.duration == durations[block.task_id]


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_deadlines_and_earliest_start_respected(
    engine: SchedulerEngine, request_: ScheduleRequest
) -> None:
    """Scheduled blocks end by the deadline and start no earlier than allowed."""
    result = engine.schedule(request_)
    by_task = _windows_by_task(result)
    for task in request_.tasks:
        window = by_task.get(task.id)
        if window is None:
            continue
        if task.deadline is not None:
            assert window.end <= task.deadline
        if task.earliest_start is not None:
            assert window.start >= task.earliest_start


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_dependency_order(engine: SchedulerEngine, request_: ScheduleRequest) -> None:
    """A scheduled task starts only after all its dependencies finish."""
    result = engine.schedule(request_)
    by_task = _windows_by_task(result)
    for task in request_.tasks:
        window = by_task.get(task.id)
        if window is None:
            continue
        for dep in task.depends_on:
            assert dep in by_task, "scheduled task with unscheduled dependency"
            assert by_task[dep].end <= window.start


@engines
@given(request_=requests())
@settings(max_examples=50, deadline=None)
def test_deterministic(engine: SchedulerEngine, request_: ScheduleRequest) -> None:
    """The same request always yields the identical result."""
    assert engine.schedule(request_) == engine.schedule(request_)
