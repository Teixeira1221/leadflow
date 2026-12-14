"""Settings read from environment variables (or a .env file loaded by your process manager)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _list(name: str) -> list[str]:
    return [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]


@dataclass
class Settings:
    db_path: str = field(default_factory=lambda: os.getenv("LEADFLOW_DB", "leads.db"))
    business_name: str = field(default_factory=lambda: os.getenv("BUSINESS_NAME", "Our team"))
    # Websites allowed to post to the API from the browser (CORS). Empty = any origin.
    allowed_origins: list[str] = field(default_factory=lambda: _list("ALLOWED_ORIGINS"))
    # Where to send the visitor after a normal (non-JavaScript) form post.
    thank_you_url: str = field(default_factory=lambda: os.getenv("THANK_YOU_URL", ""))
    rate_limit_per_hour: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_HOUR", "5")))
    # Team inbox(es) that receive a copy of every new lead.
    notify_emails: list[str] = field(default_factory=lambda: _list("NOTIFY_EMAILS"))
    language: str = field(default_factory=lambda: os.getenv("AUTO_REPLY_LANG", "en"))  # "en" or "pt"
    auto_reply: bool =field(default_factory=lambda: os.getenv("AUTO_REPLY", "true").lower() == "true")
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    mail_from: str = field(default_factory=lambda: os.getenv("MAIL_FROM", os.getenv("SMTP_USER", "")))
