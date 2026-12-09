"""The main loop, and the menu for each role."""
from __future__ import annotations

from dataclasses import dataclass

from .console import Console, GoBack
from .models import AccessDenied, Role, User
from .screens.admin import AdminScreens
from .screens.approvals import ApprovalScreens
from .screens.auth import AuthScreens
from .screens.complaints import ComplaintScreens
from .screens.it import ITScreens
from .screens.voice import VoiceScreens
from .services.admin import AdminService
from .services.approvals import ApprovalService
from .services.auth import AuthService
from .services.complaints import ComplaintService
from .services.drafts import DraftService
from .services.it import ITService
from .services.reminders import ReminderService
from .services.reports import ReportService
from .speech import Recorder


@dataclass
class Services:
    auth: AuthService
    drafts: DraftService
    reminders: ReminderService
    complaints: ComplaintService
    approvals: ApprovalService
    it: ITService
    admin: AdminService
    reports: ReportService


class App(
    AuthScreens,
    VoiceScreens,
    ComplaintScreens,
    ApprovalScreens,
    ITScreens,
    AdminScreens,
):
    def __init__(self, console: Console, services: Services, recorder: Recorder):
        self.ui = console
        self.s = services
        self.recorder = recorder
        self.user: User | None = None

    def run(self) -> None:
        try:
            self.s.reminders.run()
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
            ("Record complaint", self._record),
            ("Use an audio file", self._audio_file),
            ("Type complaint", self._type),
            ("My complaints", self._my_complaints),
            ("Notifications", self._notifications),
        ]
        menus = {
            Role.EMPLOYEE: employee,
            Role.MANAGER: [
                ("Pending approvals", self._pending),
                ("Past decisions", self._decided),
                *employee,
            ],
            Role.IT_AGENT: [
                ("Complaint queue", self._queue),
                ("My assigned complaints", self._assigned),
                ("Reports", self._reports),
                ("Notifications", self._notifications),
            ],
            Role.ADMIN: [
                ("Manage users", self._users),
                ("Manage categories", self._categories),
                ("All complaints", self._all_complaints),
                ("Reports", self._reports),
                ("Notifications", self._notifications),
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
