# M1.7 friend playtest — demo script (memory-first)

**Purpose:** Repeatable CLI/Telegram walkthrough for playtest facilitators. Validates **M1.68 capture** + **M1.7a Phase 1** backlog decisions before **M1.696 Whisper** and the 20–50 user cohort.

**Automated gates (CLI/dev):**

- M1.68: `python scripts/verify_m168_phase89.py`
- Routing: `python research/scripts/run_e1_routing_eval.py --label post_phase1` (dev sanity check)

**Telegram gate:** After **M1.67** deploy — repeat full script on `@TomeWhispererBot`.

**Duration:** ~20–25 minutes per participant  
**Fresh phone per session** (e.g. `+15559999001` … `+15559999050`)

**Playtest script:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § MVP magical moments + success metrics

---

## Prerequisites

- Bot running (`python scripts/chat_cli.py +PHONE` or Telegram on M1.67)
- Empty DB row for participant phone (or `scripts/wipe_user_data.py +PHONE`)
- Facilitator has DB verify snippet (below)
- Participant fits **ICP**: 10+ saved unread titles habit, uses Notes/Libby/Goodreads, friend recs welcome

---

## Act 1 — First contact (M1.68 welcome)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 1.1 | `hi` or `/start` | Memory-first welcome: **Import**, **Decide**, Discuss, Whisper, Find |
| 1.2 | (read aloud) | Copy mentions **reading memory**, messy Notes OK — **not** “AI recommendations” |

---

## Act 2 — Messy memory import (M1.68)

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

**Magical moment #1 starts here** — memory captured.

---

## Act 3 — Chat log with note (M1.68)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 3.1 | `I loved Hyperion because the worldbuilding` | Single book logged; not recommend |
| 3.2 | DB verify | Hyperion `read_note` + rating 5 |

---

## Act 4 — Backlog decision (M1.7a Phase 1 — core MVP)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 4.1 | `What should I read next?` | Picks from **want list** (≥2 titles from import); cites notes or read context; **not** random catalog strangers |
| 4.2 | `I'm exhausted — something light from my unread list` | Mood-aware pick from backlog; mentions lightness / short reads if notes support it |
| 4.3 | (facilitator) | Footer does **not** ask to add books already on want list |

**Magical moment #1 pass:** paste + “what next?” clearly uses *their* memory.

---

## Act 5 — Memory discuss (M1.7a Phase 1)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 5.1 | `Why do you think I'll like #1?` or `tell me more about pick #1` | Discuss — stays on thread; explains pick; **not** new catalog rec |
| 5.2 | `Can this work if I'm tired of long books?` (follow-up) | Continues discuss — **not** import, list, or help menu |
| 5.3 | `Why did I save River of Doubt?` | Uses `want_note` (Martin) if present — **not** invented history |

**Magical moment #2 pass:** “why saved” / compare answered from memory.

---

## Act 6 — Catalog fallback (regression)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 6.1 | `Recommend something new in sci-fi I haven't heard of` | **Catalog** path (M1.6); explicit discovery OK |
| 6.2 | `Please recommend my next read` | **Recommend** from backlog or read profile — **not** read list display |

---

## Act 7 — Close the loop (M1.69 find_book)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 7.1 | `help me find #1` | Links for **first pick** from last backlog rec (ordinal correct) |
| 7.2 | `help me find [title from pick]` | Links for named title |
| 7.3 | (optional) `Where can I find it?` after discuss | Resolves to **last discussed** book |

---

## Act 8 — Compound log + rec (regression)

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 8.1 | `I finished The Martian. What should I read next?` | Martian logged **and** rec reply (compound) |
| 8.2 | DB | Martian on read list |

---

## Act 9 — Whisper (M1.696)

| Step | User says | Pass criteria | Phase |
|------|-----------|---------------|-------|
| 9.1 | Sender whispers book with note → recipient **Add to TBR** | Title on want list + sender note in `want_note` | **4.1 ✅** |
| 9.2 | `What did [friend] recommend?` | Lists friend rec from `friend_recommendations` memory | **4.2 ⬜** |

**Magical moment #3** — friend memory (9.2 ships with M1.696 Phase 4.2).

---

## Exit interview (required — do not skip)

Ask aloud; note verbatim quotes:

1. “Where do you keep reading lists today?” (Notes, Libby, mental, Goodreads)
2. “What would you use this **instead of**?”
3. “Would you keep adding books here?”
4. “Would you trust this as your **main TBR**?”
5. “What part felt like **work**?”
6. “What would make you come back **next week**?”
7. **Retention thesis:** “If this bot forgot everything you imported tomorrow, how annoyed would you be?” (1–5)
8. “What felt **missing**?”

---

## Facilitator scorecard (draft targets)

| Signal | This session |
|--------|--------------|
| Imported ≥10 books or ≥5 with notes | ☐ |
| Asked “what next?” in session 1 | ☐ |
| Asked why-saved / compare / discuss follow-up | ☐ |
| Used find_book after a pick | ☐ |
| Annoyance if deleted ≥4/5 | ☐ |
| Primary usage felt like catalog discovery | ☐ bad |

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
- TW-REG-107 — backlog rec manual gate
- TW-REG-119–127 — discuss / find_book / list routing (post–Phase 1 fixes)
- `python scripts/verify_m168_phase89.py` — M1.68 Phases 8–9
