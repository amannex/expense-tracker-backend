"""Minimal Telegram Bot API client (only the calls this bot needs)."""
from __future__ import annotations

import httpx


class TelegramApi:
    def __init__(self, token: str, http: httpx.Client | None = None):
        self._http = http or httpx.Client(base_url=f"https://api.telegram.org/bot{token}", timeout=20.0)

    def _call(self, method: str, payload: dict) -> dict:
        response = self._http.post(f"/{method}", json=payload)
        response.raise_for_status()
        return response.json()

    def send_message(self, chat_id: int, text: str, buttons: list[tuple[str, str]] | None = None) -> None:
        payload: dict = {"chat_id": chat_id, "text": text}
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in buttons]]}
        self._call("sendMessage", payload)

    def answer_callback(self, callback_id: str) -> None:
        self._call("answerCallbackQuery", {"callback_query_id": callback_id})

    def clear_buttons(self, chat_id: int, message_id: int) -> None:
        self._call("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id,
                                              "reply_markup": {"inline_keyboard": []}})
