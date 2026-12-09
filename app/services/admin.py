"""For administrators."""
from __future__ import annotations

from ..models import FINISHED, OTHER_CATEGORY, AppError, Approval, Role, User, ValidationError
from .base import Service


class AdminService(Service):
    def list_users(self, admin: User) -> list[User]:
        self._require(admin, Role.ADMIN)
        return self.users.all()

    def _target(self, admin: User, user_id: int) -> User:
        self._require(admin, Role.ADMIN)
        target = self.users.get(user_id)
        if target is None:
            raise AppError("That user was not found.")
        return target

    def _check_no_open_work(self, target: User) -> None:
        if self.users.has_active_reports(target.id):
            raise ValidationError(f"{target.name} still manages people. Give them a new manager first.")
        for c in self.complaints.find(approver_id=target.id, approval=Approval.PENDING):
            if c.work not in FINISHED:
                raise ValidationError(f"{target.name} still has complaints to approve.")
        if any(c.work not in FINISHED for c in self.complaints.find(agent_id=target.id)):
            raise ValidationError(f"{target.name} still has complaints to resolve.")

    def set_role(self, admin: User, user_id: int, role: Role) -> None:
        with self.db.transaction():
            target = self._target(admin, user_id)
            if target.id == admin.id:
                raise ValidationError("You cannot change your own role.")
            if target.role == role:
                return
            self._check_no_open_work(target)
            self.users.update(target.id, role=role)

    def set_active(self, admin: User, user_id: int, active: bool) -> None:
        with self.db.transaction():
            target = self._target(admin, user_id)
            if target.id == admin.id:
                raise ValidationError("You cannot deactivate yourself.")
            if not active:
                self._check_no_open_work(target)
            self.users.update(target.id, active=int(active))

    def set_manager(self, admin: User, user_id: int, manager_id: int) -> None:
        with self.db.transaction():
            target, manager = self._target(admin, user_id), self._target(admin, manager_id)
            if manager.role != Role.MANAGER or not manager.active:
                raise ValidationError(f"{manager.name} is not an active manager.")
            # Walk up the chain: nobody may end up reporting to themselves.
            above, seen = manager, set()
            while above and above.id not in seen:
                if above.id == target.id:
                    raise ValidationError("That would make the person their own manager.")
                seen.add(above.id)
                above = self.users.get(above.manager_id) if above.manager_id else None
            self.users.update(target.id, manager_id=manager.id)
            for c in self.complaints.find(employee_id=target.id, approval=Approval.PENDING):
                if c.work not in FINISHED and c.approver_id != manager.id:
                    self.complaints.update(c.id, approver_id=manager.id)
                    self._log(c, admin.name, f"Moved approval to {manager.name}")
                    self.notifier.notify([manager], f"{c.code} is now waiting for your approval.")

    def list_categories(self, admin: User) -> list:
        self._require(admin, Role.ADMIN)
        return self.categories.all()

    def add_category(self, admin: User, name: str) -> None:
        with self.db.transaction():
            self._require(admin, Role.ADMIN)
            self.categories.add(self._new_name(name))

    def rename_category(self, admin: User, old: str, new: str) -> None:
        with self.db.transaction():
            category = self._changeable(admin, old)
            self.categories.update(category.id, name=self._new_name(new))

    def set_category_active(self, admin: User, name: str, active: bool) -> None:
        with self.db.transaction():
            self.categories.update(self._changeable(admin, name).id, active=int(active))

    def _new_name(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValidationError("Please enter a name.")
        if self.categories.by_name(name):
            raise ValidationError("That category already exists.")
        return name

    def _changeable(self, admin: User, name: str):
        self._require(admin, Role.ADMIN)
        category = self.categories.by_name(name)
        if category is None:
            raise AppError("That category was not found.")
        if category.name == OTHER_CATEGORY:
            raise ValidationError("The Other category cannot be changed.")
        return category
