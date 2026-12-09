"""Complexity level 1: Rules and notifications."""
from datetime import datetime

import pytest

from app.models import Draft, ValidationError
from app.rules import SUBMISSION_RULES, Submission, working_days_between


def test_weekends_do_not_count():
    friday = datetime(2026, 12, 11, 12)
    assert working_days_between(friday, datetime(2026, 12, 14, 12)) == 1


def test_every_broken_rule_is_reported():
    with pytest.raises(ValidationError) as error:
        SUBMISSION_RULES.enforce(Submission(Draft(), None, None))
    assert len(str(error.value).split("\n")) == 4


def test_notification_is_saved_and_emailed(w):
    w.s.auth.notifier.notify([w.employee, w.employee], "Hello")
    assert w.s.auth.unread_count(w.employee) == 1
    assert w.email.sent == [("asha@test.com", "Hello")]
    assert "Hello" in w.type(w.employee, screen="_notifications")
    assert w.s.auth.unread_count(w.employee) == 0
