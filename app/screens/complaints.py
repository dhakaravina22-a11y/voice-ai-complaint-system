"""Submitting complaints, and looking at them."""
from __future__ import annotations

from ..models import Complaint, Draft, Work


class ComplaintScreens:
    def _submit(self, draft: Draft) -> None:
        duplicate = self.s.complaints.find_duplicate(self.user, draft)
        if duplicate:
            self.ui.show(f"\nYou already have an open {draft.category} complaint: "
                         f"{duplicate.code}, {duplicate.title} ({duplicate.work}).")
            if not self.ui.yes("Submit this one as well?"):
                return
        c = self.s.complaints.submit(self.user, draft)
        self.ui.show(f"\nComplaint {c.code} submitted.\nSent to: {c.approver_name} (your manager) and the IT team"
                     f"\nApproval: {c.approval}   Work: {c.work}")

    def _pick_complaint(self, title: str, complaints: list[Complaint]) -> Complaint | None:
        self.ui.heading(title)
        if not complaints:
            self.ui.show("There are no complaints to show.")
            return None
        self.ui.table(["ID", "Title", "Employee", "Category", "Priority", "Approval", "Work"],
                      [[c.code, c.title, c.employee_name, c.category, c.priority, c.approval, c.work]
                       for c in complaints])
        while True:
            answer = self.ui.ask("\nComplaint ID to open, or B to go back").upper()
            if answer in ("B", "BACK"):
                return None
            digits = answer.removeprefix("CMP-")
            if digits.isascii() and digits.isdigit():
                found = [c for c in complaints if c.id == int(digits) - 1000]
                if found:
                    return found[0]
            self.ui.show("That ID is not in the list.")

    def _details(self, complaint_id: int) -> Complaint:
        c = self.s.complaints.open(self.user, complaint_id)
        self.ui.heading(f"{c.code}: {c.title}")
        lines = [("Employee", c.employee_name), ("Seat", c.seat), ("Description", c.description),
                 ("Their words", c.transcript), ("Category", c.category), ("Priority", c.priority),
                 ("Approval", f"{c.approval} ({c.approver_name})"), ("Work", c.work)]
        if c.rejection_reason:
            lines.append(("Reason", c.rejection_reason))
        if c.agent_name:
            lines.append(("IT agent", c.agent_name))
        for label, value in lines:
            self.ui.show(f"{label + ':':<13}{value}")
        comments = self.s.complaints.comments(self.user, c.id)
        if comments:
            self.ui.show("\nComments")
            for m in comments:
                self.ui.show(f"  {m['author']}: {m['text']}")
        return c

    def _history(self, c: Complaint) -> None:
        self.ui.show("\nHistory")
        for h in self.s.complaints.history(self.user, c.id):
            self.ui.show(f"  {h['created_at'][:16].replace('T', ' ')}  {h['actor']}: {h['action']}")

    def _complaint_screen(self, complaint_id: int, actions_for) -> None:
        """Show a complaint with the actions allowed in its current state, until the user goes back."""
        while True:
            c = self._details(complaint_id)
            actions = [*actions_for(c), ("History", lambda: self._history(c))]
            self.ui.show()
            choice = self.ui.choose([label for label, _ in actions] + ["Back"])
            if choice == len(actions):
                return
            if self.ui.attempt(actions[choice][1]) and choice < len(actions) - 1:
                self.ui.show("\nDone.")

    def _my_complaints(self) -> None:
        c = self._pick_complaint("My complaints", self.s.complaints.mine(self.user))
        if c:
            self._complaint_screen(c.id, self._employee_actions)

    def _employee_actions(self, c: Complaint) -> list:
        s, u = self.s.complaints, self.user
        return {
            Work.NEW: [("Cancel complaint", lambda: s.cancel(u, c.id))],
            Work.WAITING: [("Reply to IT", lambda: s.reply(u, c.id, self.ui.ask("Reply")))],
            Work.RESOLVED: [("Yes, it is fixed", lambda: s.confirm_fixed(u, c.id)),
                            ("No, it is not fixed", lambda: s.reopen(u, c.id))],
        }.get(c.work, [])
