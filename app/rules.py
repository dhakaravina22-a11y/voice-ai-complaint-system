"""Business rules. Each rule checks one thing and returns a message if it is broken."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import FINISHED, Approval, Category, Complaint, Draft, User, ValidationError


@dataclass
class Submission:
    draft: Draft
    category: Category | None
    manager: User | None


@dataclass
class Decision:
    complaint: Complaint
    manager: User
    approve: bool
    reason: str


class Rule(ABC):
    @abstractmethod
    def check(self, subject) -> str | None: ...


class RuleEngine:
    def __init__(self, rules: list[Rule]):
        self._rules = rules

    def enforce(self, subject) -> None:
        problems = [p for p in (rule.check(subject) for rule in self._rules) if p]
        if problems:
            raise ValidationError("\n".join(problems))


# --- Before a complaint is submitted ---

class DescriptionRequired(Rule):
    def check(self, s: Submission):
        if not s.draft.title.strip() or not s.draft.description.strip():
            return "Please describe the problem."


class SeatRequired(Rule):
    def check(self, s: Submission):
        if not s.draft.seat.strip():
            return "Please give a seat number, or enter Remote."


class CategoryAllowed(Rule):
    def check(self, s: Submission):
        if s.category is None or not s.category.active:
            return "Please choose a category from the list."


class ManagerAssigned(Rule):
    def check(self, s: Submission):
        if s.manager is None or not s.manager.active:
            return "You have no manager assigned. Please contact the administrator."


# --- Before a manager's decision is saved ---

class NotOwnComplaint(Rule):
    def check(self, d: Decision):
        if d.complaint.employee_id == d.manager.id:
            return "You cannot decide on your own complaint."


class OnlyAssignedManager(Rule):
    def check(self, d: Decision):
        if d.complaint.approver_id != d.manager.id:
            return "This complaint belongs to another team."


class StillUndecided(Rule):
    def check(self, d: Decision):
        if d.complaint.work in FINISHED or d.complaint.approval != Approval.PENDING:
            return "This complaint can no longer be approved or rejected."


class RejectionNeedsReason(Rule):
    def check(self, d: Decision):
        if not d.approve and not d.reason.strip():
            return "Please give a reason for rejecting."


SUBMISSION_RULES = RuleEngine([DescriptionRequired(), SeatRequired(), CategoryAllowed(), ManagerAssigned()])
DECISION_RULES = RuleEngine([NotOwnComplaint(), OnlyAssignedManager(), StillUndecided(), RejectionNeedsReason()])


# --- Time ---

def working_days_between(start: datetime, end: datetime) -> float:
    """Days elapsed, skipping Saturdays and Sundays."""
    total = timedelta()
    while start < end:
        midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time())
        stop = min(midnight, end)
        if start.weekday() < 5:
            total += stop - start
        start = stop
    return total / timedelta(days=1)
