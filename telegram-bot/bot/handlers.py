"""Conversation logic for one Telegram update. Pure Python, so tests can use fakes."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .backend_client import BackendClient, NotLinkedError
from .config import Settings
from .extractor import Expense, ModelBusyError, Outcome
from .state import BotState
from .telegram_api import TelegramApi

log = logging.getLogger(__name__)

MAX_TEXT = 500
CODE_RE = re.compile(r"^[A-HJ-KM-NP-Z2-9]{8}$")
YES = {"yes", "y", "haan", "han", "ha", "haa", "ok", "okay", "save", "theek hai", "thik hai", "sahi", "👍"}
NO = {"no", "n", "nahi", "nahin", "na", "cancel", "mat karo", "rehne do"}

HELP = (
    "Send me what you spent, in English or Hinglish, for example:\n"
    "• chai 20, auto 150 kal\n"
    "• groceries 1.2k aaj\n"
    "• netflix 649\n\n"
    "I'll save it to your Expense Tracker account. Commands: /help, /cancel, /unlink"
)
LINK_HELP = (
    "This chat isn't linked to an Expense Tracker account yet.\n"
    "Open the web app, click \"Connect Telegram\", and send me the 8-character code it shows."
)


def money(amount: float) -> str:
    return f"₹{amount:,.0f}" if amount == int(amount) else f"₹{amount:,.2f}"


def summarize(expenses: list[Expense]) -> str:
    lines = [f"• {e.description} – {money(e.amount)} ({e.category}, {e.date.strftime('%d %b')})" for e in expenses]
    if len(expenses) > 1:
        lines.append(f"Total: {money(sum(e.amount for e in expenses))}")
    return "\n".join(lines)


@dataclass
class Deps:
    settings: Settings
    telegram: TelegramApi
    backend: BackendClient
    state: BotState
    extract: Callable[[str, "datetime.date"], Outcome]
    now: Callable[[], datetime]


def handle_update(update: dict, deps: Deps) -> None:
    update_id = update.get("update_id")
    if update_id is not None and not deps.state.first_time_seen(update_id):
        return
    try:
        if "callback_query" in update:
            _handle_callback(update["callback_query"], deps)
        elif "message" in update:
            _handle_message(update["message"], deps)
    except Exception:  # never let one bad update break the webhook
        log.exception("Failed to handle update %s", update_id)
        chat_id = _chat_id(update)
        if chat_id is not None:
            try:
                deps.telegram.send_message(chat_id, "Something went wrong on my side. Please try again in a minute.")
            except Exception:
                log.exception("Could not send error message")


def _chat_id(update: dict) -> int | None:
    message = update.get("message") or (update.get("callback_query") or {}).get("message") or {}
    return (message.get("chat") or {}).get("id")


def _handle_message(message: dict, deps: Deps) -> None:
    chat = message.get("chat") or {}
    if chat.get("type") != "private":
        return  # only personal chats; avoids logging a group's messages to one account
    chat_id = chat["id"]
    text = (message.get("text") or "").strip()
    if not text:
        deps.telegram.send_message(chat_id, "Please send your expense as text. " + HELP.split("\n")[0])
        return
    text = text[:MAX_TEXT]
    lowered = text.lower()
    command, _, arg = text.partition(" ")
    command = command.split("@")[0].lower()

    if command in ("/start", "/link"):
        if arg.strip():
            _link(chat_id, arg.strip(), deps)
        else:
            deps.telegram.send_message(chat_id, "Hi! " + LINK_HELP + "\n\n" + HELP)
        return
    if command == "/help":
        deps.telegram.send_message(chat_id, HELP)
        return
    if command == "/unlink":
        deps.state.drop_pending(chat_id)
        deps.backend.unlink(chat_id)
        deps.telegram.send_message(chat_id, "Unlinked. I won't save anything from this chat any more.")
        return
    if command == "/cancel":
        deps.state.drop_pending(chat_id)
        deps.telegram.send_message(chat_id, "Okay, cancelled.")
        return
    if CODE_RE.match(text):
        _link(chat_id, text, deps)
        return

    if deps.state.has_pending(chat_id):
        if lowered in YES:
            pending = deps.state.take_pending(chat_id)
            if pending:
                _save(chat_id, pending.expenses, deps)
            return
        if lowered in NO:
            deps.state.drop_pending(chat_id)
            deps.telegram.send_message(chat_id, "Okay, not saved.")
            return
        # Anything else replaces the pending expenses (e.g. a corrected message).
        deps.state.drop_pending(chat_id)

    if not deps.backend.is_linked(chat_id):
        deps.telegram.send_message(chat_id, LINK_HELP)
        return
    if not deps.state.allow_model_call(chat_id, deps.settings.max_messages_per_hour):
        deps.telegram.send_message(chat_id, "You've sent a lot of messages this hour. Please try again a bit later.")
        return

    today = deps.now().astimezone(deps.settings.timezone).date()
    try:
        outcome = deps.extract(text, today)
    except ModelBusyError:
        deps.telegram.send_message(chat_id, "I'm getting too many requests right now. Please send that again in a minute.")
        return
    log.info("chat=%s items=%d confirm=%s tokens=%d/%d", chat_id, len(outcome.expenses),
             outcome.needs_confirmation, outcome.input_tokens, outcome.output_tokens)

    if not outcome.expenses:
        deps.telegram.send_message(chat_id, outcome.question or "I didn't find an expense in that.\n\n" + HELP)
        return
    if outcome.needs_confirmation:
        token = deps.state.set_pending(chat_id, outcome.expenses)
        parts = ["Please check before I save:", summarize(outcome.expenses)]
        parts += outcome.notes
        if outcome.question:
            parts.append(outcome.question)
        parts.append("Tap Save, or send a corrected message.")
        deps.telegram.send_message(chat_id, "\n".join(parts),
                                   buttons=[("✅ Save", f"save:{token}"), ("❌ Cancel", f"cancel:{token}")])
        return
    _save(chat_id, outcome.expenses, deps)


def _handle_callback(callback: dict, deps: Deps) -> None:
    deps.telegram.answer_callback(callback["id"])
    message = callback.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    if chat_id is None:
        return
    if message.get("message_id") is not None:
        deps.telegram.clear_buttons(chat_id, message["message_id"])
    action, _, token = (callback.get("data") or "").partition(":")
    pending = deps.state.take_pending(chat_id, token)
    if pending is None:
        deps.telegram.send_message(chat_id, "That request has expired. Please send the expense again.")
        return
    if action == "save":
        _save(chat_id, pending.expenses, deps)
    else:
        deps.telegram.send_message(chat_id, "Okay, not saved.")


def _link(chat_id: int, code: str, deps: Deps) -> None:
    try:
        username = deps.backend.link(chat_id, code)
    except NotLinkedError:
        deps.telegram.send_message(chat_id, "That code is wrong or has expired. Get a new one from \"Connect Telegram\" in the app.")
        return
    deps.telegram.send_message(chat_id, f"Linked to {username}. ✅\n\n" + HELP)


def _save(chat_id: int, expenses: list[Expense], deps: Deps) -> None:
    try:
        deps.backend.save_expenses(chat_id, expenses)
    except NotLinkedError:
        deps.telegram.send_message(chat_id, LINK_HELP)
        return
    noun = "expense" if len(expenses) == 1 else "expenses"
    deps.telegram.send_message(chat_id, f"Saved {len(expenses)} {noun} ✅\n" + summarize(expenses))
