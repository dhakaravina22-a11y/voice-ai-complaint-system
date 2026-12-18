"""Stand-ins and a ready-made team for the tests. No internet or microphone needed."""
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.ai import AIService
from app.console import Console
from app.database import Database
from app.menus import App
from app.models import Draft, Role
from app.speech import SpeechToTextService
from main import build_services

PASSWORD = "Password123"


class FakeSpeech(SpeechToTextService):
    text, error = "Mera laptop kaam nahi kar raha hai, my seat is B-214", None

    def transcribe(self, audio, content_type):
        if self.error:
            raise self.error
        return self.text


class FakeAI(AIService):
    error = None
    result = dict(title="Laptop not working", description="The laptop is not working.",
                  seat="B-214", category="Laptop")

    def draft(self, transcript, categories):
        if self.error:
            raise self.error
        self.categories = categories
        return Draft(transcript=transcript, **self.result)


class FakeRecorder:
    error = None

    def record(self, wait_for_stop):
        if self.error:
            raise self.error
        wait_for_stop()
        return b"audio"


class FakeEmail:
    def __init__(self):
        self.sent = []

    def send(self, user, message):
        self.sent.append((user.email, message))


class World:
    def __init__(self, path=":memory:"):
        self.now = datetime(2026, 12, 7, 10, 0)  # A Monday
        self.db = Database(path)
        self.speech, self.ai, self.email = FakeSpeech(), FakeAI(), FakeEmail()
        self.recorder = FakeRecorder()
        self.s = self.services(self.db)
        self.admin = self.add("admin", Role.ADMIN)
        self.head = self.add("head", Role.MANAGER)
        self.manager = self.add("manager", Role.MANAGER, self.head)
        self.other_manager = self.add("other", Role.MANAGER, self.head)
        self.employee = self.add("asha", Role.EMPLOYEE, self.manager)
        self.it1 = self.add("it1", Role.IT_AGENT)
        self.it2 = self.add("it2", Role.IT_AGENT)

    def services(self, db):
        return build_services(db, SimpleNamespace(duplicate_hours=24), self.speech, self.ai,
                              self.email, clock=lambda: self.now)

    def add(self, name, role, manager=None):
        return self.s.auth.register(name, f"{name}@test.com", PASSWORD, role, manager and manager.id)

    def draft(self, **changes):
        return Draft(**{**dict(transcript="words", **FakeAI.result), **changes})

    def submit(self, user=None, **changes):
        return self.s.complaints.submit(user or self.employee, self.draft(**changes))

    def get(self, c):
        return self.s.complaints.complaints.get(c.id)

    def messages(self, user):
        return [n["message"] for n in self.s.auth.activity.notifications(user.id)]

    def actions(self, c):
        return [h["action"] for h in self.s.complaints.history(self.admin, c.id)]

    def type(self, user, *answers, screen=None):
        """Drive the real screens with typed answers, and return what was printed."""
        out, left = [], list(answers)
        app = App(Console(lambda prompt: left.pop(0), out.append), self.s, self.recorder)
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
