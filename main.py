"""Start here: python main.py"""
from __future__ import annotations

import logging
import sys
from datetime import datetime

from app.ai import AIService, GeminiAdapter
from app.config import Config, load_config
from app.console import Console
from app.database import Database
from app.menus import App, Services
from app.notifications import (ConsoleNotificationService, EmailNotificationService,
                               NotificationService, Notifier)
from app.repositories import ActivityRepository, CategoryRepository
from app.services.admin import AdminService
from app.services.approvals import ApprovalService
from app.services.auth import AuthService
from app.services.complaints import ComplaintService
from app.services.drafts import DraftService
from app.services.it import ITService
from app.services.reminders import ReminderService
from app.services.reports import ReportService
from app.speech import DeepgramAdapter, Recorder, SpeechToTextService


def build_services(db: Database, config: Config, speech: SpeechToTextService, ai: AIService,
                   email: NotificationService, clock=datetime.now) -> Services:
    """Connect the parts. Tests pass in stand-ins for the outside services."""
    notifier = Notifier(db, ConsoleNotificationService(ActivityRepository(db), clock), email)
    shared = (db, notifier, clock)
    return Services(
        auth=AuthService(*shared),
        drafts=DraftService(speech, ai, CategoryRepository(db)),
        reminders=ReminderService(*shared),
        complaints=ComplaintService(*shared, duplicate_hours=config.duplicate_hours),
        approvals=ApprovalService(*shared),
        it=ITService(*shared),
        admin=AdminService(*shared),
        reports=ReportService(*shared),
    )


def main() -> None:
    # Lets the console print Hindi text.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    config = load_config()
    db = Database(config.db_path)
    logging.basicConfig(filename=config.db_path.with_name("app.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    try:
        services = build_services(
            db, config, DeepgramAdapter(config.deepgram_key),
            GeminiAdapter(config.gemini_key, config.gemini_model), EmailNotificationService(config))
        App(Console(), services, Recorder()).run()
    finally:
        db.close()


if __name__ == "__main__":
    main()
