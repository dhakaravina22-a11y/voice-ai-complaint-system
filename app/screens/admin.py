"""For administrators, and the reports."""
from __future__ import annotations

from ..models import AppError, Role, User, Work


class AdminScreens:
    def _reports(self) -> None:
        r = self.s.reports.summary(self.user)
        self.ui.heading("Reports")
        self.ui.show(f"Total complaints:      {r['total']}")
        self.ui.show(f"Waiting for approval:  {r['awaiting_approval']}")
        hours = r["average_hours"]
        self.ui.show(f"Average time to fix:   {'no data yet' if hours is None else f'{hours:.1f} hours'}")
        for title, key in (("Category", "by_category"), ("Approval", "by_approval"), ("Work status", "by_work")):
            if r[key]:
                self.ui.show()
                self.ui.table([title, "Complaints"], [[k, v] for k, v in r[key].items()])

    def _all_complaints(self) -> None:
        c = self._pick_complaint("All complaints", self.s.it.everything(self.user))
        if c:
            self._complaint_screen(c.id, lambda x: [] if x.work in (Work.CLOSED, Work.CANCELLED)
                                   else self._edit_actions(x))

    def _pick_user(self, users: list[User], prompt: str) -> User:
        if not users:
            raise AppError("There is nobody to choose.")
        self.ui.show(f"\n{prompt}")
        return users[self.ui.choose([f"{u.name} ({u.email})" for u in users])]

    def _users(self) -> None:
        while True:
            users = self.s.admin.list_users(self.user)
            names = {u.id: u.name for u in users}
            self.ui.heading("Users")
            self.ui.table(["Name", "Email", "Role", "Manager", "Active"],
                          [[u.name, u.email, u.role, names.get(u.manager_id, "-"),
                            "Yes" if u.active else "No"] for u in users])
            self.ui.show()
            choice = self.ui.choose(["Change role", "Change manager", "Activate or deactivate", "Back"])
            if choice == 3:
                return
            self.ui.attempt([self._change_role, self._change_manager, self._toggle_user][choice])

    def _change_role(self) -> None:
        user = self._pick_user(self.s.admin.list_users(self.user), "Whose role?")
        roles = list(Role)
        self.s.admin.set_role(self.user, user.id, roles[self.ui.choose(roles)])
        self.ui.show("Role updated.")

    def _change_manager(self) -> None:
        users = self.s.admin.list_users(self.user)
        user = self._pick_user(users, "Whose manager?")
        manager = self._pick_user([u for u in users if u.role == Role.MANAGER and u.active], "New manager:")
        self.s.admin.set_manager(self.user, user.id, manager.id)
        self.ui.show("Manager updated.")

    def _toggle_user(self) -> None:
        user = self._pick_user(self.s.admin.list_users(self.user), "Which user?")
        self.s.admin.set_active(self.user, user.id, not user.active)
        self.ui.show("Deactivated." if user.active else "Activated.")

    def _categories(self) -> None:
        while True:
            items = self.s.admin.list_categories(self.user)
            self.ui.heading("Categories")
            self.ui.table(["Name", "Active"], [[c.name, "Yes" if c.active else "No"] for c in items])
            self.ui.show()
            choice = self.ui.choose(["Add", "Rename", "Activate or disable", "Back"])
            if choice == 3:
                return
            self.ui.attempt(lambda: self._change_category(choice, items))

    def _change_category(self, choice: int, items: list) -> None:
        if choice == 0:
            return self.s.admin.add_category(self.user, self.ui.ask("Name"))
        item = items[self.ui.choose([c.name for c in items])]
        if choice == 1:
            self.s.admin.rename_category(self.user, item.name, self.ui.ask("New name"))
        else:
            self.s.admin.set_category_active(self.user, item.name, not item.active)
