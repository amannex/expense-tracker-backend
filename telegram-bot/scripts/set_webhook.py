"""Register the bot's webhook with Telegram.

Usage (env vars TELEGRAM_BOT_TOKEN and TELEGRAM_WEBHOOK_SECRET must be set):
    python scripts/set_webhook.py https://your-bot.onrender.com
"""
import os
import sys

import httpx

if len(sys.argv) != 2:
    sys.exit(__doc__)
token = os.environ["TELEGRAM_BOT_TOKEN"]
url = sys.argv[1].rstrip("/") + "/telegram/webhook"
response = httpx.post(
    f"https://api.telegram.org/bot{token}/setWebhook",
    json={
        "url": url,
        "secret_token": os.environ["TELEGRAM_WEBHOOK_SECRET"],
        "allowed_updates": ["message", "callback_query"],
        "drop_pending_updates": True,
    },
    timeout=20,
)
print(response.json())
