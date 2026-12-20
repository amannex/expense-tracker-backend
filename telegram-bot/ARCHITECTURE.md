# Architecture: Gemini-powered Telegram expense bot

## Goal

Log expenses by chatting: `chai 20, auto 150 kal` becomes two expenses (Food ₹20 and Transportation ₹150,
dated yesterday) in the user's Expense Tracker account, with a confirmation reply.

## Components

```
Telegram ──webhook──▶ Bot service (Python, FastAPI)        ──▶ Gemini API (Flash-Lite, JSON schema output)
                         │  X-Bot-Secret                                │
                         ▼                                              │ JSON validated in code
                     Spring Boot API ──▶ MySQL (Aiven)  ◀───────────────┘
                         ▲
React app ──JWT──────────┘  "Connect Telegram" → one-time code
```

* **Bot service** (`telegram-bot/`): receives Telegram updates, calls Gemini, keeps short-lived conversation
  state, and talks to the backend. It has no database credentials.
* **Spring Boot backend**: owns users and expenses. New endpoints:
  * `POST /api/telegram/link-code`, `GET /api/telegram/status`, `DELETE /api/telegram/link` for the web app (JWT).
  * `POST /api/bot/link | status | unlink | expenses` for the bot service (shared secret, no JWT).
* **Frontend**: a Connect Telegram dialog that shows the code and a `t.me/<bot>?start=<code>` deep link.

## Message flow

1. Telegram POSTs the update to `/telegram/webhook`. The service checks Telegram's secret-token header,
   answers 200 at once, and handles the update in a background task (the backend may need ~50 s to wake up
   on Render's free tier, and Telegram retries slow webhooks). Duplicate `update_id`s are dropped.
2. Commands (`/start CODE`, `/unlink`, …) are handled without the model.
3. For other text, the service first asks the backend whether the chat is linked, so strangers can't use up
   the API quota, then applies a per-chat hourly limit.
4. **Extraction:** one `generate_content` call with `response_mime_type: application/json` and
   `response_json_schema` (generated from a Pydantic model), temperature 0. The reply is parsed back into the
   same Pydantic model; anything that doesn't parse is treated as "couldn't read that".
   The system prompt explains Hinglish amounts (`2k`, `rupay`), relative dates (`aaj`, `kal`, `parso`,
   weekday names) and the ten categories. The user text is wrapped in `<message>` tags and treated as data.
   Today's date (Asia/Kolkata) goes in the user turn so the system instruction stays identical across calls.
   The call sits behind a one-method `ModelClient` interface (`gemini_client.py`), so another provider can be
   plugged in without touching validation, the conversation logic or the eval.
5. **Validation in code** (`extractor.validate`): amounts must be finite, positive and below a cap;
   dates must parse and not be in the future; categories must be in the allowed list; descriptions are
   trimmed (Gemini ignores some schema constraints, so code is the real gate). Anything the model marked uncertain, any amount ≥ ₹5,000, or any value the code had to fix
   means "ask first".
6. **Confirmation:** clear messages are saved immediately. Unclear ones are shown back with Save / Cancel
   buttons (or `haan` / `nahi`), held in memory for 15 minutes. If the amount is missing, the model's
   clarification question is sent instead. If Gemini returns 429 (quota), the user is asked to resend shortly.
7. **Saving:** the bot calls `POST /api/bot/expenses` with the chat id. The backend looks up the user linked
   to that chat and saves through the existing `ExpenseService.createExpense`, so a chat can only ever
   write to its own account, and the usual entity validation applies.

## Account linking and security

* The web app requests a one-time code with the user's JWT. Codes are 8 characters from a 31-letter
  alphabet (~8.5 × 10¹¹ combinations), stored in `telegram_link_codes`, valid 10 minutes, single use; a new
  code replaces the old one.
* Only the bot service can redeem a code, because `/api/bot/**` requires `X-Bot-Secret`
  (compared in constant time; the endpoints are disabled if the secret is missing or short).
* One chat ↔ one account (`telegram_links` has unique `user_id` and `chat_id`). Group chats are ignored.
* JWT auth for the web app is unchanged; `/api/bot/**` is the only newly public path and is guarded by the secret.
* Secrets (Gemini key, Telegram token, webhook secret, bot secret) are environment variables only.

## Database changes

Two new tables created by Hibernate's `ddl-auto: update`: `telegram_links` and `telegram_link_codes`.
No existing table or column is changed, so the live Aiven database is safe and the change is backward
compatible (an older backend simply ignores the new tables).

## Model choice and cost

Default `gemini-3.1-flash-lite`: extraction is a short, well-specified task, and Flash-Lite is fast and
available on the free tier (key from Google AI Studio, no card). A message uses roughly 700 input and
100 output tokens; on the paid tier that is about $0.0003. `GEMINI_MODEL` switches models, and the eval
script compares them on the same samples, so the choice can be backed with numbers. Trade-off: on the
free tier Google may use prompts to improve its products; enabling billing removes that.

## Evaluation

`eval/samples.jsonl` holds 50 labeled messages: English, Hinglish, multi-item, relative dates, `k`
amounts, ambiguous inputs (missing amount, big purchases), non-expenses (salary, refunds, questions) and a
prompt-injection attempt. `eval/run_eval.py` reports exact-match rate, item precision/recall, category and
date accuracy, whether the bot asked for confirmation when it should, latency and what the run would cost on the paid tier, and lists
every miss so prompt changes can be measured rather than guessed.

## Trade-offs and next steps

* Pending confirmations, rate limits and de-duplication live in memory: fine for one instance; for
  several instances, move them to Redis or the database.
* A single model call per message keeps latency and cost low; a second "repair" call on validation failure
  is possible but wasn't needed for the samples.
* Possible additions: `/undo` for the last saved entry, monthly summaries ("is mahine kitna gaya?") through
  a read-only tool, receipts via image input, multi-currency.
