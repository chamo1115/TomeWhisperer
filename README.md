# TomeWhisperer

A conversational reading-memory agent that remembers what you read, why you saved it, and recommendations from friends.

### Product Demo (1:45)

<video src="https://github.com/user-attachments/assets/d50523fe-fb6d-463a-b033-3c35c71aa3ca" controls width="360">
  <a href="https://github.com/user-attachments/assets/d50523fe-fb6d-463a-b033-3c35c71aa3ca">▶ Watch the product demo</a>
</video>

Also on the [demo-v1 release](https://github.com/chamo1115/TomeWhisperer/releases/tag/demo-v1).

> Personal reading memory that helps you decide what to read next — recommendations are the *payoff* of memory, not the product.

## What it does

- **Remembers your reading life** — finished books, TBR / want list, notes, and *why* you saved something
- **Recovers meaning on demand** — “Why did I save this?”, “Who recommended it?”, “Will I like this?” grounded in *your* history
- **Captures with low friction** — Telegram chat, paste import, photo / screenshot shelf ingest, friend **Whisper** recommendations
- **Recommends from memory + catalog** — backlog-first picks when you have unread books; hybrid search over a local Open Library catalog when you want something new

## Results

| Metric | Outcome |
|--------|---------|
| Intent routing (memory vs catalog) | **70% → 100%** (n=10 locked scenarios) |
| Photo shelf ingest | **8/8** on locked gold set |
| Catalog | **~14.6k** enriched Open Library works |
| Users | **18** discovery interviews + **31** playtest users |

## Architecture

```mermaid
flowchart LR
  U[Reader] --> TG[Telegram]
  TG --> H[Handlers<br/>cards · photo · whisper]
  H --> G[LangGraph agent]
  G --> A[Actions<br/>lists · notes · discuss]
  G --> R[Retrieve<br/>BM25 + dense RRF → rerank]
  A --> DB[(SQLite<br/>memory + catalog)]
  R --> DB
  G --> LLM[Ollama<br/>Qwen2.5]
  A --> LLM
```

**Flow in one line:** Telegram → handlers → LangGraph (intake → retrieve / actions → reply) → SQLite memory + Open Library catalog → local LLM for planning, discuss, and grounded explanations.

## Tech stack

**Python** · **LangGraph** · **Ollama / Qwen2.5** · **FastAPI** · **SQLite** · **BM25** · **MiniLM** · **RRF** · **BAAI bge-reranker** · **Open Library** · **Telegram** · **OCR** (photo ingest)

| Layer | Choice |
|-------|--------|
| Orchestration | LangGraph |
| Planner + discuss / recommend copy | Ollama `qwen2.5:14b` |
| Retrieve | BM25 + dense RRF → cross-encoder rerank → top-3 locked |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` |
| Storage | SQLite only (no Redis / Postgres in beta) |
| Surface | Telegram (polling or webhook) · CLI · `POST /chat` |

---

## Run locally

```bash
python -m venv tomewhisperer && source tomewhisperer/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Build catalog → SQLite (see docs/M1_75_OPEN_LIBRARY.md)
python scripts/init_db_ol.py --append
ollama pull qwen2.5:14b
python scripts/run_telegram_polling.py   # or: python scripts/chat_cli.py +15551234567
```

**Docs:** [Product roadmap](docs/PRODUCT_ROADMAP.md) · [Post-playtest plan](docs/POST_PLAYTEST_ROADMAP.md) (**resume:** § Session checkpoint 2026-08-17) · [Open Library catalog](docs/M1_75_OPEN_LIBRARY.md) · [Research gates](research/RESEARCH_GATES.md)
