# M1.696 — Whisper (Telegram social share)

**Status:** **Active** — **M1.68 ✅** complete · **M1.7a Phases 1–3 ✅** complete. Build on **local Telegram polling**; M1.67 optional.

**Last updated:** 2026-07-02 — Whisper is a **first-class LangGraph route** (like `find_book` / `discuss`), callable **any time**. Book can come from **read list**, **want list**, or **last catalog rec** — not only immediately after a recommend reply.

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.696, D15 (onboarding), D21 (reading memory). **M1.7a:** whisper must persist `friend_recommendations` + `reading_events` — see [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) Phase 4.

---

## Problem

Survey job #5 — trusted network effect (Benny → Brandon). Users want to send a **personalized** book pick to a friend, not a generic link dump. Copy-paste acquisition snippets (M1.695) do not capture the “why you’ll love this” social moment.

If the recipient’s journey **ends at “Add to TBR”**, the magic stops — they never discover that TomeWhisperer can **discuss** the book, **find** where to get it, or **recommend** similar reads.

---

## Goal

1. **Sender (User A):** At **any time**, pick a book from their reading life (read list, want list, or last rec) + one-sentence personal note → send via **native Telegram share** (`t.me/share/url` contact picker).
2. **Recipient (User B):** Open deep link → **whisper card** → one-tap **Add to TBR**.
3. **Recipient (continued):** Immediately see **TomeWhisperer welcome + next steps** so they can keep chatting — discuss this book, find it, or ask for similar picks.

**Product constraint (v0):** Whisper is **not** a post-recommend footer gimmick. It is an on-demand command — same tier as `discuss` and `find_book`.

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

**Start here:** Phase 1 (data layer) — no Telegram changes required.

---

## Configuration

| Setting | Value |
|---------|--------|
| Bot token | `TELEGRAM_BOT_TOKEN` in `.env` (already set) |
| Bot username | `@TomeWhispererBot` |
| Deep link base | `https://t.me/TomeWhispererBot?start=whisper_{token}` |
| Share URL | `https://t.me/share/url?url={encoded_deep_link}&text={encoded_preview}` |
| Token expiry | 30 days (env override optional) |

---

## Architecture

| Layer | Approach |
|-------|----------|
| **Routing** | **LangGraph route** — intake early-return → `action_plan: ["whisper"]` → `_run_whisper` in `action_runner.py` (same pattern as `find_book`, `discuss`) |
| **Storage** | `book_whispers` — token, sender, `book_id` and/or `custom_title`/`custom_author`, `source` (`read_list` \| `want_list` \| `last_rec` \| `catalog`), `sender_note`, timestamps |
| **Book resolution** | `resolve_whisper_target()` in `app/whisper_share.py` — multi-source; mirrors `resolve_find_book_target()` priority (see § Book resolution) |
| **Multi-turn note** | `profile_json.pending_whisper` — same pattern as `pending_log_read`; intake checks pending **before** new whisper triggers |
| **Telegram (recipient only)** | Pre-router in `telegram_handlers.py` for `/start whisper_{token}` + `callback_query` — redeem is outside LangGraph |
| **Telegram client** | Extend `telegram_client.py` — inline keyboards, `answerCallbackQuery`, `editMessageText`; `callback_query` in `allowed_updates` |
| **TBR save** | `store.add_to_want_list(recipient_user_id, book_id)` or custom want row when no catalog id |
| **Post-redeem UX** | **M1.68 welcome module** + whisper-context CTAs (see § Recipient flow) |

**Rejected for v0:** python-telegram-bot SDK (extend httpx client); separate sync sqlite whisper script; storing `@username` as primary key; **whisper-only-after-recommend** coupling.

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

Whisper is a **two-turn LangGraph action** (resolve book → collect note → create token → share UI).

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
  → Bot: “What would you like to tell them about *{title}*?”
```

### Turn 2 — note + share

```
User A:
  “the nested stories blew my mind”   (≥3 words)

  → intake: pending_whisper note capture
  → create book_whispers row
  → Bot: preview + inline [Share whisper]
  → Share opens native Telegram contact picker (t.me/share/url)
```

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

**Rule:** One phase = one PR = pytest green + one manual Telegram check before the next phase.

### Phase 0 — Prerequisites (M1.68) ✅

Ship M1.68 first: welcome menu, first-contact detection, shared welcome copy function.

**Exit:** ✅ `render_welcome()` API stable; whisper variant includes sender, title, author, sender reason.

#### Welcome API (`app/onboarding.py`)

M1.696 Phase 4 calls `render_welcome()` — do **not** duplicate copy in whisper handlers.

```python
from app.onboarding import render_welcome

# Fresh user /start (already used by action_runner welcome action)
render_welcome("default")

# Returning /start
render_welcome("returning")

# After recipient redeems whisper → book on want list (Phase 4)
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

### Phase 1 — Data layer (1 session)

| Step | Task |
|------|------|
| 1.1 | `book_whispers` schema — include `book_id`, `custom_title`, `custom_author`, `source`, `sender_display_name`, `sender_note`, token, expiry, `redeemed_at` |
| 1.2 | `friend_recommendations` schema (M1.7a Phase 4) — see [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) |
| 1.3 | `create_book_whisper`, `get_book_whisper_by_token`, `mark_whisper_redeemed` |
| 1.4 | URL-safe token generator — `app/book_whispers.py` |
| 1.5 | pytest: create → lookup → expiry → redeem; custom-title row (no `book_id`) |

