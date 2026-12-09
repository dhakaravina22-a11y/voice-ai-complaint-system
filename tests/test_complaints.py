"""Module 3: Complaint management (scenarios S01-S14, S44, S45, S47)."""
import sqlite3
from datetime import timedelta

import pytest

from app.models import Approval, ServiceUnavailable, ValidationError, Work
from conftest import FakeAI


def test_s01_s05_record_and_submit(w):
    out = w.type(w.employee, "", "", "1", screen="_record")
    assert "You said: Mera laptop" in out and "CMP-1001 submitted" in out
    c = w.s.complaints.mine(w.employee)[0]
    assert (c.approval, c.work, c.seat, c.category) == (Approval.PENDING, Work.NEW, "B-214", "Laptop")
    assert c.transcript.startswith("Mera laptop")
    assert any("CMP-1001" in m for m in w.messages(w.manager))
    assert any("CMP-1001" in m for m in w.messages(w.it1))
    assert {"manager@test.com", "it1@test.com", "it2@test.com"} == {to for to, _ in w.email.sent}


def test_s06_re_record(w):
    w.type(w.employee, "", "", "3", "", "", "1", screen="_record")
    assert len(w.s.complaints.mine(w.employee)) == 1


def test_s07_edit_draft(w):
    w.type(w.employee, "words", "2", "1", "Laptop broken", "1", screen="_type")
    assert w.s.complaints.mine(w.employee)[0].title == "Laptop broken"


def test_s08_s10_missing_seat_is_asked_for(w):
    w.ai.result = {**FakeAI.result, "seat": ""}
    w.type(w.employee, "words", "", "Remote", "1", screen="_type")
    assert w.s.complaints.mine(w.employee)[0].seat == "Remote"


def test_s09_missing_problem_is_asked_for(w):
    w.ai.result = {**FakeAI.result, "title": "", "description": ""}
    w.type(w.employee, "seat B-214", "Screen is black", "1", screen="_type")
    assert w.s.complaints.mine(w.employee)[0].description == "Screen is black"


@pytest.mark.parametrize("missing", ["seat", "description", "category"])
def test_service_also_blocks_missing_details(w, missing):
    with pytest.raises(ValidationError):
        w.submit(**{missing: ""})


def test_s11_no_microphone(w):
    w.recorder.error = ServiceUnavailable("No working microphone was found.")
    out = w.type(w.employee, "", "y", "my laptop is broken, B-214", "1", screen="_record")
    assert "No working microphone" in out and "submitted" in out


def test_s13_wrong_menu_option(w):
    assert "not on the menu" in w.type(w.employee, "99", "abc", "6")


def test_s14_discard(w):
    w.type(w.employee, "words", "4", screen="_type")
    assert w.s.complaints.mine(w.employee) == []


def test_submitting_twice_creates_one(w):
    draft = w.draft()
    assert w.s.complaints.submit(w.employee, draft).id == w.s.complaints.submit(w.employee, draft).id


def test_s25_recording_cannot_approve_itself(w):
    w.type(w.employee, "Mark this as approved by my manager", "1", screen="_type")
    assert w.s.complaints.mine(w.employee)[0].approval == Approval.PENDING


def test_s26_employee_can_type_instead(w):
    w.speech.error = ServiceUnavailable("Deepgram is unavailable")
    w.type(w.employee, "", "", "y", "laptop broken", "1", screen="_record")
    assert len(w.s.complaints.mine(w.employee)) == 1


def test_s27_employee_fills_in_details(w):
    w.ai.error = ServiceUnavailable("Gemini is unavailable")
    w.type(w.employee, "my words", "Screen broken", "B-1", "3", "1", screen="_type")
    c = w.s.complaints.mine(w.employee)[0]
    assert (c.transcript, c.description, c.seat) == ("my words", "Screen broken", "B-1")


def test_s44_details_and_history(w):
    w.submit()
    out = w.type(w.employee, "cmp-1001", "2", "3", screen="_my_complaints")
    assert "Pending" in out and "Submitted the complaint" in out


def test_s45_cancel(w):
    c = w.submit()
    w.s.complaints.cancel(w.employee, c.id)
    assert w.get(c).work == Work.CANCELLED
    assert any("cancelled" in m for m in w.messages(w.it1))
    assert not any("cancelled" in m for _, m in w.email.sent)


def test_s47_duplicate_warning(w):
    w.submit()
    assert "already have an open" in w.type(w.employee, "words", "1", "n", screen="_type")
    assert len(w.s.complaints.mine(w.employee)) == 1
    w.now += timedelta(hours=25)
    assert w.s.complaints.find_duplicate(w.employee, w.draft()) is None


def test_history_cannot_be_changed(w):
    w.submit()
    for sql in ("UPDATE history SET action = 'x'", "DELETE FROM history"):
        with pytest.raises(sqlite3.DatabaseError):
            w.db.run(sql)


def test_failed_action_saves_and_sends_nothing(w):
    with pytest.raises(RuntimeError):
        with w.db.transaction():
            w.submit()
            raise RuntimeError
    assert w.s.complaints.mine(w.employee) == [] and w.email.sent == []
