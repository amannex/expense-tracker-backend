"""FastAPI app: receives Telegram webhooks and processes them in the background."""
from __future__ import annotations

import hmac
import logging
from datetime import datetime, timezone
from functools import lru_cache

import anthropic
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request

from . import extractor
from .backend_client import BackendClient
from .config import Settings
from .handlers import Deps, handle_update
from .state import BotState
from .telegram_api import TelegramApi

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = FastAPI(title="Expense Tracker Telegram bot")


@lru_cache
def get_deps() -> Deps:
    settings = Settings.from_env()
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    return Deps(
        settings=settings,
        telegram=TelegramApi(settings.telegram_bot_token),
        backend=BackendClient(settings.backend_url, settings.bot_api_secret),
        state=BotState(),
        extract=lambda text, today: extractor.extract(client, settings.claude_model, text, today,
                                                      settings.confirm_above),
        now=lambda: datetime.now(timezone.utc),
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    background: BackgroundTasks,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict:
    deps = get_deps()
    expected = deps.settings.telegram_webhook_secret.encode()
    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
            expected, x_telegram_bot_api_secret_token.encode()):
        raise HTTPException(status_code=401)
    update = await request.json()
    # Reply 200 at once; Claude and the backend (which may be waking up) run afterwards.
    background.add_task(handle_update, update, deps)
    return {"ok": True}
