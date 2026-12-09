"""Settings, read from the .env file next to main.py."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    deepgram_key: str
    gemini_key: str
    gemini_model: str
    db_path: Path
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    duplicate_hours: int


def _number(name: str, default: int) -> int:
    value = os.getenv(name, "").strip()
    if not value:
        return default
    if not value.isdigit():
        raise SystemExit(f"{name} in the .env file must be a whole number.")
    return int(value)


def load_config() -> Config:
    load_dotenv(PROJECT_DIR / ".env")
    # The database stays outside OneDrive: syncing a file while SQLite writes to it can damage it.
    local = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "VoiceComplaint"

    def text(name: str, default: str = "") -> str:
        return os.getenv(name, "").strip() or default

    return Config(
        deepgram_key=text("DEEPGRAM_API_KEY"),
        gemini_key=text("GEMINI_API_KEY"),
        gemini_model=text("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        db_path=Path(text("DB_PATH", str(local / "complaints.db"))),
        smtp_host=text("SMTP_HOST"),
        smtp_port=_number("SMTP_PORT", 587),
        smtp_user=text("SMTP_USER"),
        smtp_password=text("SMTP_PASSWORD"),
        duplicate_hours=_number("DUPLICATE_HOURS", 24),
    )
