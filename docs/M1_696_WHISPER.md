# M1.696 — Whisper (Telegram social share)

**Status:** **Active** — **M1.68 ✅** · **M1.7a Phases 1–3 ✅** · **Phases 1, 2.1, 2.2 ✅** complete. **Next:** Phase **3a** (recipient context + Telegram client basics). Build on **local Telegram polling**; M1.67 optional.

**Last updated:** 2026-07-03 — Whisper is a **first-class LangGraph route** (like `find_book` / `discuss`), callable **any time**. Book can come from **read list**, **want list**, or **last catalog rec** — not only immediately after a recommend reply. **Delivery** uses a **hybrid model**: in-bot delivery for friends already on the bot; native Telegram share sheet for cold friends (acquisition).

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.696, D15 (onboarding), D21 (reading memory). **M1.7a:** whisper must persist `friend_recommendations` + `reading_events` — see [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) Phase 4.

---

## Problem

Survey job #5 — trusted network effect (Benny → Brandon). Users want to send a **personalized** book pick to a friend, not a generic link dump. Copy-paste acquisition snippets (M1.695) do not capture the “why you’ll love this” social moment.

If the recipient’s journey **ends at “Add to TBR”**, the magic stops — they never discover that TomeWhisperer can **discuss** the book, **find** where to get it, or **recommend** similar reads.

---

## Goal

1. **Sender (User A):** At **any time**, pick a book from their reading life (read list, want list, or last rec) + one-sentence personal note → deliver to a friend via **hybrid Telegram transport** (see § Delivery model).
2. **Recipient (User B):** Receive whisper (in-bot message **or** deep link from share sheet) → **whisper card** → one-tap **Add to TBR**.
3. **Recipient (continued):** Immediately see **TomeWhisperer welcome + next steps** so they can keep chatting — discuss this book, find it, or ask for similar picks.

**Product constraint (v0):** Whisper is **not** a post-recommend footer gimmick. It is an on-demand command — same tier as `discuss` and `find_book`.

---

## Telegram platform constraints (v0)

These constraints drive the hybrid delivery design — **not** a preference for copy-paste or manual URL sharing.

| Constraint | Implication |
|------------|-------------|
| Bots **cannot** post into User A ↔ User B **private DMs** as if they were User A | Whisper cannot appear as a normal DM from the sender's personal account via the bot |
| Bots **can** `sendMessage` to any user who has **`/start`ed** `@TomeWhispererBot` | **Warm friends** receive the whisper card directly in their bot chat |
| `https://t.me/share/url?url=…&text=…` opens Telegram's **native share picker** with pre-filled preview + deep link | **Cold friends** get a one-tap send from User A's account — **not** copy-paste; message originates from sender, link opens bot redeem flow |
| `KeyboardButtonRequestUsers` lets User A pick a contact in-chat | Recipient `user_id` available when friend is chosen before send — enables warm-path lookup |

**Rejected for v0:** Bot impersonating sender in A↔B DMs; requiring recipient to copy a URL from chat; SMS/iMessage share (**M1.695**, deferred).

---

## Prerequisites (hard gates)

| Milestone | Why required | Status |
|-----------|--------------|--------|
| **M1.68** | Welcome + `render_welcome("whisper", …)` with `book_author`, `sender_note` | ✅ |
| **M1.7a** Phases 1–3 | Backlog + memory discuss foundation | ✅ |
| **M1.69** | `find_book` route — “find where to get it” CTA after redeem | ✅ |
| Rec + want + read lists | Resolve whisper target from lists, last rec, or title in message | ✅ |
| Telegram bot running | `TELEGRAM_BOT_TOKEN` in `.env`; bot **`@TomeWhispererBot`**; `python scripts/run_telegram_polling.py` on Mac | ✅ (local polling) |
| **M1.67** | 24/7 Oracle VM | ⬜ **optional** — only if playtest needs always-on bot |

**Does not depend on:** M1.65 catalog miss (post-playtest), M2 taste pillars, M1.67 (for development).

