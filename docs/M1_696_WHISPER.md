# M1.696 — Whisper (Telegram social share)

**Status:** Phase **4.2 ✅ signed off** (2026-07-13) — Phases **1–4.2 ✅**. Whisper product path complete for playtest. **Active:** M1.7a Phase 5.1 — **A+B+C ✅** (C smoke signed off) → commit/push → M1.7 video playtest.

**Last updated:** 2026-07-14 — Phase 5.1C signed off + recommend blurb polish.

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.696, D15 (onboarding), D21 (reading memory). **M1.7a:** whisper must persist `friend_recommendations` + `reading_events` — see [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) Phase 4. **Discuss quality:** [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).

---

## Session checkpoint — 2026-07-14 (pause — Phase 5.1 A+B done)

**Branch:** `m696-whisper-phases-1-2`

**Where work moved:** Whisper 4.2 is done. Continue on **[M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md)** — that doc is the source of truth for discuss synthesis.

| Milestone piece | Status |
|-----------------|--------|
| M1.696 Phase 4.2 | ✅ pushed `a85fc3d` |
| Phase 5.1 **A + A+** | ✅ committed `1c6b2df` |
| Phase 5.1 **B** | ✅ signed off + pushed `afae5ec` |
| Phase 5.1 **C** | ✅ smoke signed off — commit/push + shelf enrich next |
| M1.696 Phase 5 polish | ⬜ optional after/alongside playtest |
| M1.7 playtest | ⬜ after Phase C push + shelf enrich |

**Resume checklist:**

```
[x] Phase 4.2 — friend memory + list footers (pushed)
[x] Phase 5.1A + A+ — unified discuss evidence (1c6b2df)
[x] Phase 5.1B — prompt rebalance / discuss sub-modes (afae5ec)
[x] Phase 5.1C — cross-book contrast + C+ blurb polish (smoke signed off)
[ ] Commit/push Phase C
[ ] Shelf ingest/enrich for playtest account
[ ] M1.696 Phase 5 — whisper polish (optional)
[ ] M1.7 video playtest
```

**Start here when you return:** Commit/push Phase C → `scripts/ingest_shelf_ol.py --all` → [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md) video playtest.

---

## Session checkpoint — 2026-07-13 (Phase 4.2 sign-off)

**Branch:** `m696-whisper-phases-1-2` (**pushed**).

**Runtime:** `python scripts/run_telegram_polling.py` on Mac · bot `@TomeWhispererBot` · DB `data/tomewhisperer.db`.

**Playtest account:** Sender `tg:5988752925` (Aurelio).

| Test | Result |
|------|--------|
| **Friend memory write** on whisper redeem | ✅ `friend_recommendations` + `recommended_by_friend` events |
| **`What did Simon recommend?`** | ✅ Returns whispered titles + friend notes |
| **`why did I save #N?`** on friend-whispered book | ✅ Attributes to friend — not “you noted…” |
| **List footers** — `list my TBR` / `list read books` | ✅ Actions + Browse Memory on page 1 |
| **Routing** — Klara misroute, discuss before rec | ✅ Fixed |
| **Recursion fix** — list TBR after justify guard | ✅ No `RecursionError` |

**Automated gate:** `pytest tests/test_whisper_memory.py tests/test_memory_query_routing.py tests/test_memory_discuss.py tests/test_list_display.py -q`

**Next (historical at 4.2 sign-off):** Phase 5.1 A→B→C. **Current:** see § 2026-07-14 checkpoint (A+B done → C).

**Resume checklist (4.2 era — superseded by 2026-07-14):**

```
[x] Phase 4.2 — friend memory + discuss + list footers
[x] git commit + push 4.2
[x] M1.7a Phase 5.1 Phase A — unified evidence in discuss
[x] Phase B — prompt rebalance
[ ] Phase C — cross-book reasoning
[ ] M1.696 Phase 5 — whisper polish
[ ] M1.7 video playtest
```

---

## Session checkpoint — 2026-07-13 (Phase 4.1 sign-off)

