"""Unit tests for the core domain models."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from chronos.core.models import ScheduleRequest, Task, TimeWindow

_ANCHOR = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)


def _task(**overrides: object) -> Task:
    defaults: dict[str, object] = {"title": "write tests", "duration": timedelta(hours=1)}
    return Task(**{**defaults, **overrides})  # type: ignore[arg-type]


def test_naive_datetime_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        _task(deadline=datetime(2026, 1, 5, 9, 0))


def test_non_utc_datetime_normalized_to_utc() -> None:
    paris = timezone(timedelta(hours=2))
    window = TimeWindow(
        start=datetime(2026, 1, 5, 9, 0, tzinfo=paris),
        end=datetime(2026, 1, 5, 10, 0, tzinfo=paris),
    )
    assert window.start.utcoffset() == timedelta(0)
    assert window.start == datetime(2026, 1, 5, 7, 0, tzinfo=UTC)


def test_window_end_must_be_after_start() -> None:
    with pytest.raises(ValidationError, match="end must be after start"):
        TimeWindow(start=_ANCHOR, end=_ANCHOR)


def test_window_duration_contains_overlaps() -> None:
    outer = TimeWindow(start=_ANCHOR, end=_ANCHOR + timedelta(hours=4))
    inner = TimeWindow(start=_ANCHOR + timedelta(hours=1), end=_ANCHOR + timedelta(hours=2))
    later = TimeWindow(start=_ANCHOR + timedelta(hours=4), end=_ANCHOR + timedelta(hours=5))
    assert outer.duration == timedelta(hours=4)
    assert outer.contains(inner) and not inner.contains(outer)
    assert outer.overlaps(inner)
    assert not outer.overlaps(later)  # half-open: touching is not overlapping


def test_task_duration_must_be_positive() -> None:
    with pytest.raises(ValidationError, match="positive"):
        _task(duration=timedelta(0))


def test_task_title_must_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        _task(title="")


def test_task_cannot_depend_on_itself() -> None:
    task_id = uuid4()
    with pytest.raises(ValidationError, match="depend on itself"):
        _task(id=task_id, depends_on=frozenset({task_id}))


def test_request_rejects_unknown_dependency() -> None:
    task = _task(depends_on=frozenset({uuid4()}))
    with pytest.raises(ValidationError, match="unknown tasks"):
        ScheduleRequest(tasks=(task,))


def test_request_rejects_duplicate_task_ids() -> None:
    task = _task()
    with pytest.raises(ValidationError, match="unique"):
        ScheduleRequest(tasks=(task, task))