**Start here:** Phase **3a** (recipient context + Telegram client) — Phases 1–2.2 complete on CLI/Telegram text flow.

---

## Configuration

| Setting | Value |
|---------|--------|
| Bot token | `TELEGRAM_BOT_TOKEN` in `.env` (already set) |
| Bot username | `@TomeWhispererBot` |
| Deep link base | `https://t.me/TomeWhispererBot?start=whisper_{token}` |
| Share URL (cold path) | `https://t.me/share/url?url={encoded_deep_link}&text={encoded_preview}` |
| Token expiry | 30 days (env override optional) |
| Recipient fields | `recipient_tg_user_id` (nullable — set when warm path or RequestUsers resolves), `recipient_label` (optional display name for note framing) |

---

## Architecture

| Layer | Approach |
|-------|----------|
| **Routing** | **LangGraph route** — intake early-return → `action_plan: ["whisper"]` → `_run_whisper` in `action_runner.py` (same pattern as `find_book`, `discuss`) |
| **Storage** | `book_whispers` — token, sender, `book_id` and/or `custom_title`/`custom_author`, `source` (`read_list` \| `want_list` \| `last_rec` \| `catalog`), `sender_note`, `recipient_tg_user_id`, `recipient_label`, timestamps |
| **Book resolution** | `resolve_whisper_target()` in `app/whisper_share.py` — multi-source; mirrors `resolve_find_book_target()` priority (see § Book resolution) |
| **Multi-turn note** | `profile_json.pending_whisper` — same pattern as `pending_log_read`; may hold `recipient_label` after Phase 3a; intake checks pending **before** new whisper triggers |
| **Delivery** | **Hybrid** — warm: bot `sendMessage` whisper card to recipient's bot chat; cold: sender opens `t.me/share/url` share picker (Phase 3b) |
| **Telegram (recipient)** | Pre-router in `telegram_handlers.py` for `/start whisper_{token}` + `callback_query` — redeem is outside LangGraph |
| **Telegram (sender)** | `KeyboardButtonRequestUsers` friend picker; inline [Share whisper] for cold path; extend `telegram_client.py` — keyboards, `answerCallbackQuery`, `editMessageText`; `callback_query` in `allowed_updates` |
| **TBR save** | `store.add_to_want_list(recipient_user_id, book_id)` or custom want row when no catalog id |
| **Post-redeem UX** | **M1.68 welcome module** + whisper-context CTAs (see § Recipient flow) |

**Rejected for v0:** python-telegram-bot SDK (extend httpx client); separate sync sqlite whisper script; storing `@username` as primary key; **whisper-only-after-recommend** coupling; share-URL as the **only** delivery path.

---

## Delivery model (hybrid — v0)

At send time, after book + note + token are ready:

```
                    ┌─ Recipient has /start'ed bot? ─┐
                    │   (recipient_tg_user_id known)  │
                    ▼                                 ▼
            Path A — Warm                      Path B — Cold
     Bot sends whisper card to            Sender taps [Share whisper]
     recipient's @TomeWhispererBot chat   → t.me/share/url share picker
     (normal bot message UX)              → message from sender's account
                                           → friend taps deep link → redeem
```

| Path | When | Recipient experience | Sender experience |
|------|------|---------------------|-------------------|
| **A — Warm** | Friend already uses bot; `recipient_tg_user_id` resolved | Whisper card appears in bot chat — like any other bot notification | Confirm: “Sent to *Alex* in TomeWhisperer” |
| **B — Cold** | Friend not on bot, or contact not resolved | Receives personal message from sender with preview + deep link | Native Telegram contact picker — one tap to send |

**Acquisition:** Path B is intentional — cold friends land on `/start whisper_{token}` and enter the M1.68 onboarding funnel.

**Phase split:** Path selection logic ships in **3b**; share UI polish in **3c**; recipient label + friend picker in **3a**.

---

## Book resolution (v0)

Whisper must work **without** a fresh recommend reply. Resolution order (first match wins):

