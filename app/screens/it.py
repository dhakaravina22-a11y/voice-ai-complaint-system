"""For IT agents."""
from __future__ import annotations

from ..console import GoBack
from ..models import Approval, Complaint, Work


class ITScreens:
    def _queue(self) -> None:
        filters: dict = {}
        while True:
            active = ", ".join(filters.values()) or "none"
            self.ui.heading(f"Complaint queue (filter: {active})")
            choice = self.ui.choose(["Open the list", "Filter by approval", "Filter by category",
                                     "Filter by priority", "Clear filters", "Back"])
            if choice == 0:
                c = self._pick_complaint("Complaint queue", self.s.it.queue(self.user, **filters))
                if c:
                    self._complaint_screen(c.id, self._it_actions)
            elif choice == 1:
                options = list(Approval)[:2]  # Rejected complaints are closed, so never in the queue.
                filters["approval"] = options[self.ui.choose(options)]
            elif choice == 2:
                filters["category"] = self._pick_category()
            elif choice == 3:
                filters["priority"] = self._pick_priority()
            elif choice == 4:
                filters.clear()
            else:
                return

    def _assigned(self) -> None:
        c = self._pick_complaint("My assigned complaints", self.s.it.assigned(self.user))
        if c:
            self._complaint_screen(c.id, self._it_actions)

    def _it_actions(self, c: Complaint) -> list:
        if c.work in (Work.CLOSED, Work.CANCELLED):
            return []
        s, u = self.s.it, self.user
        actions = []
        if c.work == Work.NEW:
            actions.append(("Take this complaint", lambda: self._take(c)))
        if c.agent_id == u.id and c.work == Work.IN_PROGRESS:
            actions.append(("Ask the employee", lambda: s.ask_employee(u, c.id, self.ui.ask("Question"))))
        if c.agent_id == u.id and c.work in (Work.IN_PROGRESS, Work.WAITING):
            actions.append(("Mark as resolved", lambda: s.resolve(u, c.id)))
        return actions + [("Add a comment", lambda: s.comment(u, c.id, self.ui.ask("Comment"))),
                          *self._edit_actions(c)]

    def _edit_actions(self, c: Complaint) -> list:
        s, u = self.s.it, self.user
        return [("Change category", lambda: s.set_category(u, c.id, self._pick_category())),
                ("Change priority", lambda: s.set_priority(u, c.id, self._pick_priority()))]

    def _take(self, c: Complaint) -> None:
        if c.approval == Approval.PENDING and not self.ui.yes(
                "The manager has not approved this yet. Start anyway?"):
            raise GoBack
        self.s.it.take(self.user, c.id)
