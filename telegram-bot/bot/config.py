"""Settings read from environment variables. Secrets are never hard-coded."""
from __future__ import annotations

import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

DEFAULT_MODEL = "claude-haiku-5-5"


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    telegram_webhook_secret: str
    backend_url: str
    bot_api_secret: str
    claude_model: str = DEFAULT_MODEL
    timezone: ZoneInfo = ZoneInfo("Asia/Kolkata")
    # Amounts at or above this are confirmed with the user before saving.
    confirm_above: float = 5000.0
    # Cost guard: messages each chat may send to Claude per hour.
    max_messages_per_hour: int = 30

    @classmethod
    def from_env(cls) -> "Settings":
        def required(name: str) -> str:
            value = os.environ.get(name, "").strip()
            if not value:
                raise RuntimeError(f"Environment variable {name} is not set")
            return value

        # ANTHROPIC_API_KEY is read by the Anthropic SDK itself; check it early for a clear error.
        required("ANTHROPIC_API_KEY")
        return cls(
            telegram_bot_token=required("TELEGRAM_BOT_TOKEN"),
            telegram_webhook_secret=required("TELEGRAM_WEBHOOK_SECRET"),
            backend_url=required("BACKEND_URL").rstrip("/"),
            bot_api_secret=required("BOT_API_SECRET"),
            claude_model=os.environ.get("CLAUDE_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
            timezone=ZoneInfo(os.environ.get("BOT_TIMEZONE", "Asia/Kolkata")),
            confirm_above=float(os.environ.get("CONFIRM_ABOVE", "5000")),
            max_messages_per_hour=int(os.environ.get("MAX_MESSAGES_PER_HOUR", "30")),
        )
