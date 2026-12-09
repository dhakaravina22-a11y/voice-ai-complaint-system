"""Module 6: Administration and reports (scenarios S48-S50), and access for every role."""
from datetime import timedelta

import pytest
from conftest import PASSWORD

from app.models import AccessDenied, Approval, Role, ValidationError


def test_s48_no_manager(w):
    new = w.s.auth.register("new", "new@test.com", PASSWORD)
    with pytest.raises(ValidationError, match="no manager"):
        w.submit(new)
    w.s.admin.set_manager(w.admin, new.id, w.manager.id)
    assert w.submit(new).approver_id == w.manager.id


def test_new_manager_gets_undecided_complaints(w):
    c = w.submit()
    w.s.admin.set_manager(w.admin, w.employee.id, w.other_manager.id)
    w.s.approvals.approve(w.other_manager, c.id)
    assert w.get(c).approval == Approval.APPROVED


def test_nobody_can_manage_themselves(w):
    for target, manager in ((w.manager, w.manager), (w.head, w.manager)):
        with pytest.raises(ValidationError):
            w.s.admin.set_manager(w.admin, target.id, manager.id)


def test_busy_manager_cannot_be_removed(w):
    with pytest.raises(ValidationError):
        w.s.admin.set_role(w.admin, w.manager.id, Role.EMPLOYEE)
    with pytest.raises(ValidationError):
        w.s.admin.set_active(w.admin, w.manager.id, False)


def test_s49_new_category(w):
    w.s.admin.add_category(w.admin, "Printer")
    w.s.drafts.draft("words")
    assert "Printer" in w.ai.categories
    w.s.admin.set_category_active(w.admin, "Printer", False)
    assert "Printer" not in w.s.drafts.category_names()
    with pytest.raises(ValidationError):
        w.s.admin.set_category_active(w.admin, "Other", False)


def test_s50_reports(w):
    a, _ = w.submit(), w.submit(category="Network")
    w.s.it.take(w.it1, a.id)
    w.now += timedelta(hours=4)
    w.s.it.resolve(w.it1, a.id)
    r = w.s.reports.summary(w.admin)
    assert (r["total"], r["by_category"], r["average_hours"]) == (2, {"Network": 1, "Laptop": 1}, 4)


def test_each_role_is_kept_out_of_the_others(w):
    c = w.submit()
    for action in (lambda: w.s.it.queue(w.employee), lambda: w.s.approvals.pending(w.employee),
                   lambda: w.s.admin.list_users(w.manager), lambda: w.s.reports.summary(w.manager),
                   lambda: w.s.it.take(w.manager, c.id), lambda: w.s.approvals.approve(w.it1, c.id),
                   lambda: w.s.complaints.submit(w.it1, w.draft())):
        with pytest.raises(AccessDenied):
            action()


def test_role_change_applies_to_someone_already_logged_in(w):
    w.s.admin.set_role(w.admin, w.it2.id, Role.EMPLOYEE)
    with pytest.raises(AccessDenied):
        w.s.it.queue(w.it2)


def test_each_role_sees_its_own_menu(w):
    assert "Pending approvals" not in w.type(w.employee, "6")
    assert "Pending approvals" in w.type(w.manager, "8")
    assert "Complaint queue" in w.type(w.it1, "5")
    assert "Manage users" in w.type(w.admin, "6")
