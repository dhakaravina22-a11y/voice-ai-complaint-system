"""Module 5: IT queue (scenarios S36-S43, S46)."""
from datetime import timedelta

import pytest
from conftest import World

from app.database import Database
from app.models import AccessDenied, Approval, Priority, ValidationError, Work


def test_s36_filters(w):
    a, b = w.submit(), w.submit(category="Network")
    w.s.approvals.approve(w.manager, a.id)
    assert [c.id for c in w.s.it.queue(w.it1, approval=Approval.APPROVED, category="Laptop")] == [a.id]
    assert [c.id for c in w.s.it.queue(w.it1)] == [b.id, a.id]


def test_s37_s38_s39_take(w):
    c = w.submit()
    w.type(w.it1, "1", "1001", "1", "n", "6", "6", screen="_queue")
    assert w.get(c).work == Work.NEW
    w.type(w.it1, "1", "1001", "1", "y", "7", "6", screen="_queue")
    assert (w.get(c).work, w.get(c).agent_id) == (Work.IN_PROGRESS, w.it1.id)
    assert any("before the manager had approved" in a for a in w.actions(c))


def test_s40_two_agents_on_two_connections(tmp_path):
    w = World(tmp_path / "x.db")
    c = w.submit()
    second = w.services(Database(tmp_path / "x.db"))
    w.s.it.take(w.it1, c.id)
    with pytest.raises(ValidationError, match="it1"):
        second.it.take(w.it2, c.id)


def test_s41_change_category(w):
    c = w.submit()
    w.s.it.set_category(w.it1, c.id, "Network")
    w.s.it.set_priority(w.it1, c.id, Priority.HIGH)
    assert (w.get(c).category, w.get(c).priority) == ("Network", Priority.HIGH)
    assert any("from Laptop to Network" in a for a in w.actions(c))


def test_s42_question_reply_and_reminder(w):
    c = w.submit()
    w.s.it.take(w.it1, c.id)
    with pytest.raises(AccessDenied):
        w.s.it.ask_employee(w.it2, c.id, "Which model?")
    w.s.it.ask_employee(w.it1, c.id, "Which model?")
    assert w.get(c).work == Work.WAITING
    assert any("Which model?" in m for m in w.messages(w.employee))
    w.now += timedelta(days=2, hours=1)
    w.s.reminders.run()
    assert any("Reminder" in m for m in w.messages(w.employee))
    w.s.complaints.reply(w.employee, c.id, "Dell")
    assert w.get(c).work == Work.IN_PROGRESS


def test_s43_resolve_and_confirm(w):
    c = w.submit()
    w.s.it.take(w.it1, c.id)
    w.s.it.resolve(w.it1, c.id)
    assert any("confirm" in m for m in w.messages(w.employee))
    w.s.complaints.confirm_fixed(w.employee, c.id)
    assert w.get(c).work == Work.CLOSED


def test_cannot_cancel_after_it_starts(w):
    c = w.submit()
    w.s.it.take(w.it1, c.id)
    with pytest.raises(ValidationError):
        w.s.complaints.cancel(w.employee, c.id)


def test_s46_not_fixed(w):
    c = w.submit()
    w.s.it.take(w.it1, c.id)
    w.s.it.resolve(w.it1, c.id)
    w.s.complaints.reopen(w.employee, c.id)
    assert (w.get(c).work, w.get(c).agent_id) == (Work.IN_PROGRESS, w.it1.id)


def test_auto_close_after_three_working_days(w):
    c = w.submit()
    w.s.it.take(w.it1, c.id)
    w.s.it.resolve(w.it1, c.id)
    w.now += timedelta(days=3, hours=1)
    w.s.reminders.run()
    assert w.get(c).work == Work.CLOSED
