from datetime import date, datetime, timezone

import pytest

from bot.backend_client import NotLinkedError
from bot.config import Settings
from bot.extractor import Expense, Outcome
from bot.handlers import Deps, handle_update
from bot.state import BotState


class FakeTelegram:
    def __init__(self):
        self.sent = []

    def send_message(self, chat_id, text, buttons=None):
        self.sent.append((chat_id, text, buttons))

    def answer_callback(self, callback_id):
        pass

    def clear_buttons(self, chat_id, message_id):
        pass


class FakeBackend:
    def __init__(self, linked=True):
        self.linked = linked
        self.saved = []

    def is_linked(self, chat_id):
        return self.linked

    def link(self, chat_id, code):
        if code != "ABCD2345":
            raise NotLinkedError("bad")
        self.linked = True
        return "alice"

    def unlink(self, chat_id):
        self.linked = False

    def save_expenses(self, chat_id, expenses):
        if not self.linked:
            raise NotLinkedError("no")
        self.saved.append(list(expenses))
        return []


CHAI = Expense("Chai", 20, "Food", date(2026, 12, 20))


def make(outcome=None, linked=True):
    calls = []

    def extract(text, today):
        calls.append((text, today))
        return outcome or Outcome(expenses=[CHAI])

    deps = Deps(
        settings=Settings("t", "s", "http://b", "secret", max_messages_per_hour=2),
        telegram=FakeTelegram(), backend=FakeBackend(linked), state=BotState(), extract=extract,
        now=lambda: datetime(2026, 12, 20, 5, 0, tzinfo=timezone.utc),
    )
    return deps, calls


counter = iter(range(1, 10_000))


def msg(text, chat_type="private"):
    return {"update_id": next(counter), "message": {"message_id": 1, "chat": {"id": 7, "type": chat_type}, "text": text}}


def test_clear_expense_is_saved_and_confirmed():
    deps, calls = make()
    handle_update(msg("chai 20"), deps)
    assert deps.backend.saved == [[CHAI]]
    assert "Saved 1 expense" in deps.telegram.sent[-1][1]
    assert calls[0][1] == date(2026, 12, 20)


def test_unlinked_chat_does_not_call_the_model():
    deps, calls = make(linked=False)
    handle_update(msg("chai 20"), deps)
    assert calls == [] and "isn't linked" in deps.telegram.sent[-1][1]


def test_link_with_start_payload():
    deps, _ = make(linked=False)
    handle_update(msg("/start ABCD2345"), deps)
    assert "Linked to alice" in deps.telegram.sent[-1][1]


def test_bad_code_is_reported():
    deps, _ = make(linked=False)
    handle_update(msg("/link ZZZZ2345"), deps)
    assert "wrong or has expired" in deps.telegram.sent[-1][1]


def test_unclear_expense_waits_for_yes():
    deps, _ = make(Outcome(expenses=[CHAI], needs_confirmation=True, question="Aaj ka?"))
    handle_update(msg("chai 20 shayad"), deps)
    assert deps.backend.saved == []
    text, buttons = deps.telegram.sent[-1][1], deps.telegram.sent[-1][2]
    assert "Please check" in text and buttons[0][0] == "✅ Save"
    handle_update(msg("haan"), deps)
    assert deps.backend.saved == [[CHAI]]


def test_save_button_saves_once():
    deps, _ = make(Outcome(expenses=[CHAI], needs_confirmation=True))
    handle_update(msg("chai 20?"), deps)
    data = deps.telegram.sent[-1][2][0][1]
    cb = {"id": "q", "data": data, "message": {"message_id": 5, "chat": {"id": 7, "type": "private"}}}
    handle_update({"update_id": next(counter), "callback_query": cb}, deps)
    handle_update({"update_id": next(counter), "callback_query": cb}, deps)
    assert deps.backend.saved == [[CHAI]]
    assert "expired" in deps.telegram.sent[-1][1]


def test_no_discards_pending():
    deps, _ = make(Outcome(expenses=[CHAI], needs_confirmation=True))
    handle_update(msg("chai 20?"), deps)
    handle_update(msg("nahi"), deps)
    assert deps.backend.saved == [] and "not saved" in deps.telegram.sent[-1][1]


def test_duplicate_update_is_ignored():
    deps, _ = make()
    update = msg("chai 20")
    handle_update(update, deps)
    handle_update(update, deps)
    assert len(deps.backend.saved) == 1


def test_group_chats_are_ignored():
    deps, calls = make()
    handle_update(msg("chai 20", chat_type="group"), deps)
    assert calls == [] and deps.telegram.sent == []


def test_rate_limit_protects_credits():
    deps, calls = make()
    for _ in range(3):
        handle_update(msg("chai 20"), deps)
    assert len(calls) == 2 and "a lot of messages" in deps.telegram.sent[-1][1]


def test_non_expense_gets_help():
    deps, _ = make(Outcome())
    handle_update(msg("hello"), deps)
    assert "didn't find an expense" in deps.telegram.sent[-1][1]


def test_errors_are_reported_not_raised():
    deps, _ = make()

    def boom(text, today):
        raise RuntimeError("api down")

    deps.extract = boom
    handle_update(msg("chai 20"), deps)
    assert "went wrong" in deps.telegram.sent[-1][1]


def test_model_quota_message():
    from bot.extractor import ModelBusyError

    deps, _ = make()

    def busy(text, today):
        raise ModelBusyError("429")

    deps.extract = busy
    handle_update(msg("chai 20"), deps)
    assert "too many requests" in deps.telegram.sent[-1][1]
