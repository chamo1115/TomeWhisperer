# M1.696 — Whisper (Telegram social share)

**Status:** Planned — **M1.68 ✅** complete. **Requires M1.67** for live Telegram.

**Last updated:** 2026-06-18

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.696, D15 (onboarding), D21 (reading memory). **M1.7a:** whisper must persist `friend_recommendations` + `reading_events` — see [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) Phase 4.

---

## Problem

Survey job #5 — trusted network effect (Benny → Brandon). Users want to send a **personalized** book pick to a friend, not a generic link dump. Copy-paste acquisition snippets (M1.695) do not capture the “why you’ll love this” social moment.

If the recipient’s journey **ends at “Add to TBR”**, the magic stops — they never discover that TomeWhisperer can **discuss** the book, **find** where to get it, or **recommend** similar reads.

---

## Goal

1. **Sender (User A):** Wrap a rec pick + one-sentence personal note → send via **native Telegram share** (`t.me/share/url` contact picker).
2. **Recipient (User B):** Open deep link → **whisper card** → one-tap **Add to TBR**.
3. **Recipient (continued):** Immediately see **TomeWhisperer welcome + next steps** so they can keep chatting — discuss this book, find it, or ask for similar picks.

---

## Prerequisites (hard gates)

| Milestone | Why required | Status |
|-----------|--------------|--------|
| **M1.68** | Welcome + `render_welcome("whisper", …)` with `book_author`, `sender_note` | ✅ |
| **M1.67** | 24/7 Telegram bot on Oracle VM | ⬜ |
| **M1.69** | `find_book` route — “find where to get it” CTA after redeem | ✅ |
| Rec + want list | Whisper resolves `book_id` from last rec ordinals; TBR uses `add_to_want_list` | ✅ |
| Telegram bot running | `TELEGRAM_BOT_TOKEN` in `.env`; bot **`@TomeWhispererBot`** | ⬜ (needs M1.67) |

**Does not depend on:** M1.65 catalog miss (post-playtest), M2 taste pillars.

**Start M1.696 after M1.67 + M1.7a Phases 1–3** (or overlap Phase 4 per roadmap). Re-confirm open questions in § Open questions before Phase 1.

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
| **Storage** | `book_whispers` table — `whisper_token`, `sender_user_id` (`tg:{chat_id}`), `sender_display_name`, `book_id`, `sender_note`, `created_at`, `expires_at`, optional `redeemed_at` |
| **Book resolution** | Last rec session + ordinals — same as `add first` / `whisper second to a friend` |
| **Multi-turn note** | `profile_json.pending_whisper` — same pattern as `pending_log_read` |
| **Telegram routing** | Pre-router in `telegram_handlers.py` (**not** LangGraph) for `/start whisper_{token}` + `callback_query` |
| **Telegram client** | Extend `telegram_client.py` — inline keyboards, `answerCallbackQuery`, `editMessageText`; `callback_query` in `allowed_updates` |
| **TBR save** | `store.add_to_want_list(recipient_user_id, book_id)` |
| **Post-redeem UX** | **M1.68 welcome module** + whisper-context CTAs (see § Recipient flow) |

**Rejected for v0:** python-telegram-bot SDK (extend httpx client); separate sync sqlite whisper script; storing `@username` as primary key.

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

```
User A (after a recommend reply):
  “whisper second to a friend”
  → Bot: “What would you like to tell them about *{title}*?” (pending_whisper)
  → User A: one-sentence note (≥3 words)
  → Create book_whispers row
  → Message: preview + inline [Share whisper]
  → Share opens native Telegram contact picker (t.me/share/url)
```

**Trigger phrases (v0, rule-based — no LLM routing):**

- `whisper first/second/third to a friend`
- `send first/second/third to a friend` (alias — same flow)
- (Extend in v0.2 if playtest asks)

**Out of scope v0:** Auto-popup after every rec — footer hint only.

---

## Implementation phases

**Rule:** One phase = one PR = pytest green + one manual Telegram check before the next phase. **Do not touch** intake/recommend/retrieve unless the phase explicitly requires it.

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
| 1.1 | `book_whispers` schema in `Store.init_schema()` |
| 1.2 | `create_book_whisper`, `get_book_whisper_by_token`, `mark_whisper_redeemed` |
| 1.3 | URL-safe token generator — `app/book_whispers.py` |
| 1.4 | pytest: create → lookup → expiry → redeem |

**Exit:** `tests/test_book_whispers.py` green. No Telegram changes.

---

### Phase 2 — Sender trigger + note (1 session)

| Step | Task |
|------|------|
| 2.1 | Rule-based `whisper {ordinal} to a friend` detection — `app/whisper_share.py` |
| 2.2 | Resolve pick from `get_last_recommendations` + ordinal |
| 2.3 | `pending_whisper` in `profile_json` — `app/pending_whisper.py` |
| 2.4 | Pre-router or thin handler: note → create whisper, clear pending |
| 2.5 | pytest: ordinal resolution, note validation |

**Exit:** Sender completes text flow; whisper row created (token in dev log). No share button yet.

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
| 4.4 | Optional: `whisper_redeem_book_id` in profile for one-turn discuss/find default |
| 4.5 | Expired/invalid token → friendly error |
| 4.6 | pytest with mocked Telegram updates |

**Exit:** Two-phone E2E — friend adds to TBR **and** sees welcome with discuss/find/recommend prompts.

---

### Phase 5 — Polish + playtest gate (½ session)

| Step | Task |
|------|------|
| 5.1 | Recommend reply footer: “Say *whisper second to a friend* to share a pick” |
| 5.2 | 30-day expiry |
| 5.3 | M1.7 demo script step 7 |
| 5.4 | Full `pytest -q` |

---

## Out of scope (v0 — track later)

| Item | Target |
|------|--------|
| “Say Thanks” relay to sender | v0.2 |
| LLM-routed “whisper this to my friend” in intake | Post-playtest |
| Whispers for arbitrary titles (not last rec) | v0.2 — `find_book` resolution |
| Custom / non-catalog books in whispers | Post **M1.65** |
| CLI / SMS share | **M1.695** (deferred) |
| Whisper analytics dashboard | Post-playtest |

---

## Exit criteria (M1.696 done)

- [ ] Sender: `whisper second to a friend` → note → share → native picker.
- [ ] Recipient: link → whisper card → **Add to TBR** → book on want list.
- [ ] Recipient: **welcome + next-step CTAs** (discuss / find / recommend similar) — not dead-end.
- [ ] Invalid/expired token → friendly error.
- [ ] pytest: whisper CRUD, TBR callback, welcome after redeem.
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
4. **Additional trigger phrases** beyond `whisper {ordinal} to a friend`?

---

## Key files (when implementing)

| File | Role |
|------|------|
| `app/book_whispers.py` | Token + whisper helpers |
| `app/whisper_share.py` | Trigger detection, share URL, whisper card copy |
| `app/pending_whisper.py` | Multi-turn note state |
| `app/store.py` | `book_whispers` table |
| `app/telegram_handlers.py` | Pre-router: `/start whisper_*`, callbacks |
| `app/telegram_client.py` | Inline keyboards, callback API |
| M1.68 welcome module | Shared welcome + whisper CTAs |

---

Speak **English** in all user-facing copy.
