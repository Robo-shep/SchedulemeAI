"""Unit tests for core domain events."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from chronos.core.events import ScheduleComputed, TaskScheduled, TaskUnscheduled
from chronos.core.models import ScheduledBlock, TimeWindow, UnscheduledReason

_ANCHOR = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)


def _block() -> ScheduledBlock:
    return ScheduledBlock(
        task_id=uuid4(), window=TimeWindow(start=_ANCHOR, end=_ANCHOR + timedelta(hours=1))
    )


def test_events_default_to_aware_utc_timestamp() -> None:
    event = TaskScheduled(block=_block())
    assert event.occurred_at.utcoffset() == timedelta(0)


def test_naive_timestamp_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        TaskUnscheduled(
            task_id=uuid4(),
            reason=UnscheduledReason.NO_CAPACITY,
            occurred_at=datetime(2026, 1, 5, 9, 0),
        )


def test_schedule_computed_carries_outcome() -> None:
    block = _block()
    event = ScheduleComputed(engine="heuristic", blocks=(block,))
    assert event.engine == "heuristic"
    assert event.blocks == (block,)
    assert event.unscheduled == ()
