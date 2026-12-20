from fastapi.testclient import TestClient

from bot import main


def test_webhook_rejects_missing_or_wrong_secret(monkeypatch):
    for name, value in {"ANTHROPIC_API_KEY": "x", "TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_WEBHOOK_SECRET": "hook-secret",
                        "BACKEND_URL": "http://b", "BOT_API_SECRET": "s"}.items():
        monkeypatch.setenv(name, value)
    main.get_deps.cache_clear()
    handled = []
    monkeypatch.setattr(main, "handle_update", lambda update, deps: handled.append(update))
    client = TestClient(main.app)

    assert client.post("/telegram/webhook", json={"update_id": 1}).status_code == 401
    assert client.post("/telegram/webhook", json={"update_id": 1},
                       headers={"X-Telegram-Bot-Api-Secret-Token": "nope"}).status_code == 401
    ok = client.post("/telegram/webhook", json={"update_id": 1},
                     headers={"X-Telegram-Bot-Api-Secret-Token": "hook-secret"})
    assert ok.status_code == 200 and handled == [{"update_id": 1}]
    assert client.get("/health").json() == {"status": "ok"}
    main.get_deps.cache_clear()
