"""For managers."""
from __future__ import annotations

from ..models import Approval, Complaint, Work


class ApprovalScreens:
    def _pending(self) -> None:
        c = self._pick_complaint("Pending approvals", self.s.approvals.pending(self.user))
        if c:
            self._complaint_screen(c.id, self._manager_actions)

    def _decided(self) -> None:
        c = self._pick_complaint("Past decisions", self.s.approvals.decided(self.user))
        if c:
            self._complaint_screen(c.id, self._manager_actions)

    def _manager_actions(self, c: Complaint) -> list:
        if c.approval != Approval.PENDING or c.work in (Work.CLOSED, Work.CANCELLED):
            return []
        s, u = self.s.approvals, self.user
        return [("Approve", lambda: s.approve(u, c.id)),
                ("Reject", lambda: s.reject(u, c.id, self.ui.ask("Reason for rejecting")))]
