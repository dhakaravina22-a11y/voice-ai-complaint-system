"""For the person who raised the complaint."""
from __future__ import annotations

from datetime import timedelta

from ..models import (FINISHED, AccessDenied, Approval, Complaint, Draft, Role, User, ValidationError,
                      Work)
from ..rules import SUBMISSION_RULES, Submission
from .base import Service


class ComplaintService(Service):
    """For the person who raised the complaint."""

    def __init__(self, db, notifier, clock, duplicate_hours: int = 24):
        super().__init__(db, notifier, clock)
        self._duplicate_hours = duplicate_hours

    def find_duplicate(self, user: User, draft: Draft) -> Complaint | None:
        since = self.clock() - timedelta(hours=self._duplicate_hours)
        for c in self.complaints.find(employee_id=user.id, category=draft.category):
            if c.work not in FINISHED and c.created_at >= since:
                return c
        return None

    def submit(self, user: User, draft: Draft) -> Complaint:
        with self.db.transaction():
            user = self._require(user, Role.EMPLOYEE, Role.MANAGER)
            existing = self.complaints.by_key(draft.key)
            if existing:
                return existing
            category = self.categories.by_name(draft.category)
            manager = self.users.get(user.manager_id) if user.manager_id else None
            SUBMISSION_RULES.enforce(Submission(draft, category, manager))
            complaint = self._complaint(self.complaints.add(
                submission_key=draft.key, employee_id=user.id, approver_id=manager.id,
                category_id=category.id, title=draft.title.strip(),
                description=draft.description.strip(), transcript=draft.transcript.strip(),
                seat=draft.seat.strip(), priority=draft.priority, approval=Approval.PENDING,
                work=Work.NEW, created_at=self.clock()))
            self._log(complaint, user.name, "Submitted the complaint")
            self.notifier.notify(
                [manager, *self._it_team()],
                f"{complaint.code} from {user.name}: {complaint.title}. Approval is Pending.")
            return complaint

    def mine(self, user: User) -> list[Complaint]:
        return self.complaints.find(employee_id=self._require(user).id)

    def open(self, user: User, complaint_id: int) -> Complaint:
        user = self._require(user)
        complaint = self._complaint(complaint_id)
        if user.role not in (Role.IT_AGENT, Role.ADMIN) and user.id not in (
                complaint.employee_id, complaint.approver_id):
            raise AccessDenied("You do not have access to this complaint.")
        return complaint

    def history(self, user: User, complaint_id: int) -> list:
        return self.activity.history(self.open(user, complaint_id).id)

    def comments(self, user: User, complaint_id: int) -> list:
        return self.activity.comments(self.open(user, complaint_id).id)

    def _own(self, user: User, complaint_id: int, *allowed: Work) -> tuple[User, Complaint]:
        user = self._require(user)
        complaint = self._complaint(complaint_id)
        if complaint.employee_id != user.id:
            raise AccessDenied("You can only do this on your own complaint.")
        if complaint.work not in allowed:
            raise ValidationError(f"This is not possible while the complaint is {complaint.work}.")
        return user, complaint

    def cancel(self, user: User, complaint_id: int) -> None:
        with self.db.transaction():
            user, c = self._own(user, complaint_id, Work.NEW)
            self.complaints.update(c.id, work=Work.CANCELLED)
            self._log(c, user.name, "Cancelled the complaint")
            self.notifier.notify([self.users.get(c.approver_id), *self._it_team()],
                                 f"{c.code} was cancelled by {user.name}.", email=False)

    def reply(self, user: User, complaint_id: int, text: str) -> None:
        if not text.strip():
            raise ValidationError("Please enter a reply.")
        with self.db.transaction():
            user, c = self._own(user, complaint_id, Work.WAITING)
            self.complaints.update(c.id, work=Work.IN_PROGRESS, waiting_since=None)
            self.activity.add_comment(c.id, user.id, text.strip(), self.clock())
            self._log(c, user.name, "Replied to IT")
            self.notifier.notify([self.users.get(c.agent_id)], f"{user.name} replied on {c.code}.")

    def confirm_fixed(self, user: User, complaint_id: int) -> None:
        with self.db.transaction():
            user, c = self._own(user, complaint_id, Work.RESOLVED)
            self.complaints.update(c.id, work=Work.CLOSED)
            self._log(c, user.name, "Confirmed the fix. Complaint closed")

    def reopen(self, user: User, complaint_id: int) -> None:
        with self.db.transaction():
            user, c = self._own(user, complaint_id, Work.RESOLVED)
            self.complaints.update(c.id, work=Work.IN_PROGRESS, resolved_at=None)
            self._log(c, user.name, "Said the problem is not fixed. Complaint reopened")
            self.notifier.notify([self.users.get(c.agent_id)], f"{c.code} was reopened by {user.name}.")
