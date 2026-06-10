"""Domain models for the Chronos scheduling core.

All datetimes are timezone-aware and normalized to UTC (CLAUDE.md rule 5).
Models are frozen Pydantic v2 models: the core is pure logic over immutable
values and performs no I/O.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import IntEnum, StrEnum
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def _require_utc(value: datetime) -> datetime:
    """Reject naive datetimes and normalize aware ones to UTC."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_require_utc)]
"""A timezone-aware datetime, normalized to UTC on validation."""


def _require_positive(value: timedelta) -> timedelta:
    """Reject zero or negative durations."""
    if value <= timedelta(0):
        raise ValueError("duration must be positive")
    return value


PositiveDuration = Annotated[timedelta, AfterValidator(_require_positive)]
"""A strictly positive timedelta."""


class Priority(IntEnum):
    """Task priority; higher values are more important."""

    LOW = 1
    MEDIUM = 2
    HIGH = 3
    URGENT = 4


class TaskStatus(StrEnum):
    """Lifecycle state of a task."""

    PENDING = "pending"
    SCHEDULED = "scheduled"
    DONE = "done"
    CANCELLED = "cancelled"


class UnscheduledReason(StrEnum):
    """Why an engine could not place a task."""

    NO_CAPACITY = "no_capacity"
    DEADLINE_MISSED = "deadline_missed"
    DEPENDENCY_UNSCHEDULED = "dependency_unscheduled"
    DEPENDENCY_CYCLE = "dependency_cycle"


class TimeWindow(BaseModel):
    """A half-open interval of time ``[start, end)`` in UTC."""

    model_config = ConfigDict(frozen=True)

    start: UtcDatetime
    end: UtcDatetime

    @model_validator(mode="after")
    def _check_order(self) -> TimeWindow:
        """Require ``end`` to be strictly after ``start``."""
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self

    @property
    def duration(self) -> timedelta:
        """Length of the window."""
        return self.end - self.start

    def contains(self, other: TimeWindow) -> bool:
        """Return True if ``other`` lies entirely within this window."""
        return self.start <= other.start and other.end <= self.end

    def overlaps(self, other: TimeWindow) -> bool:
        """Return True if the two windows share any time."""
        return self.start < other.end and other.start < self.end


class Task(BaseModel):
    """A unit of work to be placed on the schedule.

    Attributes:
        id: Stable identity of the task.
        title: Human-readable name; never empty.
        duration: How long the task takes; strictly positive.
        priority: Scheduling priority; higher is more important.
        deadline: Latest allowed end time, if any.
        earliest_start: Earliest allowed start time, if any.
        depends_on: Ids of tasks that must finish before this one starts.
        status: Lifecycle state.
    """

    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    title: str = Field(min_length=1)
    duration: PositiveDuration
    priority: Priority = Priority.MEDIUM
    deadline: UtcDatetime | None = None
    earliest_start: UtcDatetime | None = None
    depends_on: frozenset[UUID] = frozenset()
    status: TaskStatus = TaskStatus.PENDING

    @model_validator(mode="after")
    def _no_self_dependency(self) -> Task:
        """Reject a task that depends on itself."""
        if self.id in self.depends_on:
            raise ValueError("task cannot depend on itself")
        return self


class ScheduledBlock(BaseModel):
    """A placement of one task into one contiguous time window."""

    model_config = ConfigDict(frozen=True)

    task_id: UUID
    window: TimeWindow


class UnscheduledTask(BaseModel):
    """A task an engine could not place, with the reason."""

    model_config = ConfigDict(frozen=True)

    task_id: UUID
    reason: UnscheduledReason


class ScheduleRequest(BaseModel):
    """Input to a scheduling engine: tasks plus available work windows."""

    model_config = ConfigDict(frozen=True)

    tasks: tuple[Task, ...] = ()
    work_windows: tuple[TimeWindow, ...] = ()

    @model_validator(mode="after")
    def _check_tasks(self) -> ScheduleRequest:
        """Require unique task ids and dependencies that exist in the request."""
        ids = {task.id for task in self.tasks}
        if len(ids) != len(self.tasks):
            raise ValueError("task ids must be unique")
        for task in self.tasks:
            unknown = task.depends_on - ids
            if unknown:
                names = sorted(str(dep) for dep in unknown)
                raise ValueError(f"task {task.id} depends on unknown tasks: {names}")
        return self


class ScheduleResult(BaseModel):
    """Output of a scheduling engine.

    Every task from the request appears exactly once: either in ``blocks``
    (sorted by start time) or in ``unscheduled`` with a reason.
    """

    model_config = ConfigDict(frozen=True)

    blocks: tuple[ScheduledBlock, ...] = ()
    unscheduled: tuple[UnscheduledTask, ...] = ()

    def block_for(self, task_id: UUID) -> ScheduledBlock | None:
        """Return the block for ``task_id``, or None if it was not scheduled."""
        for block in self.blocks:
            if block.task_id == task_id:
                return block
        return None

    def reason_for(self, task_id: UUID) -> UnscheduledReason | None:
        """Return why ``task_id`` was not scheduled, or None if it was."""
        for item in self.unscheduled:
            if item.task_id == task_id:
                return item.reason
        return None
