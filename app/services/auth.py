"""Accounts and login."""
from __future__ import annotations

import hashlib
import hmac
import os
import re

from ..models import AccessDenied, Role, User, ValidationError
from .base import Service


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)


class AuthService(Service):
    def register(self, name: str, email: str, password: str, role: Role = Role.EMPLOYEE,
                 manager_id: int | None = None) -> User:
        name, email = name.strip(), email.strip().lower()
        if not name:
            raise ValidationError("Please enter a name.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValidationError("Please enter a valid email address.")
        if len(password) < 8:
            raise ValidationError("The password needs at least 8 characters.")
        with self.db.transaction():
            if self.users.by_email(email):
                raise ValidationError("An account with that email already exists.")
            return self.users.get(self.users.add(name, email, hash_password(password), role, manager_id))

    def login(self, email: str, password: str) -> User:
        user = self.users.by_email(email.strip())
        if user is None or not user.active or not password_matches(password, user.password_hash):
            raise AccessDenied("The email or password is incorrect.")
        return user

    def has_users(self) -> bool:
        return bool(self.users.all())

    def refresh(self, user: User) -> User:
        return self._require(user)

    def unread_count(self, user: User) -> int:
        return self.activity.unread_count(user.id)

    def read_notifications(self, user: User) -> list:
        items = self.activity.notifications(user.id)
        self.activity.mark_read(user.id)
        return items
