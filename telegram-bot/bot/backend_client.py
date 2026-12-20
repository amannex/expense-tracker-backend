"""Calls the Spring Boot backend's /bot endpoints with the shared secret."""
from __future__ import annotations

import httpx

from .extractor import Expense


class NotLinkedError(Exception):
    """The chat is not linked to an account, or the link code was wrong/expired."""


class BackendClient:
    def __init__(self, base_url: str, secret: str, http: httpx.Client | None = None):
        # Render's free tier sleeps; the first request after idle can take ~50 s.
        self._http = http or httpx.Client(base_url=base_url, timeout=httpx.Timeout(75.0))
        self._headers = {"X-Bot-Secret": secret}

    def _post(self, path: str, payload: dict) -> httpx.Response:
        response = self._http.post(path, json=payload, headers=self._headers)
        if response.status_code == 404:
            raise NotLinkedError(response.text)
        response.raise_for_status()
        return response

    def link(self, chat_id: int, code: str) -> str:
        return self._post("/bot/link", {"chatId": chat_id, "code": code}).json()["username"]

    def is_linked(self, chat_id: int) -> bool:
        return bool(self._post("/bot/status", {"chatId": chat_id}).json().get("linked"))

    def unlink(self, chat_id: int) -> None:
        self._post("/bot/unlink", {"chatId": chat_id})

    def save_expenses(self, chat_id: int, expenses: list[Expense]) -> list[dict]:
        payload = {
            "chatId": chat_id,
            "expenses": [
                {"category": e.category, "amount": e.amount, "description": e.description,
                 "date": e.date.isoformat()}
                for e in expenses
            ],
        }
        return self._post("/bot/expenses", payload).json()
