"""Start here: python main.py"""
from __future__ import annotations

import logging
import sys
from datetime import datetime

from app.config import load_config
from app.console import Console
from app.database import Database
from app.menus import App, Services
from app.services.auth import AuthService


def build_services(db: Database, clock=datetime.now) -> Services:
    """Connect the parts."""
    shared = (db, clock)
    return Services(
        auth=AuthService(*shared),
    )


def main() -> None:
    # Lets the console print Hindi text.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    config = load_config()
    db = Database(config.db_path)
    logging.basicConfig(filename=config.db_path.with_name("app.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    try:
        services = build_services(db)
        App(Console(), services).run()
    finally:
        db.close()


if __name__ == "__main__":
    main()
