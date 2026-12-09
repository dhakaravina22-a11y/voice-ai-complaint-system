"""Tools shared by every service."""
from __future__ import annotations

from ..database import Database
from ..models import AccessDenied, AppError, Complaint, Role, User
from ..notifications import Notifier
from ..repositories import (ActivityRepository, CategoryRepository, ComplaintRepository,
                            UserRepository)


class Service:
    """Shared tools for the services below."""

    def __init__(self, db: Database, notifier: Notifier, clock):
        self.db = db
        self.users = UserRepository(db)
        self.categories = CategoryRepository(db)
        self.complaints = ComplaintRepository(db)
        self.activity = ActivityRepository(db)
        self.notifier = notifier
        self.clock = clock

    def _require(self, user: User, *roles: Role) -> User:
        """Reload the user, so a role changed by the administrator applies at once."""
        current = self.users.get(user.id)
        if current is None or not current.active or (roles and current.role not in roles):
            raise AccessDenied("You do not have access to this.")
        return current

    def _complaint(self, complaint_id: int) -> Complaint:
        complaint = self.complaints.get(complaint_id)
        if complaint is None:
            raise AppError("That complaint was not found.")
        return complaint

    def _log(self, complaint: Complaint, actor: str, action: str) -> None:
        self.activity.add_history(complaint.id, actor, action, self.clock())

    def _it_team(self) -> list[User]:
        return self.users.active_with_role(Role.IT_AGENT)
