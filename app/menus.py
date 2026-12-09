"""The main loop, and the menu for each role."""
from __future__ import annotations

from dataclasses import dataclass

from .console import Console, GoBack
from .models import AccessDenied, Role, User
from .screens.auth import AuthScreens
from .services.auth import AuthService


@dataclass
class Services:
    auth: AuthService


class App(
    AuthScreens,
):
    def __init__(self, console: Console, services: Services):
        self.ui = console
        self.s = services
        self.user: User | None = None

    def run(self) -> None:
        try:
            if not self.s.auth.has_users():
                self._first_run()
            while True:
                self.ui.heading("Voice AI Complaint System")
                choice = self.ui.choose(["Login", "Sign Up", "Exit"])
                if choice == 0:
                    if self.ui.attempt(self._login):
                        self._session()
                elif choice == 1:
                    self.ui.attempt(self._sign_up)
                else:
                    break
        except (GoBack, EOFError):
            pass
        self.ui.show("Goodbye.")

    def _session(self) -> None:
        employee = [
        ]
        menus = {
            Role.EMPLOYEE: employee,
            Role.MANAGER: [
                *employee,
            ],
            Role.IT_AGENT: [
            ],
            Role.ADMIN: [
            ],
        }
        while True:
            try:
                self.user = self.s.auth.refresh(self.user)
            except AccessDenied:
                self.ui.show("\nYour account is no longer active.")
                return
            options = menus[self.user.role]
            self.ui.heading(f"{self.user.role} menu")
            try:
                choice = self.ui.choose([label for label, _ in options] + ["Logout"])
            except GoBack:
                return
            if choice == len(options):
                return
            self.ui.attempt(options[choice][1])
