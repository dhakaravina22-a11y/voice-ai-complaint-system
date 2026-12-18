"""Reminders, and closing complaints that nobody replied to."""
from __future__ import annotations

from ..models import FINISHED, Approval, Complaint, Work
from ..rules import working_days_between
from .base import Service


class ReminderService(Service):
    """Runs each time the application starts and each time somebody logs in."""

    APPROVAL_DAYS, REPLY_DAYS, AUTO_CLOSE_DAYS = 1, 2, 3

    def run(self) -> None:
        with self.db.transaction():
            for c in self.complaints.find():
                if c.work in FINISHED:
                    continue
                if c.approval == Approval.PENDING and self._older(c.created_at, self.APPROVAL_DAYS):
                    self._remind(c, "approval", c.approver_id, f"{c.code} is waiting for your approval.")
                if c.work == Work.WAITING and self._older(c.waiting_since, self.REPLY_DAYS):
                    self._remind(c, "reply", c.employee_id, f"IT is waiting for your reply on {c.code}.")
                if c.work == Work.RESOLVED and self._older(c.resolved_at, self.AUTO_CLOSE_DAYS):
                    self.complaints.update(c.id, work=Work.CLOSED)
                    self._log(c, "System", "Closed after three working days without a reply")

    def _older(self, start, days: int) -> bool:
        return start is not None and working_days_between(start, self.clock()) > days

    def _remind(self, c: Complaint, kind: str, user_id: int, message: str) -> None:
        last = self.activity.last_reminder(c.id, kind)
        if last and working_days_between(last, self.clock()) < 1:
            return  # At most one reminder per working day.
        self.activity.set_reminder(c.id, kind, self.clock())
        self.notifier.notify([self.users.get(user_id)], "Reminder: " + message)
