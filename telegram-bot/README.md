# Telegram expense bot (Gemini)

Send the bot a message like `chai 20, auto 150 kal` and it saves two expenses to your Expense Tracker account.
A small Python FastAPI service: Telegram → this service → Gemini (extraction) → Spring Boot backend (save).
Design notes and trade-offs are in [ARCHITECTURE.md](ARCHITECTURE.md).

## How a user connects

1. In the web app, click **Connect Telegram**. The backend creates a one-time code (8 characters, valid 10 minutes).
2. Tap **Open in Telegram** (or send `/start CODE` to the bot). The bot sends the code to the backend, which links
   that Telegram chat to the logged-in account.
3. From then on, messages in that chat are saved to that account only. `/unlink` in Telegram or
   **Disconnect** in the app removes the link.

## Costs

The bot uses the Gemini API free tier. Create a key at [Google AI Studio](https://aistudio.google.com/apikey)
(no card needed; a Google AI Pro/Gemini app subscription is separate and not required). The default model is
`gemini-3.1-flash-lite`; change it with `GEMINI_MODEL`. Your current free-tier limits are shown at
[aistudio.google.com/rate-limit](https://aistudio.google.com/rate-limit). If a limit is hit, the bot asks the
user to resend in a minute.

Note: on the free tier, Google may use prompts to improve its products, so expense messages are shared with
Google. Enabling billing on the key turns that off; one message is ~1,000 tokens, so paid use costs a
fraction of a cent per message.

Two guards protect the quota: unlinked chats never reach the model, and each chat is limited to
`MAX_MESSAGES_PER_HOUR` (default 30).

## Run locally

```bash
cd telegram-bot
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest                         # unit tests, no keys or network needed
export GEMINI_API_KEY=...      # your own key, never commit it
python eval/run_eval.py        # accuracy on 50 labeled messages (free tier; takes ~4 minutes)
```

To run the bot itself locally, set the variables in `.env.example`, start
`uvicorn bot.main:app --port 8000`, expose it with a tunnel (e.g. `cloudflared`), and register the webhook as below.

## Deploy on Render

1. **Create the bot:** in Telegram, talk to `@BotFather`, run `/newbot`, and keep the token it gives you.
2. **Backend:** on the existing Spring Boot service, add `BOT_API_SECRET` (a random string of 32+ characters)
   and redeploy. The deploy creates two new tables, `telegram_links` and `telegram_link_codes`; existing tables
   are not changed.
3. **Bot service:** New → Web Service → this repository, *Root Directory* `telegram-bot`, runtime Docker,
   health check path `/health`. Add the environment variables from `.env.example` yourself in the Render
   dashboard (`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `BACKEND_URL`,
   `BOT_API_SECRET` with the same value as the backend).
4. **Webhook:** once the service is live, run locally with the token and secret in your shell:
   `python scripts/set_webhook.py https://<your-bot-service>.onrender.com`
5. **Frontend:** set `VITE_TELEGRAM_BOT_USERNAME` (the bot's username, without `@`) on Vercel and redeploy.

On Render's free tier both services sleep after 15 minutes idle. The bot replies to Telegram immediately and
does the work in the background, so the first message after a quiet period just takes up to a minute.

## Bot commands

`/start CODE` or `/link CODE` link this chat · `/help` examples · `/cancel` drop an unconfirmed entry ·
`/unlink` stop saving from this chat. When the bot isn't sure (missing amount, big amount, guessed date),
it shows what it understood with **Save** / **Cancel** buttons; replying `haan` / `yes` also saves.