**Exit:** `tests/test_book_whispers.py` green. No Telegram changes.

---

### Phase 2 — LangGraph route + multi-source resolution (1–2 sessions)

| Step | Task |
|------|------|
| 2.1 | `looks_like_whisper_request()` + intake early route → `action_plan: ["whisper"]` — `app/whisper_share.py`, `app/nodes/intake.py` |
| 2.2 | `resolve_whisper_target()` — want list, read list, last rec ordinal, list ordinal, conversation focus — `app/whisper_share.py` |
| 2.3 | `_run_whisper` in `action_runner.py` — turn 1: resolve + `set_pending_whisper`; turn 2: validate note + create row |
| 2.4 | `pending_whisper` in `profile_json` — `app/pending_whisper.py` (stores resolved book payload) |
| 2.5 | Intake: check `get_pending_whisper()` before new whisper / list / rec routes |
| 2.6 | pytest: resolution from each source; note validation; ambiguous title clarifier |

**Exit:** Sender completes text flow from **want list title**, **read list title**, and **last rec ordinal** without a fresh recommend in the same session. Whisper row created (token in dev log). No share button yet.

---

### Phase 3 — Share button + Telegram client (1 session)

| Step | Task |
|------|------|
| 3.1 | Inline keyboard + `answerCallbackQuery` + `editMessageText` — `telegram_client.py` |
| 3.2 | Share URL builder + deep link with `@TomeWhispererBot` |
| 3.3 | Post-note message with [Share whisper] button |
| 3.4 | `callback_query` in `allowed_updates` — polling/webhook script |

**Exit:** Manual test — native share picker opens with preview.

---

### Phase 4 — Recipient redeem + post-TBR welcome (1 session)

| Step | Task |
|------|------|
| 4.1 | Pre-router: `/start whisper_{token}` before `run_agent` |
| 4.2 | Whisper card message + [Add to TBR] callback |
| 4.3 | Callback: `add_to_want_list`, confirm, **`render_whisper_welcome()`** from M1.68 |
| 4.4 | Write `friend_recommendations` + `reading_events` (`recommended_by_friend`) — M1.7a Phase 4 |
| 4.5 | Optional: `whisper_redeem_book_id` in profile for one-turn discuss/find default |
| 4.6 | Expired/invalid token → friendly error |
| 4.7 | pytest with mocked Telegram updates |

**Exit:** Two-phone E2E — friend adds to TBR **and** sees welcome with discuss/find/recommend prompts.

---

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

- [ ] **Want list:** `whisper {title} to a friend` (no prior rec in session) → note → share → native picker.
- [ ] **Read list:** `whisper {title} to a friend` from read shelf → same flow.
- [ ] **Last rec:** `whisper second to a friend` → same flow.
- [ ] Recipient: link → whisper card → **Add to TBR** → book on want list.
- [ ] Recipient: **welcome + next-step CTAs** (discuss / find / recommend similar) — not dead-end.
- [ ] Invalid/expired token → friendly error.
- [ ] pytest: whisper CRUD, multi-source resolution, TBR callback, welcome after redeem.
- [ ] Manual Telegram E2E on two test accounts.

---

## Suggested PR sequence

| PR | Phase |
|----|-------|
| PR1 | Phase 1 — data layer |
| PR2 | Phase 2 — sender + pending note |
| PR3 | Phase 3 — share button |
| PR4 | Phase 4 — redeem + post-TBR welcome |
| PR5 | Phase 5 — polish |

---

## Open questions (post–M1.68)

Revisit before starting Phase 1:

1. **Transport:** webhook vs `scripts/run_telegram_polling.py` for playtest?
2. **`whisper_redeem_book_id`:** One-turn default for discuss/find — yes/no?
3. **Welcome copy:** Exact whisper-flavored variant — product sign-off after M1.68 welcome ships.
4. **List ordinal syntax:** `#2 from want list` vs `#2 from my want list` — pick one canonical form for help text.
5. **Read-list whispers:** Default copy assumes “you'll love this” — OK for DNF/abandoned titles or gate with rating?

---

## Key files (when implementing)

| File | Role |
|------|------|
| `app/book_whispers.py` | Token + whisper CRUD helpers |
| `app/whisper_share.py` | `looks_like_whisper_request`, `resolve_whisper_target`, share URL, whisper card copy |
| `app/pending_whisper.py` | Multi-turn note + resolved book payload |
| `app/nodes/intake.py` | Early route → `action_plan: ["whisper"]`; pending note capture |
| `app/action_runner.py` | `_run_whisper` action handler |
| `app/store.py` | `book_whispers`, `friend_recommendations` tables |
| `app/telegram_handlers.py` | Pre-router: `/start whisper_*`, callbacks (recipient only) |
| `app/telegram_client.py` | Inline keyboards, callback API |
| `app/onboarding.py` | Shared welcome + whisper CTAs |

---

Speak **English** in all user-facing copy.
