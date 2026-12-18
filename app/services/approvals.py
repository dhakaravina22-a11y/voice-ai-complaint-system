"""For managers."""
from __future__ import annotations

from ..models import FINISHED, Approval, Complaint, Role, User, Work
from ..rules import DECISION_RULES, Decision
from .base import Service


class ApprovalService(Service):
    """For managers."""

    def pending(self, user: User) -> list[Complaint]:
        user = self._require(user, Role.MANAGER)
        found = self.complaints.find(approver_id=user.id, approval=Approval.PENDING)
        return [c for c in found if c.work not in FINISHED]

    def decided(self, user: User) -> list[Complaint]:
        user = self._require(user, Role.MANAGER)
        return [c for c in self.complaints.find(approver_id=user.id) if c.approval != Approval.PENDING]

    def approve(self, user: User, complaint_id: int) -> None:
        self._decide(user, complaint_id, True, "")

    def reject(self, user: User, complaint_id: int, reason: str) -> None:
        self._decide(user, complaint_id, False, reason)

    def _decide(self, user: User, complaint_id: int, approve: bool, reason: str) -> None:
        with self.db.transaction():
            user = self._require(user, Role.MANAGER)
            c = self._complaint(complaint_id)
            DECISION_RULES.enforce(Decision(c, user, approve, reason))
            if approve:
                self.complaints.update(c.id, approval=Approval.APPROVED)
                self._log(c, user.name, "Approved the complaint")
                message = f"{c.code} was approved by {user.name}."
            else:
                self.complaints.update(c.id, approval=Approval.REJECTED, work=Work.CLOSED,
                                       rejection_reason=reason.strip())
                self._log(c, user.name, f"Rejected the complaint: {reason.strip()}")
                message = f"{c.code} was rejected by {user.name}. Reason: {reason.strip()}"
            self.notifier.notify([self.users.get(c.employee_id), *self._it_team()], message)
