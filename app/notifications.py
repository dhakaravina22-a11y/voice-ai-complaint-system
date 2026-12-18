"""Telling people that something happened."""
from __future__ import annotations

import logging
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

from .config import Config
from .database import Database
from .models import User
from .repositories import ActivityRepository

log = logging.getLogger(__name__)


class NotificationService(ABC):
    @abstractmethod
    def send(self, user: User, message: str) -> None: ...


class ConsoleNotificationService(NotificationService):
    """Saves the message, which the user sees after logging in."""

    def __init__(self, activity: ActivityRepository, clock):
        self._activity = activity
        self._clock = clock

    def send(self, user: User, message: str) -> None:
        self._activity.add_notification(user.id, message, self._clock())


class EmailNotificationService(NotificationService):
    def __init__(self, config: Config):
        self._config = config

    def send(self, user: User, message: str) -> None:
        c = self._config
        if not c.smtp_host:
            return  # Email is optional and has not been set up.
        mail = EmailMessage()
        mail["Subject"] = "Voice AI Complaint System"
        mail["From"] = c.smtp_user
        mail["To"] = user.email
        mail.set_content(message)
        try:
            with smtplib.SMTP(c.smtp_host, c.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(c.smtp_user, c.smtp_password)
                server.send_message(mail)
        except (OSError, smtplib.SMTPException) as error:
            # A mail problem must never stop a complaint from being handled.
            log.warning("Email to user %s failed: %s", user.id, error)


class Notifier:
    """Sends one message through every suitable channel."""

    def __init__(self, db: Database, console: NotificationService, email: NotificationService):
        self._db = db
        self._console = console
        self._email = email

    def notify(self, users: list[User], message: str, email: bool = True) -> None:
        for user in {u.id: u for u in users if u and u.active}.values():
            self._console.send(user, message)
            if email:
                self._db.after_commit(lambda u=user: self._email.send(u, message))
