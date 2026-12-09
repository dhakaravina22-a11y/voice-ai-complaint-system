"""Plain data objects shared by every layer."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class AppError(Exception):
    """A problem whose message is safe and useful to show to the user."""


class AccessDenied(AppError):
    pass


class ValidationError(AppError):
    pass


class ServiceUnavailable(AppError):
    """Deepgram, Gemini or the microphone could not be used."""


class Role(StrEnum):
    EMPLOYEE = "Employee"
    MANAGER = "Manager"
    IT_AGENT = "IT Agent"
    ADMIN = "Administrator"


class Approval(StrEnum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class Work(StrEnum):
    NEW = "New"
    IN_PROGRESS = "In progress"
    WAITING = "Waiting for employee"
    RESOLVED = "Resolved"
    CLOSED = "Closed"
    CANCELLED = "Cancelled"


FINISHED = (Work.CLOSED, Work.CANCELLED)


class Priority(StrEnum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


OTHER_CATEGORY = "Other"
DEFAULT_CATEGORIES = [
    "Laptop", "Software License", "Network", "Account and Access", "Accessories", OTHER_CATEGORY,
]


@dataclass
class User:
    id: int
    name: str
    email: str
    password_hash: str
    role: Role
    manager_id: int | None
    active: bool


@dataclass
class Category:
    id: int
    name: str
    active: bool


@dataclass
class Complaint:
    id: int
    submission_key: str
    employee_id: int
    approver_id: int
    agent_id: int | None
    category_id: int
    title: str
    description: str
    transcript: str
    seat: str
    priority: Priority
    approval: Approval
    work: Work
    rejection_reason: str | None
    created_at: datetime
    waiting_since: datetime | None
    resolved_at: datetime | None
    # Filled in by joins, for display.
    category: str = ""
    employee_name: str = ""
    approver_name: str = ""
    agent_name: str | None = None

    @property
    def code(self) -> str:
        return f"CMP-{1000 + self.id}"


@dataclass
class Draft:
    """A complaint that the employee has not confirmed yet."""
    transcript: str = ""
    title: str = ""
    description: str = ""
    seat: str = ""
    category: str = ""
    priority: Priority = Priority.MEDIUM
    it_related: bool = True
    multiple_problems: bool = False
    # The same draft can only ever create one complaint.
    key: str = field(default_factory=lambda: uuid.uuid4().hex)
