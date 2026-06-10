"""Concrete behavioural tests for the heuristic engine."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from chronos.core.models import (
    Priority,
    ScheduleRequest,
    Task,
    TimeWindow,
    UnscheduledReason,
)
from chronos.core.scheduler import HeuristicScheduler

_DAY = datetime(2026, 1, 5, tzinfo=UTC)

ENGINE = HeuristicScheduler()


def _window(start_hour: int, end_hour: int) -> TimeWindow:
    return TimeWindow(
        start=_DAY + timedelta(hours=start_hour), end=_DAY + timedelta(hours=end_hour)
    )


def _task(**overrides: object) -> Task:
    defaults: dict[str, object] = {"title": "task", "duration": timedelta(hours=1)}
    return Task(**{**defaults, **overrides})  # type: ignore[arg-type]


def test_single_task_placed_at_window_start() -> None:
    task = _task()
    result = ENGINE.schedule(ScheduleRequest(tasks=(task,), work_windows=(_window(9, 17),)))
    block = result.block_for(task.id)
    assert block is not None
    assert block.window == _window(9, 10)


def test_higher_priority_scheduled_first() -> None:
    low = _task(title="low", priority=Priority.LOW)
    urgent = _task(title="urgent", priority=Priority.URGENT)
    request = ScheduleRequest(tasks=(low, urgent), work_windows=(_window(9, 17),))
    result = ENGINE.schedule(request)
    urgent_block = result.block_for(urgent.id)
    low_block = result.block_for(low.id)
    assert urgent_block is not None and low_block is not None
    assert urgent_block.window.end <= low_block.window.start


def test_earlier_deadline_scheduled_first() -> None:
    relaxed = _task(title="relaxed", deadline=_DAY + timedelta(hours=17))
    tight = _task(title="tight", deadline=_DAY + timedelta(hours=10), priority=Priority.LOW)
    request = ScheduleRequest(tasks=(relaxed, tight), work_windows=(_window(9, 17),))
    result = ENGINE.schedule(request)
    tight_block = result.block_for(tight.id)
    assert tight_block is not None
    assert tight_block.window.start == _DAY + timedelta(hours=9)


def test_earliest_start_respected() -> None:
    task = _task(earliest_start=_DAY + timedelta(hours=11))
    result = ENGINE.schedule(ScheduleRequest(tasks=(task,), work_windows=(_window(9, 17),)))
    block = result.block_for(task.id)
    assert block is not None
    assert block.window.start == _DAY + timedelta(hours=11)


def test_dependency_scheduled_before_dependent() -> None:
    first = _task(title="first", priority=Priority.LOW)
    second = _task(title="second", priority=Priority.URGENT, depends_on=frozenset({first.id}))
    request = ScheduleRequest(tasks=(second, first), work_windows=(_window(9, 17),))
    result = ENGINE.schedule(request)
    first_block = result.block_for(first.id)
    second_block = result.block_for(second.id)
    assert first_block is not None and second_block is not None
    assert first_block.window.end <= second_block.window.start


def test_unschedulable_dependency_cascades() -> None:
    huge = _task(title="huge", duration=timedelta(hours=20))
    dependent = _task(title="dependent", depends_on=frozenset({huge.id}))
    request = ScheduleRequest(tasks=(huge, dependent), work_windows=(_window(9, 17),))
    result = ENGINE.schedule(request)
    assert result.reason_for(huge.id) == UnscheduledReason.NO_CAPACITY
    assert result.reason_for(dependent.id) == UnscheduledReason.DEPENDENCY_UNSCHEDULED


def test_dependency_cycle_detected() -> None:
    id_a, id_b = uuid4(), uuid4()
    task_a = _task(id=id_a, title="a", depends_on=frozenset({id_b}))
    task_b = _task(id=id_b, title="b", depends_on=frozenset({id_a}))
    independent = _task(title="independent")
    request = ScheduleRequest(tasks=(task_a, task_b, independent), work_windows=(_window(9, 17),))
    result = ENGINE.schedule(request)
    assert result.reason_for(id_a) == UnscheduledReason.DEPENDENCY_CYCLE
    assert result.reason_for(id_b) == UnscheduledReason.DEPENDENCY_CYCLE
    assert result.block_for(independent.id) is not None


def test_deadline_miss_reported() -> None:
    task = _task(deadline=_DAY + timedelta(hours=9, minutes=30))
    result = ENGINE.schedule(ScheduleRequest(tasks=(task,), work_windows=(_window(9, 17),)))
    assert result.reason_for(task.id) == UnscheduledReason.DEADLINE_MISSED


def test_task_never_split_across_windows() -> None:
    task = _task(duration=timedelta(hours=5))
    windows = (_window(9, 12), _window(13, 16))
    result = ENGINE.schedule(ScheduleRequest(tasks=(task,), work_windows=windows))
    assert result.reason_for(task.id) == UnscheduledReason.NO_CAPACITY


def test_overlapping_windows_merged() -> None:
    task = _task(duration=timedelta(hours=5))
    windows = (_window(9, 12), _window(11, 16))
    result = ENGINE.schedule(ScheduleRequest(tasks=(task,), work_windows=windows))
    block = result.block_for(task.id)
    assert block is not None
    merged = TimeWindow(start=_DAY + timedelta(hours=9), end=_DAY + timedelta(hours=14))
    assert block.window == merged


def test_empty_request_yields_empty_result() -> None:
    result = ENGINE.schedule(ScheduleRequest())
    assert result.blocks == () and result.unscheduled == ()