**Branch:** `m696-whisper-phases-1-2` (**uncommitted** — 3c + 4.1 + playtest polish; commit before push).

**Runtime:** `python scripts/run_telegram_polling.py` on Mac · bot `@TomeWhispererBot` · DB `data/tomewhisperer.db`.

**Playtest accounts:** Sender `tg:5988752925` · Warm/cold recipient **Simon** `tg:8833180717`.

| Test | Result |
|------|--------|
| **Warm path** — card → **Add to TBR** | ✅ |
| **Cold path** — `/start whisper_{token}` deep link → **Add to TBR** | ✅ (Simon as stand-in for cold recipient) |
| **Already redeemed** — second open of same token | ✅ Friendly error |
| **Want list** — books + sender notes after redeem | ✅ *The Alchemist*, *El Amor en los Tiempos del Colera* |
| **DB spot-check** | ✅ 2 redeemed · 2 want rows · 2 `added_to_tbr` events · 0 `friend_recommendations` (4.2 not yet) |

**Post-playtest polish (same session):**

| Item | Status |
|------|--------|
| Whisper card HTML formatting (warm delivery) | ✅ `send_markdown_reply` in `whisper_delivery.py` |
| Single post-redeem confirmation (no redundant whisper welcome) | ✅ `whisper_redeem.py` |
| Shelf ingest script (playtest catalog prep) | 🟡 `scripts/ingest_shelf_ol.py` — blocked on OL network from dev Mac |

**Automated gate (2026-07-13):** `pytest tests/test_whisper_redeem.py tests/test_whisper_delivery.py tests/test_whisper_share.py tests/test_telegram_whisper_3a.py -q` → **73+ passed**.

**Resume checklist:**

```
[x] Phase 3c — copy polish
[x] Phase 4.1 — recipient redeem (Simon playtest 2026-07-13)
[x] DB spot-check (Simon tg:8833180717)
[ ] git commit + push 3c/4.1
[ ] Phase 4.2 — friend memory (M1.7a Phase 4)
[ ] Phase 4.2.6 — read/want list footers
[ ] M1.7 video playtest / demo script
[ ] M1.67 Oracle deploy (optional)
```

---

## Session checkpoint — 2026-07-10 (Phase 3b sign-off)

**Branch:** `m696-whisper-phases-1-2` (**uncommitted** playtest fixes — commit when ready).

**Runtime:** `python scripts/run_telegram_polling.py` on Mac · bot `@TomeWhispererBot` · DB `data/tomewhisperer.db`.

**Playtest account:** `tg:5988752925` (+13059045141).

| Recipient | Telegram ID | Path | Jul 10 result |
|-----------|-------------|------|---------------|
| **Simon** (brother, on bot) | `tg:8833180717` | **Warm** | ✅ Jul 10 card; **Jul 13** full 4.1 redeem (Add to TBR + want list) |
| **Fabio** (not on bot) | `tg:7777163531` | **Cold `dm_link`** | ✅ Sender-side: name resolved (~Fabio), **Send to Fabio** opens pre-filled DM; Fabio receipt **not re-verified** on his phone |

**Automated gate (2026-07-10):** `pytest tests/test_whisper_share.py tests/test_whisper_delivery.py tests/test_telegram_whisper_3a.py tests/test_playtest_routing.py tests/test_list_utils.py -q` → **86 passed**.

**Product decision P1 (cold transport):** **Signed off** — Option A: warm in-bot delivery + cold **Send to {name}** (when `@username` known) or **Share whisper** fallback. Bots cannot auto-DM without sender tap.

**Known deferrals (non-blocking for 3b → 3c):**

