"""Module 1: Authentication and users."""
import pytest
from conftest import PASSWORD

from app.models import AccessDenied, Role, ValidationError


def test_login_and_hashed_password(w):
    assert w.s.auth.login("ASHA@test.com", PASSWORD).id == w.employee.id
    assert PASSWORD not in w.employee.password_hash
    with pytest.raises(AccessDenied):
        w.s.auth.login("asha@test.com", "wrong-password")


@pytest.mark.parametrize("name,email,password", [("", "a@b.co", PASSWORD), ("A", "bad", PASSWORD),
                                                 ("A", "a@b.co", "short"), ("A", "asha@test.com", PASSWORD)])
def test_bad_sign_up_is_refused(w, name, email, password):
    with pytest.raises(ValidationError):
        w.s.auth.register(name, email, password)


def test_first_run_creates_demo_accounts(w):
    for user in ("UPDATE users SET manager_id = NULL", "DELETE FROM users"):
        w.db.run(user)
    w.type(None, "1", screen="_first_run")
    assert w.s.auth.login("asha@test.com", "Demo@1234").role == Role.EMPLOYEE
