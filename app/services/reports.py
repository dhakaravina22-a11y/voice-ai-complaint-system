"""Totals for IT agents and administrators."""
from __future__ import annotations

from ..models import FINISHED, Approval, Role, User
from .base import Service


class ReportService(Service):
    def summary(self, user: User) -> dict:
        self._require(user, Role.IT_AGENT, Role.ADMIN)
        everything = self.complaints.find()

        def count(name):
            totals: dict[str, int] = {}
            for c in everything:
                key = str(getattr(c, name))
                totals[key] = totals.get(key, 0) + 1
            return totals

        hours = [(c.resolved_at - c.created_at).total_seconds() / 3600
                 for c in everything if c.resolved_at]
        return {
            "total": len(everything),
            "by_category": count("category"),
            "by_approval": count("approval"),
            "by_work": count("work"),
            "awaiting_approval": sum(c.approval == Approval.PENDING and c.work not in FINISHED
                                     for c in everything),
            "average_hours": sum(hours) / len(hours) if hours else None,
        }