| Item | Notes |
|------|--------|
| Fabio cold E2E | Sender path verified; recipient tap-through not double-checked |
| Inline button label “Fabo” | Telegram button text truncation; message body uses full name |
| `pending_whisper_ui_cleanup` stale | One orphaned cleanup row on sender profile — clears on next text message (W8) |
| Orphan whispers (no recipient) | Test-session artifacts (e.g. *Fahrenheit 451*, *Lost Symbol* note saved but friend not picked) |
| Recipient **Add to TBR** | ✅ **Phase 4.1** — signed off Jul 13 (Simon) |
| `sendChatAction` ConnectTimeout | Transient VPN/proxy; bot continues without typing indicator |

---

## Session checkpoint — 2026-07-07 (historical)

**Branch:** `m696-whisper-phases-1-2` (pushed; **local uncommitted changes** on top — commit before long break if you want a clean restore point).

**Runtime:** `python scripts/run_telegram_polling.py` on Mac · bot `@TomeWhispererBot` · DB `data/tomewhisperer.db`.

**Playtest account:** `tg:5988752925` (+13059045141). Warm recipient tested: **Simon** (brother, on bot). Cold recipient tested: **John Scott** (not on bot).

### Completed ✅

| Area | What shipped |
|------|----------------|
| **Phase 1** | `book_whispers` + `friend_recommendations` schema; CRUD; `tests/test_book_whispers.py` |
| **Phase 2.1** | LangGraph whisper route; core resolution (want/read title, last-rec ordinal); pending note; `_run_whisper` |
| **Phase 2.2** | List ordinal (`#N from read/want list`), conversation focus (`whisper this`), clarifier; `last_list_kind` for bare `number N` |
| **Phase 3a** | `KeyboardButtonRequestUsers` **Choose friend** after note; `pending_whisper_send`; `users_shared` handler; reply markup on Telegram |
| **Phase 3b** | `deliver_whisper()` warm + cold; DM deep link (Improvement A); friend name from `user_shared` merge; keyboard cleanup | ✅ signed off 2026-07-10 |

### Playtested manually (2026-07-03 / 07-04 / **07-10**)

