# TomeWhisperer

Telegram + CLI book memory and recommendation bot. Remembers what you've read, recommends what to read next, and explains why — powered by a local **Open Library** catalog, **hybrid retrieval** (BM25 + dense + rerank), and **Ollama** (`qwen2.5:14b`).

## What it does

- **Log reads** — single titles or batch lists (“I finished Dune, The Martian, and Ishmael”)
- **Recommend** — hybrid search over ~15k enriched catalog rows; LLM explains locked top-3 picks (no hallucinated titles)
- **Discuss** — Q&A about prior recommendations (“why did you pick #2?”)
- **Want / read lists** — add, list, remove by title or ordinal
- **Telegram** (polling or webhook) or **CLI** (`chat_cli.py` / `POST /chat`)

## Catalog (Open Library — current default)

The active beta catalog is **not Goodreads**. Books come from [Open Library](https://openlibrary.org/) ingest:

```
data/books_catalog_ol.jsonl   # gitignored — build locally
data/tomewhisperer.db         # SQLite: books_ol + users + interactions
```

**Typical setup:**

```bash
# 1. Ingest + clean (once; see docs/M1_75_OPEN_LIBRARY.md)
python scripts/ingest_openlibrary.py --max-works 15000
python scripts/clean_books_catalog_ol.py

# 2. Optional: rules enrichment + hygiene
python scripts/hygiene_catalog_ol.py

# 3. Load into SQLite (embeds each row)
python scripts/init_db_ol.py --append
```

In `.env`:

```bash
CATALOG_SOURCE=openlibrary
HYBRID_RETRIEVE=1
RERANKER_ENABLED=1
```

Legacy Goodreads scripts (`prune_goodreads.py`, `init_db.py`, `books` table) remain in the repo for reference but are **not** the prototype path. See `docs/PRODUCT_ROADMAP.md`.

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/) with **`qwen2.5:14b`** (planner + recommend/discuss):
  ```bash
  ollama pull qwen2.5:14b
  ```
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (pip; downloaded on first run)
- **Reranker (optional but recommended):** `BAAI/bge-reranker-v2-m3` via ModelScope — warmed by `scripts/warmup_models.py`
- **Storage:** SQLite only (no Redis / vector DB); similarity search in-process
- ~16GB RAM recommended for catalog embed + reranker on Apple Silicon
- Telegram bot ([@BotFather](https://t.me/BotFather)) if using Telegram

## Quick start

```bash
cd TomeWhisperer
python -m venv tomewhisperer
source tomewhisperer/bin/activate
pip install -r requirements.txt
cp .env.example .env   # set CATALOG_SOURCE=openlibrary after init_db_ol
```

After `init_db_ol.py` (see above):

```bash
python scripts/warmup_models.py   # cache embedding + reranker locally
./scripts/run_server.sh           # or: uvicorn app.main:app --port 8000
```

**Interactive CLI** (multi-turn, streaming):

```bash
python scripts/chat_cli.py +15551234567   # phone = user id
```

**Single HTTP turn:**

```bash
curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"phone":"+15551234567","message":"I finished The Martian, loved it"}'
```

### Smoke acceptance (same user / phone each turn)

1. `"I finished The Martian, loved it"` → logged; may ask what to recommend next
2. `"similar sci-fi"` → Searching catalog… → 2–3 picks grounded in catalog
3. `"add first"` → saved to want list
4. `"list my read books"` → shows read list

## Architecture

```
intake → (recommend?) retrieve → recommend → update
              ↘ discuss / list / log_read / … → update
```

| Layer | Choice |
|-------|--------|
| Orchestration | LangGraph |
| Planner + recommend/discuss | Ollama `qwen2.5:14b` |
| Retrieve | BM25 + dense RRF → cross-encoder rerank → top 3 locked |
| Query decompose | Rules + optional LLM (`rec_query_decompose.py`) |
| API | FastAPI |
| Storage | SQLite (`books_ol`, read/want lists, interactions) |
| Embeddings | MiniLM-L6-v2 |

Retrieval is **filter-before-rank** (read/want exclusion, audience gates, work dedupe). The recommend LLM **explains** fixed picks — it does not choose from the full catalog.

## Telegram

**Polling (easiest locally):**

```bash
python scripts/check_telegram.py
python scripts/run_telegram_polling.py
```

**Webhook:** see `scripts/set_telegram_webhook.py` + ngrok in older docs; user ids stored as `tg:<chat_id>`.

## Tests

```bash
pytest tests/ -q
```

Most tests mock the LLM; retrieval tests use the test DB fixture.

## Observability

```bash
python scripts/review_interactions.py
python scripts/verify_m16_step3.py --known-anchors   # retrieve pipeline smoke
streamlit run scripts/dashboard.py
```

Regression catalog: `tests/REGRESSION_CASES.md`.

## Environment variables

| Variable | Purpose |
|----------|---------|
| `CATALOG_SOURCE` | `openlibrary` → `books_ol` table (prototype) |
| `HYBRID_RETRIEVE` | `1` = BM25 + dense RRF |
| `RERANKER_ENABLED` | `1` = cross-encoder rerank top 3 |
| `OLLAMA_MODEL` / `OLLAMA_INTENT_MODEL` | Default `qwen2.5:14b` |
| `TELEGRAM_BOT_TOKEN` | Telegram bot |
| `DATABASE_PATH` | SQLite path |
| `ENABLE_PURCHASE_LINKS` | `1` for Libby/Amazon deep links (M1.69) |

Full list: `.env.example`.

## Docs

- [PRODUCT_ROADMAP.md](docs/PRODUCT_ROADMAP.md) — milestones, survey-backed priority
- [M1_75_OPEN_LIBRARY.md](docs/M1_75_OPEN_LIBRARY.md) — catalog ingest + enrichment
- [M2B_INPUT_CONTRACT.md](docs/M2B_INPUT_CONTRACT.md) — future metadata tiers

## Out of scope (beta)

- Goodreads API / live search / profile scrape
- Redis, Postgres, Neo4j
- Edition picker during recommendation
- Proactive broadcasts
