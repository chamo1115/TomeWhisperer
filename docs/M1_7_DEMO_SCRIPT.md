# M1.7 friend playtest — demo script (memory-first)

**Purpose:** Repeatable CLI/Telegram walkthrough for playtest facilitators. Validates **M1.68 capture** before **M1.7a** backlog-first UX ships.

**Automated gate (CLI/dev):** `python scripts/verify_m168_phase89.py`

**Telegram gate:** After **M1.67** deploy — run Acts 1–4 on `@TomeWhispererBot`.

**Duration:** ~15–20 minutes per participant  
**Fresh phone per session** (e.g. `+15559999001` … `+15559999050`)

---

## Prerequisites

- Bot running (`python scripts/chat_cli.py +PHONE` or Telegram on M1.67)
- Empty DB row for participant phone
- Facilitator has DB verify snippet (below)

---

## Act 1 — First contact (M1.68 welcome)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 1.1 | `hi` or `/start` | Memory-first welcome: **Import**, **Decide**, Discuss, Whisper, Find |
| 1.2 | (read aloud) | Copy mentions **reading memory**, messy Notes OK, chat log example |

**Do not** expect backlog-first rec yet — that's M1.7a.

---

## Act 2 — Messy memory import (Phase 6)

Paste (one message):

```
Books I've finished recently:
Dune (absolutely loved it)
Project Hail Mary (also incredible)
The Elegant Universe (DNF around halfway)
Need to get to:
Hyperion
River of Doubt
Code of Capital because Martin recommended it
```

| Check | Expected |
|-------|----------|
| Bot reply | Counts: 3 read, 3 want; notes saved on read + want |
| `list read books` | Dune, PHM, Elegant Universe — **no notes shown** |
| DB | `read_note` on Dune/PHM; rating on loved/DNF rows; Martin on Code of Capital |

---

## Act 3 — Chat log with note (Phase 7)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 3.1 | `I loved Hyperion because the worldbuilding` | Single book logged; not recommend |
| 3.2 | DB verify | Hyperion `read_note` + rating 5 |

---

## Act 4 — Compound log + rec (regression)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 4.1 | `I finished The Martian. What should I read next?` | Rec picks **then** Martian on read list |
| 4.2 | DB | Martian logged; `read_note` NULL |

---

## Act 5 — Memory gate (pre–M1.7a placeholder)

| Step | User says | Pass criteria (today) |
|------|-----------|------------------------|
| 5.1 | `what should I read next?` | Catalog rec from read history (M1.6 path) |
| 5.2 | `recommend from my backlog` or `pick from my want list` | **Manual note:** full backlog-first UX = **M1.7a** |

**Post–M1.7a:** Step 5.2 becomes primary success metric — picks from want list + notes, not catalog discovery.

---

## Act 6 — Retention interview (script prompts)

1. "Where do you keep reading lists today?" (Notes, Libby, mental, Goodreads)
2. "Would you paste your real list into this bot?"
3. **Hypothesis:** "If this bot forgot everything tomorrow, how annoyed would you be?" (1–5)
4. "What felt missing?"

---

## DB verify snippet

```bash
python3 << 'PY'
import asyncio
from pathlib import Path
from app.store import Store

PHONE = "+15559999099"  # participant phone

async def main():
    store = Store(Path("data/tomewhisperer.db"))
    print("=== READ ===")
    for r in await store.get_read_list(PHONE):
        print(r.get("title"), "| r=", r.get("rating"), "| n=", r.get("read_note"))
    print("=== WANT ===")
    for w in await store.get_want_list(PHONE):
        print(w.get("title"), "| n=", w.get("want_note"))

asyncio.run(main())
PY
```

---

## Regression cross-refs

- Suite 4–7 — import, welcome, paste, chat notes (`tests/REGRESSION_CASES.md`)
- `python scripts/verify_m168_phase89.py` — M1.68 Phases 8–9 + cross-milestone gate
