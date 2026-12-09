"""First-time setup, sign-up and login."""
from __future__ import annotations

from ..models import AppError, Role

DEMO_PASSWORD = "Demo@1234"


class AuthScreens:
    def _first_run(self) -> None:
        while not self.s.auth.has_users():
            self.ui.heading("First-time setup")
            if self.ui.choose(["Create demo accounts for every role",
                               "Create my own administrator account"]) == 0:
                self.ui.attempt(self._create_demo)
            else:
                self.ui.attempt(lambda: self._register(Role.ADMIN))

    def _create_demo(self) -> None:
        add = self.s.auth.register
        add("Admin", "admin@test.com", DEMO_PASSWORD, Role.ADMIN)
        head = add("Meera", "head@test.com", DEMO_PASSWORD, Role.MANAGER)
        manager = add("Karan", "manager@test.com", DEMO_PASSWORD, Role.MANAGER, head.id)
        add("Asha", "asha@test.com", DEMO_PASSWORD, Role.EMPLOYEE, manager.id)
        add("Vikram", "it1@test.com", DEMO_PASSWORD, Role.IT_AGENT)
        add("Neha", "it2@test.com", DEMO_PASSWORD, Role.IT_AGENT)
        self.ui.show(f"\nDemo accounts created. The password for all of them is {DEMO_PASSWORD}")
        self.ui.table(["Role", "Email"], [[u.role, u.email] for u in self.s.auth.users.all()])

    def _register(self, role: Role = Role.EMPLOYEE) -> None:
        name = self.ui.ask("Name")
        email = self.ui.ask("Email")
        password = self.ui.password("Password (at least 8 characters)")
        if password != self.ui.password("Password again"):
            raise AppError("The passwords do not match.")
        self.s.auth.register(name, email, password, role)
        self.ui.show("\nAccount created. You can now log in.")

    def _sign_up(self) -> None:
        self._register()
        self.ui.show("The administrator must assign your manager before you can submit a complaint.")

    def _login(self) -> None:
        email = self.ui.ask("Email")
        self.user = self.s.auth.login(email, self.ui.password("Password"))
        self.s.reminders.run()
        unread = self.s.auth.unread_count(self.user)
        self.ui.show(f"\nWelcome, {self.user.name} ({self.user.role}). "
                     f"You have {unread} new notification{'' if unread == 1 else 's'}.")

    def _notifications(self) -> None:
        self.ui.heading("Notifications")
        items = self.s.auth.read_notifications(self.user)
        for n in items:
            self.ui.show(f"{'  ' if n['is_read'] else '* '}{n['created_at'][:16].replace('T', ' ')}  {n['message']}")
        if not items:
            self.ui.show("You have no notifications.")
