"""For IT agents."""
from __future__ import annotations

from ..models import (FINISHED, AccessDenied, Approval, Complaint, Priority, Role, User,
                      ValidationError, Work)
from .base import Service


class ITService(Service):
    """For IT agents."""

    def queue(self, user: User, approval=None, category=None, priority=None) -> list[Complaint]:
        self._require(user, Role.IT_AGENT, Role.ADMIN)
        found = self.complaints.find(approval=approval, category=category, priority=priority)
        return [c for c in found if c.work not in FINISHED]

    def everything(self, user: User) -> list[Complaint]:
        self._require(user, Role.IT_AGENT, Role.ADMIN)
        return self.complaints.find()

    def assigned(self, user: User) -> list[Complaint]:
        user = self._require(user, Role.IT_AGENT)
        return [c for c in self.complaints.find(agent_id=user.id) if c.work not in FINISHED]

    def take(self, user: User, complaint_id: int) -> None:
        with self.db.transaction():
            user = self._require(user, Role.IT_AGENT)
            c = self._complaint(complaint_id)
            if c.agent_id:
                raise ValidationError(f"{c.code} has already been taken by {c.agent_name}.")
            if c.work != Work.NEW:
                raise ValidationError(f"{c.code} is {c.work}.")
            self.complaints.update(c.id, agent_id=user.id, work=Work.IN_PROGRESS)
            note = " before the manager had approved it" if c.approval == Approval.PENDING else ""
            self._log(c, user.name, f"Started work{note}")

    def _working(self, user: User, complaint_id: int, *allowed: Work) -> tuple[User, Complaint]:
        user = self._require(user, Role.IT_AGENT)
        c = self._complaint(complaint_id)
        if c.agent_id != user.id:
            raise AccessDenied("This complaint is not assigned to you.")
        if c.work not in allowed:
            raise ValidationError(f"This is not possible while the complaint is {c.work}.")
        return user, c

    def ask_employee(self, user: User, complaint_id: int, question: str) -> None:
        if not question.strip():
            raise ValidationError("Please enter a question.")
        with self.db.transaction():
            user, c = self._working(user, complaint_id, Work.IN_PROGRESS)
            self.complaints.update(c.id, work=Work.WAITING, waiting_since=self.clock())
            self.activity.add_comment(c.id, user.id, question.strip(), self.clock())
            self._log(c, user.name, "Asked the employee for information")
            self.notifier.notify([self.users.get(c.employee_id)],
                                 f"IT needs information on {c.code}: {question.strip()}")

    def resolve(self, user: User, complaint_id: int) -> None:
        with self.db.transaction():
            user, c = self._working(user, complaint_id, Work.IN_PROGRESS, Work.WAITING)
            self.complaints.update(c.id, work=Work.RESOLVED, waiting_since=None,
                                   resolved_at=self.clock())
            self._log(c, user.name, "Resolved the complaint")
            self.notifier.notify([self.users.get(c.employee_id)],
                                 f"{c.code} is resolved. Please confirm that the problem is fixed.")

    def _open_for_edit(self, user: User, complaint_id: int) -> tuple[User, Complaint]:
        user = self._require(user, Role.IT_AGENT, Role.ADMIN)
        c = self._complaint(complaint_id)
        if c.work in FINISHED:
            raise ValidationError(f"{c.code} is {c.work}.")
        return user, c

    def set_category(self, user: User, complaint_id: int, name: str) -> None:
        with self.db.transaction():
            user, c = self._open_for_edit(user, complaint_id)
            category = self.categories.by_name(name)
            if category is None or not category.active:
                raise ValidationError("Please choose a category from the list.")
            self.complaints.update(c.id, category_id=category.id)
            self._log(c, user.name, f"Changed category from {c.category} to {category.name}")

    def set_priority(self, user: User, complaint_id: int, priority: Priority) -> None:
        with self.db.transaction():
            user, c = self._open_for_edit(user, complaint_id)
            self.complaints.update(c.id, priority=priority)
            self._log(c, user.name, f"Changed priority from {c.priority} to {priority}")

    def comment(self, user: User, complaint_id: int, text: str) -> None:
        if not text.strip():
            raise ValidationError("Please enter a comment.")
        with self.db.transaction():
            user, c = self._open_for_edit(user, complaint_id)
            self.activity.add_comment(c.id, user.id, text.strip(), self.clock())
            self._log(c, user.name, "Added a comment")
