"""Domain events emitted by the scheduling core.

Events are immutable facts about what happened; the core only creates them,
it never dispatches or persists them (that is the service layer's job).
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from chronos.core.models import ScheduledBlock, UnscheduledReason, UnscheduledTask, UtcDatetime


def _utcnow() -> datetime:
    """Return the current time as an aware UTC datetime."""
    return datetime.now(UTC)


class DomainEvent(BaseModel):
    """Base class for all domain events."""

    model_config = ConfigDict(frozen=True)

    occurred_at: UtcDatetime = Field(default_factory=_utcnow)


class TaskScheduled(DomainEvent):
    """A task was placed on the schedule."""

    block: ScheduledBlock


class TaskUnscheduled(DomainEvent):
    """A task could not be placed on the schedule."""

    task_id: UUID
    reason: UnscheduledReason


class ScheduleComputed(DomainEvent):
    """An engine finished computing a full schedule."""

    engine: str
    blocks: tuple[ScheduledBlock, ...] = ()
    unscheduled: tuple[UnscheduledTask, ...] = ()