| Flow | Result |
|------|--------|
| Warm → Simon (*Brave New World*, Jul 4) | ✅ Card in Simon's bot chat; “Sent to *Simon* in TomeWhisperer” |
| Warm → Simon (*Why Fish Don't Exist*, *Siddhartha*, Jul 10) | ✅ Repeat warm deliveries; Simon received card + welcome |
| Cold → Fabio (`dm_link`, Jul 10) | ✅ **Send to Fabio** + confirmation with name in italics; Fabio receipt not re-checked |
| Read list → `whisper #6 from read list` → note | ✅ Book locked (*Blue Ocean Strategy*); note saved |
| Note with “highly recommend…” (*Lost Symbol*, Jul 10) | ✅ Stays on whisper route (whisper row created); friend pick optional / session abandoned |
| Cold → John Scott (Jul 4) | ✅ Share sheet worked; keyboard cleanup fixed in later builds |
| `whisper number 12 to friend` after list | ✅ Fixed — resolves read-list ordinal |

**Overnight idle (Jul 3 ~4:02 PM → Jul 4 morning):** No new users; polling healthy.

### Remaining before M1.7 playtest ⬜

**M1.7a Phase 5.1 — Discuss synthesis:** [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md) — **A+B ✅ → C next** (2026-07-14 checkpoint).

**M1.696 Phase 5 — Polish + M1.7 demo gate (not started).**

**Playtest prep (parallel):** Personal shelf OL enrichment via `scripts/ingest_shelf_ol.py` (optional).

### Open product / API decision

**P1 — Cold path transport:** ✅ **Decided 2026-07-10** — Option A (Share sheet + **Send to {name}** when `@username` known). See § Locked product decisions.

### Key files touched (uncommitted — 3c + 4.1)

`app/whisper_redeem.py` · `app/whisper_share.py` · `app/whisper_delivery.py` · `app/telegram_handlers.py` · `app/telegram_format.py` · `app/action_runner.py` · `tests/test_whisper_redeem.py` · `scripts/ingest_shelf_ol.py` (playtest prep)

### Resume checklist (copy when back)

```
[x] pytest whisper + routing suite (86 passed, 2026-07-10)
[x] manual: warm (Simon) + cold (Fabio dm_link) on tg:5988752925
[x] P1 cold-path transport — Option A signed off
[x] Phase 3c — copy polish
[x] Phase 4.1 — recipient redeem (Simon playtest 2026-07-13)
[ ] git commit + push 3c/4.1
[ ] Phase 4.2 — friend memory (M1.7a Phase 4)
[ ] M1.67 Oracle deploy (optional, pre-playtest)
[ ] M1.7 friend playtest
```

---

## Locked product decisions (agreed in build + playtest)

These were agreed during M1.696 implementation or Jul 3–4 Telegram playtest. **Do not revert without explicit product sign-off.**

| # | Decision | Status |
|---|----------|--------|
| **D1** | **Turn order:** book resolve → personal note → **Choose friend** (RequestUsers). **No** typed recipient-name step (Phase **3a′ skipped**). | ✅ Shipped |
| **D2** | **Single action after note:** show **Choose friend** reply keyboard only — **no** Share button before contact pick. | ✅ Shipped |
| **D3** | **Path routing after friend pick:** warm = bot delivers card to recipient's bot chat; cold = sender gets **[Share whisper]** inline → `t.me/share/url`. Share **only** on cold path, **after** friend is chosen. | ✅ Shipped (keyboard cleanup bug remains) |
| **D4** | **Share preview copy:** `{sender} thinks you'll love {title} by {author}. Note: {note}` — **no em-dash** between title and note. | ✅ Shipped (`whisper_share_preview_text`) |
| **D5** | **Warm sender confirmation:** use friend's display name (RequestUsers payload + `getChat` fallback), not generic “your friend”. | ✅ Shipped (uncommitted); re-test |
| **D6** | **Bot profile text:** `TELEGRAM_BOT_ABOUT` in `app/onboarding.py`, synced on polling startup via `set_my_description()`. | ✅ Shipped |
| **D7** | **List ordinals:** after `list read/want`, bare `whisper number N` / `#N` resolves from **last viewed list** (`last_list_kind`); max ordinal = `LIST_PAGE_SIZE` (100). Out-of-range ordinals **must not** become literal titles (e.g. “number 12”). | ✅ Shipped (uncommitted); re-test |
| **D8** | **Pending note capture:** while `pending_whisper` is set, free-text notes stay on whisper route even if they contain “recommend”. Only **command-prefix** interrupts clear pending (not substring backlog/vague-rec heuristics). | ✅ Shipped (uncommitted); re-test |
| **D9** | **List footer hints:** paginated lists suggest `whisper #N` / `whisper number N to a friend`. | ✅ Shipped |
| **D10** | **User-facing copy language:** English only (Telegram + CLI). | ✅ Policy |
| **D11** | **Whisper is any-time LangGraph route** — not post-recommend-only; resolves from read / want / last rec / focus. | ✅ Shipped (Phases 2.1–2.2) |
| **D12** | **Hybrid delivery model** (warm in-bot + cold share sheet) — not share-URL-only, not bot-in-DM impersonation. | ✅ Architecture |

---

## Pending decisions — resolve when you return

**Start here if blocked on product direction.** Engineering recommendation in parentheses.

| # | Question | Context | Recommendation |
|---|----------|---------|----------------|
| **P1** | **Cold path UX without Share button?** | Jul 4 playtest: you asked for saved whisper → choose friend → auto-send to friend's **personal chat** with confirmation like “sent directly to chat” — **no** separate Share button. | **Not Bot API–feasible.** Bots cannot post into A↔B DMs as the sender. **Choose one:** (A) keep **[Share whisper]** + `t.me/share/url` after friend pick; (B) warm-only for friends on bot, tell sender to invite cold friends to `/start` first; (C) defer auto-DM to post-v0 (MTProto / out of scope). **Do not block 4.1** on P1 — fix keyboard cleanup under Option A unless you pick B. |
| **P2** | **`whisper_redeem_book_id` in profile?** | One-turn discuss/find default after recipient redeems. | Decide in **4.1** planning. |
| **P3** | **Whisper welcome copy** | Exact `render_welcome("whisper", …)` wording + CTAs. | Product sign-off after **4.1** E2E. |
| **P4** | **List ordinal help text** | Canonical: `#2 from want list` vs `#2 from my want list` (both work in code). | Pick one for help/onboarding; low priority. |
| **P5** | **Read-list whisper tone** | Preview says “you'll love this” — OK for DNF/abandoned reads? | Optional rating gate or softer copy — **Phase 5** polish. |
| **P6** | **Warm-path privacy** | Should recipient see full sender note on whisper card before Add to TBR? | Current: note visible on card. Confirm or redact for **4.1**. |
| **P7** | **Transport for playtest** | Webhook vs local polling. | **Decided:** polling on Mac (+ optional `TELEGRAM_HTTP_PROXY` / ZionLadder). No change unless M1.67. |

**Implementation debt tied to P1 (not a product decision — just do it):** On cold path, call `remove_keyboard()` when sending Share confirmation so **Choose friend** does not persist alongside inline Share (Jul 4 screenshot bug).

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

**Start here when you return:** Whisper **1–4.2 ✅**. Active work is M1.7a Phase 5.1 Telegram C smoke → M1.7 playtest — see [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).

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

Whisper is a **two-turn LangGraph action** on all channels: resolve book → collect note → create token → (Telegram only) optional **Choose friend** at send prep time.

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

### Turn 2 — note + (Telegram) choose friend

```
User A:
  “the nested stories blew my mind”   (≥3 words)

  → intake: pending_whisper note capture
  → create book_whispers row
  → Bot: preview saved

  CLI: token logged; share UI skipped
  Telegram: **Choose friend** button (RequestUsers) — optional; stores recipient_tg_user_id
            Delivery (warm/cold) ships in Phase 3b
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

**Rule:** One sub-phase = one PR = `pytest -q` green + manual check (where noted) before the next sub-phase.

**Phase map:**

| Phase | Focus | ~Effort | Research gate 🔬 |
|-------|--------|---------|------------------|
| 1 | Data layer | 1 session | `pytest tests/test_book_whispers.py` ✅ |
| **2.1** | Sender route + core resolution (title + last rec) | 1 session | **G5** baseline → interim pytest ✅ |
| **2.2** | Contextual resolution (list ordinal + focus + clarifier) | ½–1 session | **G6** pass ✅ |
| **3a** | Recipient context + RequestUsers + Telegram client basics | 1 session | — ✅ |
| **3b** | Dual delivery (warm in-bot + cold share path) | 1 session | Manual warm + cold ✅ |
| **3c** | Share UI polish + polling callbacks | ½ session | — ✅ |
| **4.1** | Recipient redeem + TBR + next-step copy (Telegram) | 1 session | Manual E2E ✅ (2026-07-13) |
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

### Phase 3a — Telegram client basics + send-time friend pick (~1 session) ✅

**Separation rationale:** Telegram client and optional contact picker are **UX plumbing** on the existing book → note flow — no delivery logic yet. **No recipient name step** (3a′ skipped — avoids double work).

| Step | Task | Status |
|------|------|--------|
| 3a.1 | Extend `telegram_client.py` — `reply_markup`, `answerCallbackQuery`, `editMessageText`; `callback_query` in `allowed_updates` | ✅ |
| 3a.2 | Post-note **Choose friend** via `KeyboardButtonRequestUsers` (send-time only — not before note) | ✅ |
| 3a.3 | `pending_whisper_send` + `recipient_tg_user_id` on `book_whispers` when contact picked | ✅ |
| 3a.4 | ~~3a′ recipient before note~~ — **skipped** (product: keep book → note as-is) | — |
| 3a.5 | pytest: keyboard builders, users_shared handler, reply_markup on Telegram whisper | ✅ |

**Exit:** ✅ Book → note unchanged. On Telegram, post-note shows **Choose friend**; picking a contact stores `recipient_tg_user_id`. Delivery wired in 3b.

**Manual test:** ✅ Telegram — note → **Choose friend** → recipient attached.

---

### Phase 3b — Dual delivery (~1 session) ✅ SIGNED OFF (2026-07-10)

**Separation rationale:** Warm vs cold path is the core product decision — ship and test **before** share-button polish.

**Cold path UX (Improvement A — locked 2026-07-10):**

| Step | Behavior |
|------|----------|
| After **Choose friend** | Warm → bot card in recipient bot chat. Cold → if `@username` known: inline **Send to {name}** opens `t.me/{username}?text=…` (preview + deep link pre-filled). Else: **Share whisper** → `t.me/share/url`. |
| Stale button cleanup | On sender's **next text message**, `editMessageReplyMarkup` removes cold-path inline button from the last whisper handoff message. |

| Step | Task | Status |
|------|------|--------|
| 3b.1 | `deliver_whisper()` — if `recipient_tg_user_id` and user exists in bot DB → **Path A** | ✅ |
| 3b.2 | Path A: `sendMessage` whisper card (preview) to recipient's bot chat; confirm to sender | ✅ playtested (Simon, Jul 4 + Jul 10) |
| 3b.3 | Path B: DM deep link + Share fallback; `remove_keyboard()` on confirmation | ✅ playtested (Fabio `dm_link`, Jul 10) |
| 3b.4 | Lookup: map RequestUsers id → prior `/start` row; fallback to cold if unknown | ✅ |
| 3b.5 | pytest: warm-path mock send; cold-path URL builder; path selection matrix | ✅ (86 tests incl. routing) |
| 3b.6 | Friend display name from `users_shared` + `user_shared` merge (iOS) | ✅ Jul 10 |

**Exit:** ✅ Two-phone manual test — warm: Simon receives card in bot chat; cold: Fabio sender-side `dm_link` confirmed. P1 signed off.

**Deferred to 4.1:** Recipient one-tap **Add to TBR** from deep link (Simon currently needs `/start` manually).

---

### Phase 3c — Share UI polish (~½ session) ✅ SIGNED OFF (2026-07-11)

**Separation rationale:** Polling wiring and copy polish — low risk once 3a/3b behavior is correct.

| Step | Task | Status |
|------|------|--------|
| 3c.1 | Post-note preview: book + author + note snippet + Choose friend hint | ✅ |
| 3c.2 | `callback_query` in `allowed_updates` — polling/webhook script | ✅ (verified in tests) |
| 3c.3 | Sender confirmation copy (warm / cold DM / Share + cold handoff nudge) | ✅ |
| ~~3c.4~~ | ~~Cold re-tap Share edge~~ → **Done in 3b** | ✅ |

**Exit:** ✅ Sender-facing copy centralized in `app/whisper_share.py`; delivery logic unchanged.

---

### Phase 4.1 — Recipient redeem + TBR + next steps (~1 session) ✅ SIGNED OFF (2026-07-13)

**Separation rationale:** Telegram recipient plumbing (deep link, inline callback, want-list add, onboarding flag) is testable **without** memory tables being written.

| Step | Task | Status |
|------|------|--------|
| 4.1.1 | Pre-router: `/start whisper_{token}` before `run_agent`; `callback_query` handler | ✅ |
| 4.1.2 | Whisper card + inline **[Add to TBR]** callback (`app/whisper_redeem.py`) | ✅ |
| 4.1.3 | Redeem: want list add, `mark_whisper_redeemed`, `mark_welcome_sent`, consolidated next-step confirmation | ✅ |
| 4.1.4 | Expired / invalid / already-redeemed → friendly error | ✅ |
| 4.1.5 | pytest: redeem unit + mocked Telegram start/callback | ✅ |
| 4.1.6 | Manual E2E: Simon warm + cold deep link + double-redeem block + DB spot-check | ✅ (2026-07-13) |

**Exit:** Friend opens link or warm card → **Add to TBR** → book on want list + sender note → single confirmation with next-step CTAs.

**Playtest note:** Post-redeem copy uses one message (not separate `render_welcome("whisper")`). Warm card uses Telegram HTML parse mode.

---

### Phase 4.2 — Friend memory + discuss (M1.7a Phase 4) ✅ SIGNED OFF (2026-07-13)

**Separation rationale:** Memory writes and discuss fetchers are **additive hooks** on the Phase 4.1 redeem callback — same transaction, separate PR so recipient UX can ship first.

| Step | Task | Status |
|------|------|--------|
| 4.2.1 | On redeem: insert **`friend_recommendations`** + append **`reading_events`** (`recommended_by_friend`) | ✅ |
| 4.2.2 | `list_friend_recs(from_friend)` + discuss context wiring | ✅ |
| 4.2.3 | Optional: `whisper_redeem_book_id` in profile for one-turn discuss/find default | ✅ |
| 4.2.4 | pytest: memory rows after redeem; `What did [name] recommend?` returns whispered title | ✅ |
| 4.2.5 | Two-phone E2E — recipient redeem → memory query (M1.7 demo step 9.2) | ✅ |
| 4.2.6 | **Read + want list footers** — Actions / Browse Memory hints on page 1 | ✅ |

**Exit:** M1.7a Phase 4 complete. “What did Alex recommend?” answered from `friend_recommendations`.

**Research:** **G7** — interim gate **`tests/test_whisper_memory.py`** ✅; full E7 eval script deferred.

**Follow-on:** Conversation quality → [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).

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
- [x] **Warm delivery:** Friend on bot receives whisper card in bot chat (Phase 3b — playtested Simon).
- [x] **Cold delivery:** Deep link `/start whisper_{token}` → card → Add to TBR (Phase 4.1 — Simon Jul 13).
- [x] Recipient: link or in-bot card → **Add to TBR** → book on want list (Phase 4.1 ✅).
- [x] Recipient: **next-step CTAs** after redeem — single confirmation message (Phase 4.1 ✅).
- [x] Invalid/expired/already-redeemed token → friendly error (Phase 4.1 ✅).
- [x] pytest: whisper CRUD, delivery, TBR callback, redeem flow (`test_whisper_redeem.py` ✅).
- [x] Manual Telegram E2E warm + cold redeem (Simon, 2026-07-13).
- [x] Friend memory: “What did [name] recommend?” (Phase **4.2** ✅).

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
| PR7 | Phase 4.1 — recipient redeem + TBR + next steps ✅ |
| PR8 | Phase 4.2 — friend memory + discuss |
| PR9 | Phase 5 — polish |

**Quality rule:** Each PR = `pytest -q` green + manual check for that sub-phase before merging the next.

---

## Open questions

*(Superseded by § Locked product decisions and § Pending decisions — kept for traceability.)*

1. ~~**Transport:**~~ → **P7 decided:** polling.
2. ~~**3a′ turn order:**~~ → **D1 decided.**
3. **`whisper_redeem_book_id`** → **P2** (4.1).
4. **Welcome copy** → **P3** (4.1 E2E).
5. **List ordinal syntax in help** → **P4**.
6. **Read-list whispers tone** → **P5**.
7. **Warm-path privacy** → **P6**.
8. **Cold-path transport** → **P1** — user preference (Jul 4) vs Bot API limits; **must decide before calling 3b done** if rejecting Share button.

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
| `app/whisper_redeem.py` | Recipient redeem: deep link parse, Add to TBR callback, want list + confirmation (**Phase 4.1 ✅**) |
| `app/telegram_format.py` | Markdown → Telegram HTML; **`send_markdown_reply`** for warm card |
| `app/telegram_handlers.py` | Pre-router: `/start whisper_*`, TBR callback (recipient only) |
| `app/telegram_client.py` | Inline keyboards, RequestUsers, callback API |
| `app/onboarding.py` | Welcome variants; `mark_welcome_sent` on whisper redeem |

---

Speak **English** in all user-facing copy.
