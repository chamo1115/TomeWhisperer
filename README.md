# TomeWhisperer v0.1

Telegram book memory + recommendation bot powered by pre-seeded OpenLibrary books, local Ollama LLM, and LangGraph.

## What it does

- Log books you've **read** and build a personal memory
- Get **recommendations** via vector search + LLM (book IDs only — no hallucinated titles)
- Save recs to a **want list**
- Reply over **Telegram** (Bot API webhook) or **CLI** (`POST /chat` / `chat_cli.py`)

## Dataset placement

Book catalog comes from `scripts/prune_goodreads.py`, which writes:

```
data/books_catalog.jsonl
```

`init_db.py` loads this file by default (no `--jsonl` flag needed).

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/) with **`qwen2.5:14b`** (intent parsing + recommendations):
  ```bash
  ollama pull qwen2.5:14b
  ```
- **Embeddings** use `sentence-transformers/all-MiniLM-L6-v2` via pip (not Ollama). First `init_db` run downloads the model automatically.
- **No separate vector database** — embeddings are stored as blobs in SQLite; similarity search runs in Python.
- ~16GB RAM recommended for full catalog init (M1/M2 friendly)
- A **Telegram bot** from [@BotFather](https://t.me/BotFather) (`/newbot`)
- **ngrok** (or similar) for HTTPS webhook while developing locally

## Quick start

```bash
cd TomeWhisperer   # your repo root
python -m venv tomewhisperer
source tomewhisperer/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edit as needed
```

### 1. Build catalog + initialize database

**English-only catalog (~300k books, US-focused):**

```bash
# Streams 2.3M Goodreads rows — takes 30–90+ minutes on a laptop
python scripts/prune_goodreads.py \
  --input data/goodreads_books.json \
  --authors data/goodreads_book_authors.json \
  --output data/books_catalog.jsonl \
  --max-books 300000 \
  --english-only \
  --sample-by popularity
```

Then embed into SQLite (also long — plan several hours for 300k):

```bash
python scripts/init_db.py --jsonl data/books_catalog.jsonl
```

This creates `data/tomewhisperer.db`, loads the catalog, and embeds each book. User **read_list**, **want_list**, and **interactions** tables are preserved if you reuse the same DB path (back up `tomewhisperer.db` first if you want to keep beta chat logs while re-embedding only `books`).

Default catalog (80k, all languages) if you skip the prune step above:

```bash
python scripts/init_db.py
```

For a faster smoke test, use a subset:

```bash
head -n 500 data/books_catalog.jsonl > data/books_sample.jsonl
python scripts/init_db.py --jsonl data/books_sample.jsonl
```

**Inspect the database** (CLI):

```bash
sqlite3 data/tomewhisperer.db
.tables
SELECT COUNT(*) FROM books;
SELECT id, title, author FROM books LIMIT 5;
SELECT * FROM users;
.quit
```

Or open `data/tomewhisperer.db` in [DB Browser for SQLite](https://sqlitebrowser.org/).

### 2. Run the API

```bash
./scripts/run_server.sh
# or: uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3. Test via CLI

**Interactive chat** (multi-turn, same user memory):

```bash
python scripts/chat_cli.py
```

**Single HTTP request** (one shot; use the same `phone` each time for continuity):

```bash
curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"phone":"+15551234567","message":"I finished The Martian, loved it"}'
```

Follow-ups like `add first` or `tell me more about the second one` work when you keep the same `phone` — history is stored in SQLite (`interactions`, `read_list`, `want_list`).

### 3-minute acceptance test

1. `"I finished The Martian, loved it"` → logged, asks rec type
2. `"similar sci-fi"` → 1–3 recs with Amazon links, mentions Martian
3. `"add first"` → added to want list
4. `"list"` → shows want list

## Telegram

### Option A — Long polling (easiest local test; no ngrok)

1. Token in `.env` (`TELEGRAM_BOT_TOKEN` from @BotFather).
2. Check Telegram is reachable from your Mac:
   ```bash
   python scripts/check_telegram.py
   ```
3. Start Ollama, then:
   ```bash
   python scripts/run_telegram_polling.py
   ```
4. Message your bot in Telegram.

You do **not** need `run_server.sh` or ngrok for this mode.

### Option B — Webhook (for 24/7 server / production)

1. In Telegram, open **@BotFather** → `/newbot` → copy the token into `.env`:
   ```bash
   TELEGRAM_BOT_TOKEN=your_token
   TELEGRAM_WEBHOOK_SECRET=any-long-random-string-you-invent
   ```

2. Start Ollama and the API (see above).

3. Expose port 8000 with HTTPS (ngrok):
   ```bash
   ngrok http 8000
   ```

4. Register the webhook (use the **https** URL ngrok prints):
   ```bash
   python scripts/set_telegram_webhook.py https://YOUR-SUBDOMAIN.ngrok-free.app/webhook
   ```

5. Open your bot in Telegram (`t.me/YourBotUsername`) → tap **Start** → send a message.

**Check webhook:** `curl https://api.telegram.org/bot<TOKEN>/getWebhookInfo`

User IDs in SQLite look like `tg:123456789` (Telegram `chat_id`).

**Friends beta:** share the `t.me/...` link; each person taps Start once.

### Telegram won't connect?

If `set_telegram_webhook` or `check_telegram.py` fails with **ConnectTimeout** / **ConnectError**:

- Your Mac cannot reach `api.telegram.org` (network/VPN/firewall) — not an ngrok bug.
- Try: phone hotspot, toggle VPN, or open `https://api.telegram.org/bot<TOKEN>/getMe` in a browser.
- Until fixed, use **`python scripts/chat_cli.py`** for the same bot logic.

## Architecture

```
intake → (rec?) retrieve → recommend → update
              ↘ (other intents) → update
```

| Layer | Choice |
|-------|--------|
| LLM (recommend / discuss) | Ollama + `qwen2.5:14b` |
| LLM (intent classify) | Ollama + `qwen2.5:7b` |
| Orchestration | LangGraph 0.2+ |
| API | FastAPI |
| Storage | SQLite + aiosqlite |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` |

## Key rules

- LLM can **only** output `book_id` values that exist in the `books` table
- Pydantic validates IDs; retries up to 2× on parse failure
- Multi-book messages → "one at a time for now"
- Missing books → "I don't have that one yet. Author?"

## Beta observability

Every turn logs to SQLite `interactions`: `action_plan_json`, `entities_json` (`rec_want`, `rec_avoid`), `parse_fail`, `latency_ms`, `node_timings_ms`, `weak_match`, `discuss_guard_triggered`, and `user_feedback` when friends reply *wrong* or *bad rec*.

**Daily CLI review**

```bash
python scripts/review_interactions.py
python scripts/review_interactions.py --feedback-only
python scripts/review_interactions.py --json
```

**Dashboard (Streamlit)**

```bash
pip install streamlit   # included in requirements.txt
streamlit run scripts/dashboard.py
```

**Server logs with latency**

```bash
./scripts/run_server.sh   # sets LOG_LATENCY=1, tees to logs/server-YYYYMMDD.log
```

## Metrics (manual SQL)

```sql
-- Parse fail rate
SELECT AVG(parse_fail) * 100 FROM interactions;

-- Flagged turns
SELECT id, user_msg, substr(bot_msg, 1, 80), user_feedback
FROM interactions WHERE user_feedback IS NOT NULL ORDER BY id DESC;

-- Weak catalog matches
SELECT id, entities_json, weak_match FROM interactions WHERE weak_match = 1;

-- Per-node latency breakdown (last 10 turns)
SELECT intent, action_plan_json, latency_ms, node_timings_ms, substr(user_msg, 1, 40) AS msg
FROM interactions ORDER BY id DESC LIMIT 10;

-- p95 latency
SELECT latency_ms FROM interactions ORDER BY latency_ms
LIMIT 1 OFFSET (SELECT CAST(COUNT(*) * 0.95 AS INT) FROM interactions);

-- Rec coverage (interactions with recommendations)
SELECT AVG(CASE WHEN book_ids_recommended != '[]' THEN 1.0 ELSE 0.0 END) * 100
FROM interactions WHERE intent = 'rec';
```

## Tests

```bash
pytest tests/ -v
```

Unit/e2e tests mock the LLM so Ollama doesn't need to be running.

## Environment variables

| Item | Env var | Required? |
|------|---------|-------------|
| Telegram bot token | `TELEGRAM_BOT_TOKEN` | Yes |
| Webhook secret | `TELEGRAM_WEBHOOK_SECRET` | Recommended |
| Amazon affiliate tag | `AMAZON_AFFILIATE_TAG` | Optional |

## Explicitly out of v0.1

- Goodreads API / live search
- Multi-book in one message
- Edit/delete lists
- User prefs UI
- Cover images
- Proactive broadcasts
