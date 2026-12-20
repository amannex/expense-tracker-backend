"""Small in-memory state. Fine for one instance; see ARCHITECTURE.md for scaling notes."""
from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass

from .extractor import Expense

PENDING_TTL_SECONDS = 15 * 60


@dataclass
class Pending:
    token: str
    expenses: list[Expense]
    created: float


class BotState:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._pending: dict[int, Pending] = {}
        self._seen_updates: OrderedDict[int, None] = OrderedDict()
        self._calls: dict[int, deque[float]] = {}

    def first_time_seen(self, update_id: int) -> bool:
        """Telegram retries webhooks; process each update once."""
        with self._lock:
            if update_id in self._seen_updates:
                return False
            self._seen_updates[update_id] = None
            while len(self._seen_updates) > 2000:
                self._seen_updates.popitem(last=False)
            return True

    def allow_claude_call(self, chat_id: int, per_hour: int) -> bool:
        now = self._clock()
        with self._lock:
            calls = self._calls.setdefault(chat_id, deque())
            while calls and now - calls[0] > 3600:
                calls.popleft()
            if len(calls) >= per_hour:
                return False
            calls.append(now)
            return True

    def set_pending(self, chat_id: int, expenses: list[Expense]) -> str:
        token = secrets.token_hex(4)
        with self._lock:
            self._pending[chat_id] = Pending(token, expenses, self._clock())
        return token

    def take_pending(self, chat_id: int, token: str | None = None) -> Pending | None:
        """Remove and return the chat's pending expenses (if the token matches and it hasn't expired)."""
        with self._lock:
            pending = self._pending.get(chat_id)
            if pending is None or (token is not None and pending.token != token):
                return None
            del self._pending[chat_id]
        if self._clock() - pending.created > PENDING_TTL_SECONDS:
            return None
        return pending

    def has_pending(self, chat_id: int) -> bool:
        with self._lock:
            pending = self._pending.get(chat_id)
        return pending is not None and self._clock() - pending.created <= PENDING_TTL_SECONDS

    def drop_pending(self, chat_id: int) -> None:
        with self._lock:
            self._pending.pop(chat_id, None)
