"""Stand-ins and a ready-made team for the tests. No internet or microphone needed."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.console import Console
from app.database import Database
from app.menus import App
from app.models import Role
from main import build_services

PASSWORD = "Password123"


class World:
    def __init__(self, path=":memory:"):
        self.now = datetime(2026, 12, 7, 10, 0)  # A Monday
        self.db = Database(path)
        self.s = build_services(self.db, clock=lambda: self.now)
        self.admin = self.add("admin", Role.ADMIN)
        self.head = self.add("head", Role.MANAGER)
        self.manager = self.add("manager", Role.MANAGER, self.head)
        self.other_manager = self.add("other", Role.MANAGER, self.head)
        self.employee = self.add("asha", Role.EMPLOYEE, self.manager)
        self.it1 = self.add("it1", Role.IT_AGENT)
        self.it2 = self.add("it2", Role.IT_AGENT)

    def add(self, name, role, manager=None):
        return self.s.auth.register(name, f"{name}@test.com", PASSWORD, role, manager and manager.id)

    def type(self, user, *answers, screen=None):
        """Drive the real screens with typed answers, and return what was printed."""
        out, left = [], list(answers)
        app = App(Console(lambda prompt: left.pop(0), out.append), self.s)
        app.user = user
        if screen:
            app.ui.attempt(getattr(app, screen))
        else:
            app._session()
        assert not left, f"Unused answers: {left}"
        return "\n".join(out)


@pytest.fixture
def w():
    return World()
