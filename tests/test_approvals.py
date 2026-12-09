"""Module 4: Approval management (scenarios S28-S35)."""
from datetime import timedelta

import pytest

from app.models import AccessDenied, Approval, ValidationError, Work


def test_s28_s29_approve(w):
    c = w.submit()
    assert [x.id for x in w.s.approvals.pending(w.manager)] == [c.id]
    w.type(w.manager, "CMP-1001", "1", "2", screen="_pending")
    assert w.get(c).approval == Approval.APPROVED
    assert any("approved" in m for m in w.messages(w.employee))
    assert any("approved" in m for m in w.messages(w.it1))


def test_s30_reject(w):
    c = w.submit()
    w.s.approvals.reject(w.manager, c.id, "Use the spare")
    assert (w.get(c).approval, w.get(c).work) == (Approval.REJECTED, Work.CLOSED)
    assert any("Use the spare" in m for m in w.messages(w.employee))


def test_s31_reject_needs_reason(w):
    c = w.submit()
    with pytest.raises(ValidationError):
        w.s.approvals.reject(w.manager, c.id, "  ")
    assert w.get(c).approval == Approval.PENDING


def test_s32_manager_reminder(w):
    c = w.submit()
    w.now += timedelta(hours=23)
    w.s.reminders.run()
    assert not any("Reminder" in m for m in w.messages(w.manager))
    w.now += timedelta(hours=2)
    w.s.reminders.run()
    w.s.reminders.run()
    assert sum("Reminder" in m for m in w.messages(w.manager)) == 1
    assert w.get(c).approval == Approval.PENDING


def test_s33_other_team(w):
    c = w.submit()
    with pytest.raises(AccessDenied):
        w.s.complaints.open(w.other_manager, c.id)
    with pytest.raises(ValidationError):
        w.s.approvals.approve(w.other_manager, c.id)


def test_s34_managers_own_complaint(w):
    c = w.submit(w.manager)
    assert w.s.approvals.pending(w.head)[0].id == c.id
    with pytest.raises(ValidationError):
        w.s.approvals.approve(w.manager, c.id)


def test_s35_cancelled_cannot_be_decided(w):
    c = w.submit()
    w.s.complaints.cancel(w.employee, c.id)
    with pytest.raises(ValidationError):
        w.s.approvals.approve(w.manager, c.id)