| Priority | Source | Example input | Resolver |
|----------|--------|---------------|----------|
| 1 | **Last rec ordinal** | `whisper second to a friend`, `whisper #1 to a friend` | `get_last_recommendations` + ordinal (same as `add first`) |
| 2 | **Explicit title in message** | `whisper Hyperion to a friend`, `send Code of Capital to a friend` | Title match: **want list** → **read list** → last rec titles → catalog search |
| 3 | **List ordinal** | `whisper #2 from my want list to a friend`, `whisper #3 from read list` | Paginated list row for target list |
| 4 | **Conversation focus** | `whisper this to a friend` (after discuss/find on a title) | `resolve_conversation_focus_target()` — reuse find_book context |
| 5 | **Ambiguous / missing** | `whisper a book to a friend` | Ask clarifier: “Which book? Name a title or say *whisper second* from your last picks.” |

**Supported sources (all v0):**

| Shelf | When | Notes |
|-------|------|-------|
| **Want list** | Any time | Includes custom want rows from import; friend’s TBR add uses same path |
| **Read list** | Any time | “You loved this — tell a friend”; catalog + custom read rows |
| **Last catalog rec** | Any time while session valid | Ordinals `#1` / `first` / `second` — **not** tied to “immediately after rec” |

**Not in v0:** Free-form title with **no** list/rec match and no catalog hit (→ friendly “I couldn't find that book” + suggest `list want books` or a title from last rec). LLM-planner routing for paraphrases → post-playtest.

**Implementation note:** Store resolved target on `pending_whisper` (`book_id`, `custom_title`, `custom_author`, `source`, display title/author) so turn 2 (note) does not re-resolve.

---

## Recipient flow (v0 — includes “keep the magic”)

```
Friend taps deep link
  → /start whisper_{token}
  → Whisper card: title, author, sender name, personal note, optional catalog pitch
  → Inline: [Add to TBR]

Friend taps Add to TBR
  → add_to_want_list(book_id)
  → Confirm: “Added *{title}* to your want list.”
  → **Welcome + next steps** (from M1.68, whisper-flavored):

     Hi — I'm TomeWhisperer. *{sender}* whispered this book to you.

     Here's what you can do next:
     · **Discuss** it — “tell me more about this book” or “why would I like this?”
     · **Find** it — “help me find {title}” (Libby, Kindle, audiobook…)
     · **Recommend** similar — “recommend something like this” or paste what you've read

     Paste a few books you've read anytime — I'll remember them for better picks.

  → Optional: set profile flag `whisper_redeem_book_id` for one turn so discuss/find
    default to the whispered title without re-typing
```

**New vs returning recipient:**

| Recipient | After TBR |
|-----------|-----------|
| **New** (no reads, no prior turns) | Full M1.68 welcome + whisper-context CTAs above |
| **Returning** | Shorter follow-up: confirm TBR + 2–3 CTAs anchored on whispered title |

---

## Sender flow (v0)

Whisper is a **multi-turn LangGraph action**: resolve book → (optional recipient label) → collect note → create token → **deliver** (warm or cold).

### Turn 1 — route + resolve book

```
User A (any time):
  “whisper Hyperion to a friend”          ← from want list
  “whisper Dune to a friend”             ← from read list
  “whisper second to a friend”           ← from last catalog rec
  “whisper #2 from my want list to a friend”

  → intake: pending_whisper check OR looks_like_whisper_request()
  → action_plan: ["whisper"]
  → resolve_whisper_target() → book locked in pending_whisper
  → Bot (Phase 3a): “Who is this for?” — optional skip / defer to send-time picker
     OR (Phase 2.x today): “What would you like to tell them about *{title}*?”
```

### Turn 2 — recipient label (Phase 3a — optional sub-flow)

```
User A:
  “Alex”   (or taps RequestUsers contact — sets recipient_tg_user_id when available)

  → pending_whisper.recipient_label = "Alex"
  → Bot: “What would you tell *Alex* about *{title}*?”
```

**3a′ recipient-context-first:** Ask “Who is this for?” **before** the note so the note prompt is personalized. Actual Telegram contact may still be chosen at send time if not resolved via RequestUsers.

### Turn 3 — note + deliver

```
User A:
  “the nested stories blew my mind”   (≥3 words)

  → intake: pending_whisper note capture
  → create book_whispers row (token + optional recipient_tg_user_id)
  → Bot: preview + delivery UI

  Path A (warm): bot pushes whisper card to recipient's bot chat → confirm to sender
  Path B (cold): inline [Share whisper] → t.me/share/url → native contact picker
```

**CLI / non-Telegram:** Text flow completes through note + token; delivery UI skipped (token logged for manual testing). Same as Phase 2.x today.

### Example journeys (not post-rec only)

| Context | User says | Resolved from |
|---------|-----------|---------------|
| After import, no rec yet | `whisper Code of Capital to a friend` | Want list + `want_note` context |
| Months later | `whisper Dune to a friend` | Read list |
| After backlog rec | `whisper second to a friend` | Last rec session |
| After `list want books` | `whisper #2 to a friend` | Want list ordinal |
| After discuss | `whisper this to a friend` | Conversation focus |

**Trigger phrases (v0, rule-based in intake — no LLM planner required):**

- `whisper {title} to a friend` / `send {title} to a friend`
- `whisper first/second/third to a friend` / `whisper #N to a friend`
- `whisper #N from my want list to a friend` / `… from my read list …`
- `whisper this to a friend` (when conversation focus is set)
- Aliases: `send … to a friend` (same flow)

**Out of scope v0:** Auto-popup after every rec — optional footer hint only; LLM-paraphrase routing (“tell my buddy about that sci-fi one”) → post-playtest.

---

## Implementation phases

**Rule:** One sub-phase = one PR = `pytest -q` green + manual check (where noted) before the next sub-phase.

**Phase map:**

| Phase | Focus | ~Effort | Research gate 🔬 |
|-------|--------|---------|------------------|
| 1 | Data layer | 1 session | `pytest tests/test_book_whispers.py` ✅ |
| **2.1** | Sender route + core resolution (title + last rec) | 1 session | **G5** baseline → interim pytest ✅ |
| **2.2** | Contextual resolution (list ordinal + focus + clarifier) | ½–1 session | **G6** pass ✅ |
| **3a** | Recipient context + RequestUsers + Telegram client basics | 1 session | — |
| **3b** | Dual delivery (warm in-bot + cold share path) | 1 session | Manual warm + cold |
| **3c** | Share UI polish + polling callbacks | ½ session | — |
| **4.1** | Recipient redeem + TBR + welcome (Telegram) | 1 session | Manual two-phone TBR |
| **4.2** | Friend memory + discuss (M1.7a Phase 4) | ½–1 session | **G7** pass |
| 5 | Polish + playtest gate | ½ session | E1 regression optional |

Details: [research/RESEARCH_GATES.md](../research/RESEARCH_GATES.md) · [research/scenarios/whisper_gold.json](../research/scenarios/whisper_gold.json)

### Phase 0 — Prerequisites (M1.68) ✅

Ship M1.68 first: welcome menu, first-contact detection, shared welcome copy function.

**Exit:** ✅ `render_welcome()` API stable; whisper variant includes sender, title, author, sender reason.

#### Welcome API (`app/onboarding.py`)

M1.696 Phase 4.1 calls `render_welcome()` — do **not** duplicate copy in whisper handlers.

```python
from app.onboarding import render_welcome

# Fresh user /start (already used by action_runner welcome action)
render_welcome("default")

# Returning /start
render_welcome("returning")

# After recipient redeems whisper → book on want list (Phase 4.1)
render_welcome(
    "whisper",
    sender_name="Alex",       # whisper sender display name
    book_title="Hyperion",    # whispered book title
    book_author="Dan Simmons",  # optional — omitted when unknown
    sender_note="the nested stories blew my mind",  # sender's one-sentence reason
)

# Optional: import confirmation uses same formatter as bulk import
render_welcome(
    "after_import",
    count=5,
    list_type="read",        # or "want"
    notes_count=3,
    parsed_count=5,
    skipped_count=0,
    custom_count=1,
    custom_titles=["Obscure Title"],
    truncated=False,
)
```

**Variants:** `default` | `returning` | `whisper` | `after_import`

**Tests:** `tests/test_onboarding.py` (including `test_whisper_variant_snapshot`)

---

### Phase 1 — Data layer (1 session) ✅

| Step | Task |
|------|------|
| 1.1 | `book_whispers` schema — include `book_id`, `custom_title`, `custom_author`, `source`, `sender_display_name`, `sender_note`, token, expiry, `redeemed_at` |
| 1.2 | `friend_recommendations` schema (M1.7a Phase 4) — see [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) |
| 1.3 | `create_book_whisper`, `get_book_whisper_by_token`, `mark_whisper_redeemed` |
| 1.4 | URL-safe token generator — `app/book_whispers.py` |
| 1.5 | pytest: create → lookup → expiry → redeem; custom-title row (no `book_id`) |

**Exit:** ✅ `tests/test_book_whispers.py` green. No Telegram changes.

**Research:** Phase 1 has no E7 baseline requirement — schema + CRUD only. Confirm **`pytest -q`** before starting **G5** (Phase 2.1).

---

## Research gates 🔬 (thesis alignment)

Full gate table: [research/RESEARCH_GATES.md](../research/RESEARCH_GATES.md). Experiment **E7** — whisper routing, target resolution, friend memory ([Experiment_Roadmap.md](../research/Experiment_Roadmap.md) § E7).

| Gate | When | Command / artifact | Pass |
|------|------|-------------------|------|
| **G5** | Before **Phase 2.1** | `run_e1_routing_eval.py --label pre_m696_regression`; when ready: `run_e7_whisper_eval.py --label baseline_pre_m696` | Snapshot saved |
| **G6** | After **Phase 2.2** | `run_e7_whisper_eval.py --label post_m696_whisper_core` | Intent ≥90%, resolution ≥85% on `whisper_gold.json` |
| **G7** | After **Phase 4.2** | `run_e7_whisper_eval.py --label post_m696_friend_memory` | Friend-rec queries ≥85% (W010+) |
| **G4** | Before **M1.7 playtest** | E6 user study | Study complete |

**Interim until `run_e7_whisper_eval.py` ships:** G6 satisfied by **`tests/test_whisper_share.py`** (W001–W004); G7 by **`tests/test_whisper_memory.py`**.

**Hypothesis (thesis):** **H7** — rule-based whisper routing + SQL target resolution achieves ≥85% on expert-labeled whisper scenarios without misrouting discuss/rec paths.

---

### Phase 2.1 — LangGraph route + core resolution (~1 session) ✅

**Separation rationale:** Ship the **M1.7 demo path** and the most common triggers first — named title (want/read) and last-rec ordinal — without depending on list pagination or discuss/find focus state. Turn-1/turn-2 sender flow is complete after this sub-phase.

| Step | Task |
|------|------|
| 2.1.1 | `looks_like_whisper_request()` + intake early route → `action_plan: ["whisper"]` — `app/whisper_share.py`, `app/nodes/intake.py` |
| 2.1.2 | `pending_whisper` in `profile_json` — `app/pending_whisper.py` (stores resolved book payload for turn 2) |
| 2.1.3 | `resolve_whisper_target()` **core** — explicit title → **want list** → **read list** → last rec titles → catalog search; **last rec ordinal** (`first`/`second`/`#N`) |
| 2.1.4 | `_run_whisper` in `action_runner.py` — turn 1: resolve + `set_pending_whisper`; turn 2: validate note (≥3 words) + `create_book_whisper` |
| 2.1.5 | Intake: check `get_pending_whisper()` before new whisper / list / rec routes |
| 2.1.6 | pytest: want-list title, read-list title, last-rec ordinal; note validation; unresolved title → friendly error (not crash) |

**Exit:** ✅ Sender completes text flow on **CLI or Telegram** for:

- `whisper Code of Capital to a friend` (want list — **no rec in session**)
- `whisper Dune to a friend` (read list)
- `whisper second to a friend` (last catalog rec)

Whisper row created (token in dev log). **No delivery UI yet.**

**Research:** Run **G5** baseline before starting this sub-phase ([RESEARCH_GATES.md](../research/RESEARCH_GATES.md)).

---

### Phase 2.2 — Contextual resolution (~½–1 session) ✅

**Separation rationale:** List ordinals and conversation focus reuse **list display** and **find_book context** — separate from core title/ordinal resolution so Phase 2.1 can land without pagination edge cases.

| Step | Task |
|------|------|
| 2.2.1 | Extend `resolve_whisper_target()` — **list ordinal** (`whisper #2 from my want list`, `… read list …`) via list page + row index |
| 2.2.2 | Extend resolver — **conversation focus** (`whisper this to a friend`) via `resolve_conversation_focus_target()` |
| 2.2.3 | **Ambiguous** input (`whisper a book to a friend`) → clarifier reply; do not enter `pending_whisper` |
| 2.2.4 | pytest: list ordinal, conversation focus, clarifier; regression on Phase 2.1 paths |

**Exit:** ✅ All five resolution priorities in § Book resolution work. Pending interrupt behavior (rec/list queries clear draft). Still no delivery UI.

**Research:** **G6** must pass before Phase 3a — E7 eval or interim `tests/test_whisper_share.py` (W001–W009).

**Manual test:** `list want books` → `whisper #2 to a friend` → note; after discuss on a title → `whisper this to a friend` → note.

---

### Phase 3a — Recipient context + Telegram client basics (~1 session)

**Separation rationale:** Friend picker and personalized note framing are **UX-only** additions on the working sender route — no delivery logic yet. Keeps Telegram client work reviewable in isolation.

| Step | Task |
|------|------|
| 3a.1 | Extend `telegram_client.py` — inline keyboards, `answerCallbackQuery`, `editMessageText` foundation |
| 3a.2 | `KeyboardButtonRequestUsers` — “Choose friend” button after note (or before note for 3a′ flow) |
| 3a.3 | `pending_whisper.recipient_label` + optional `recipient_tg_user_id` on contact pick |
| 3a.4 | **3a′ (recommended):** Turn order book → “Who is this for?” → “What would you tell *{name}* about *{title}*?” |
| 3a.5 | Schema migration: `recipient_label`, `recipient_tg_user_id` on `book_whispers` (nullable) |
| 3a.6 | pytest: pending payload with recipient fields; mocked RequestUsers callback |

**Exit:** Sender can name a friend before the note; contact picker stores `recipient_tg_user_id` when Telegram provides it. **No send yet** — post-note still placeholder or token-only confirm.

**Manual test:** Telegram — `whisper Dune to a friend` → “Alex” → note → confirm token created with label.

---

### Phase 3b — Dual delivery (~1 session)

**Separation rationale:** Warm vs cold path is the core product decision — ship and test **before** share-button polish.

| Step | Task |
|------|------|
| 3b.1 | `deliver_whisper()` — if `recipient_tg_user_id` and user exists in bot DB → **Path A** |
| 3b.2 | Path A: `sendMessage` whisper card (preview) to recipient's bot chat; confirm to sender |
| 3b.3 | Path B: build share URL + show [Share whisper] inline button → `t.me/share/url` |
| 3b.4 | Lookup: map RequestUsers id → prior `/start` row; fallback to cold if unknown |
| 3b.5 | pytest: warm-path mock send; cold-path URL builder; path selection matrix |

**Exit:** Two-phone manual test — **warm:** friend with bot receives card in bot chat; **cold:** share picker sends preview + link from sender account.

**Manual test:** Account B has `/start`ed → Account A whispers → B sees card in bot. Account C has not → A gets share picker.

---

### Phase 3c — Share UI polish (~½ session)

**Separation rationale:** Polling wiring and copy polish — low risk once 3a/3b behavior is correct.

| Step | Task |
|------|------|
| 3c.1 | Post-note preview message formatting (title, note snippet, delivery path hint) |
| 3c.2 | `callback_query` in `allowed_updates` — polling/webhook script |
| 3c.3 | Sender confirmation copy: “Sent to *Alex*” vs “Tap Share to send via Telegram” |
| 3c.4 | Edge: re-tap Share for cold path; expired token not shown in preview |

**Exit:** Full sender delivery UX on Telegram matches § Delivery model. Ready for Phase 4.1 recipient redeem.

---

### Phase 4.1 — Recipient redeem + TBR + welcome (~1 session)

**Separation rationale:** Telegram recipient plumbing (deep link, inline callback, want-list add, welcome) is testable **without** memory tables being written. Validates friend onboarding before layering M1.7a friend-rec memory in Phase 4.2.

| Step | Task |
|------|------|
| 4.1.1 | Pre-router in `telegram_handlers.py`: `/start whisper_{token}` before `run_agent`; handle `callback_query` updates (extend polling `allowed_updates`) |
| 4.1.2 | Whisper card message + inline **[Add to TBR]** — `app/whisper_share.py` |
| 4.1.3 | Callback: `add_to_want_list` (catalog `book_id` **or** custom want row), confirm, `mark_whisper_redeemed`, **`render_welcome("whisper", …)`** from M1.68 |
| 4.1.4 | Expired / invalid / already-redeemed token → friendly error |
| 4.1.5 | pytest with mocked Telegram updates (card, TBR callback, welcome, errors) |

**Exit:** Two-phone E2E — friend opens link → **Add to TBR** → book on want list → whisper welcome with discuss/find/recommend CTAs. **Memory query not required yet.**

**Manual test:** Account A shares via **Path B** (Phase 3b) or **Path A** warm delivery → Account B redeems → `list want books` shows title.

---

### Phase 4.2 — Friend memory + discuss (M1.7a Phase 4) (~½–1 session)

**Separation rationale:** Memory writes and discuss fetchers are **additive hooks** on the Phase 4.1 redeem callback — same transaction, separate PR so recipient UX can ship first.

| Step | Task |
|------|------|
| 4.2.1 | On redeem: insert **`friend_recommendations`** + append **`reading_events`** (`recommended_by_friend`) — `app/store.py` / whisper handler |
| 4.2.2 | `list_friend_recs(from_friend)` + discuss context wiring — `app/memory_retrieve.py`, `app/discuss_utils.py` / `action_runner` |
| 4.2.3 | Optional: `whisper_redeem_book_id` in profile for one-turn discuss/find default |
| 4.2.4 | pytest: memory rows after redeem; `What did [name] recommend?` returns whispered title |
| 4.2.5 | Two-phone E2E — recipient redeem → sender/recipient memory query (M1.7 demo step 7) |

**Exit:** M1.7a Phase 4 complete. “What did Alex recommend?” answered from `friend_recommendations`.

**Research:** **G7** must pass — E7 friend-memory scenarios + `tests/test_whisper_memory.py`.

### Phase 5 — Polish + playtest gate (½ session)

| Step | Task |
|------|------|
| 5.1 | Welcome / help copy: whisper examples from read, want, and last rec (not rec-only) |
| 5.2 | Optional rec reply footer: “Share any pick — *whisper {title} to a friend* or *whisper second to a friend*” |
| 5.3 | 30-day expiry |
| 5.4 | M1.7 demo script — whisper from want list **without** requiring catalog rec in same session |
| 5.5 | Full `pytest -q` |

---

## Out of scope (v0 — track later)

| Item | Target |
|------|--------|
| “Say Thanks” relay to sender | v0.2 |
| LLM-planner / paraphrase routing (“tell my friend about that book we discussed”) | Post-playtest |
| Title with **no** list/rec/catalog match | v0.2 — suggest list or clarify |
| CLI / SMS share | **M1.695** (deferred) |
| Whisper analytics dashboard | Post-playtest |

---

## Exit criteria (M1.696 done)

- [x] **Want list:** `whisper {title} to a friend` (no prior rec in session) → note → token created (Phase 2.1 ✅).
- [x] **Read list:** `whisper {title} to a friend` from read shelf → same text flow (Phase 2.1 ✅).
- [x] **Last rec:** `whisper second to a friend` → same text flow (Phase 2.1 ✅).
- [x] **List ordinal + focus + clarifier** (Phase 2.2 ✅).
- [ ] **Warm delivery:** Friend on bot receives whisper card in bot chat (Phase 3b).
- [ ] **Cold delivery:** Share picker sends preview + deep link — not manual copy-paste (Phase 3b–3c).
- [ ] Recipient: link or in-bot card → **Add to TBR** → book on want list (Phase 4.1).
- [ ] Recipient: **welcome + next-step CTAs** (discuss / find / recommend similar) — not dead-end (Phase 4.1).
- [ ] Invalid/expired token → friendly error (Phase 4.1).
- [ ] pytest: whisper CRUD, multi-source resolution, delivery path selection, TBR callback, welcome after redeem.
- [ ] Manual Telegram E2E on two test accounts (warm + cold paths).

---

## Suggested PR sequence

| PR | Phase |
|----|-------|
| PR1 | Phase 1 — data layer ✅ |
| PR2 | Phase 2.1 — sender route + core resolution ✅ |
| PR3 | Phase 2.2 — contextual resolution ✅ |
| PR4 | Phase 3a — recipient context + Telegram client basics |
| PR5 | Phase 3b — dual delivery (warm + cold) |
| PR6 | Phase 3c — share UI polish + polling |
| PR7 | Phase 4.1 — recipient redeem + TBR + welcome |
| PR8 | Phase 4.2 — friend memory + discuss |
| PR9 | Phase 5 — polish |

**Quality rule:** Each PR = `pytest -q` green + manual check for that sub-phase before merging the next.

---

## Open questions

1. **Transport:** webhook vs `scripts/run_telegram_polling.py` for playtest? *(Default: polling — unchanged.)*
2. **3a′ turn order:** Recipient label **before** note (recommended) vs label at send-time only — product sign-off before Phase 3a.
3. **`whisper_redeem_book_id`:** One-turn default for discuss/find — yes/no?
4. **Welcome copy:** Exact whisper-flavored variant — product sign-off after Phase 4.1 E2E.
5. **List ordinal syntax:** `#2 from want list` vs `#2 from my want list` — canonical form in help text (both work in code).
6. **Read-list whispers:** Default copy assumes “you'll love this” — OK for DNF/abandoned titles or gate with rating?
7. **Warm-path privacy:** Should recipient see sender note before tapping Add to TBR, or card-only preview?

---

## Key files (when implementing)

| File | Role |
|------|------|
| `app/book_whispers.py` | Token + whisper CRUD helpers |
| `app/whisper_share.py` | `looks_like_whisper_request`, `resolve_whisper_target`, share URL, whisper card copy, **`deliver_whisper()`** (Phase 3b) |
| `app/pending_whisper.py` | Multi-turn note + resolved book payload + **`recipient_label`** (Phase 3a) |
| `app/nodes/intake.py` | Early route → `action_plan: ["whisper"]`; pending note capture |
| `app/action_runner.py` | `_run_whisper` action handler |
| `app/store.py` | `book_whispers`, `friend_recommendations` tables |
| `app/telegram_handlers.py` | Pre-router: `/start whisper_*`, callbacks (recipient only) |
| `app/telegram_client.py` | Inline keyboards, RequestUsers, callback API, **`sendMessage`** for warm path |
| `app/onboarding.py` | Shared welcome + whisper CTAs |

---

Speak **English** in all user-facing copy.
