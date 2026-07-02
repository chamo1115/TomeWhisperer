# M1.67 — Oracle Cloud deploy (24/7 Telegram) — implementation plan

**Last updated:** 2026-07-02

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.67; [DEPLOY_ORACLE.md](./DEPLOY_ORACLE.md) (quick reference). **Optional** before M1.7 playtest — local Telegram polling is sufficient for building M1.696.

**Status:** **Deferred (optional)** — build features on Mac polling first; deploy when 24/7 hosting is needed.

**Product thesis:** Friends and playtesters use **Telegram**, not `chat_cli.py`. For development and coordinated sessions, **local polling on your Mac** works. Oracle VM is for **always-on** playtest without babysitting the laptop.

---

## Problem

- Dev laptops on corporate / managed networks often **cannot reach** `api.telegram.org:443` (TCP timeout).
- `chat_cli.py` is dev-only — no Whisper deep links, no friend onboarding on real Telegram.
- Playtest (M1.7) requires a **stable bot** that survives laptop sleep and network blocks.

---

## Goal

1. **Always Free** Oracle ARM VM (~4 OCPU / 24 GB RAM, Ubuntu 22.04).
2. **Ollama** + `qwen2.5:14b` on the VM (same stack as local).
3. **Long polling** via `scripts/run_telegram_polling.py` — **no inbound webhook** required.
4. **`systemd`** services — bot + Ollama survive reboot.
5. **Deploy playbook** — `git pull` + restart in ~15 min after local dev.

---

## Locked decisions (Phase 0)

| # | Decision |
|---|----------|
| **D1** | **Long polling** on v1 — not webhook/ngrok. Simpler firewall (SSH only inbound). |
| **D2** | **Single VM** — Ollama + bot + SQLite on one box. No separate DB server in v1. |
| **D3** | **Copy `data/tomewhisperer.db`** to VM via `rsync`/`scp` — not in git (~1.2 GB). Re-sync only when catalog changes. |
| **D4** | **`.env` never committed** — `TELEGRAM_BOT_TOKEN`, `DATABASE_PATH`, catalog flags copied manually. |
| **D5** | **One active poller** — stop local `run_telegram_polling.py` when VM bot is live (Telegram allows one `getUpdates` consumer). |
| **D6** | **Shape:** Ampere A1 Always Free — target **4 OCPU / 24 GB RAM** for `qwen2.5:14b` + embeddings + reranker. |
| **D7** | **Image:** Ubuntu 22.04 LTS. |
| **D8** | **Security:** SSH (22) from owner IP only; no public ports for bot. |

---

## What ships on the VM

| Asset | Source | Notes |
|-------|--------|--------|
| Git repo | `git clone` or `rsync` from Mac | `main` branch at deploy time |
| `.env` | Mac → VM `scp` | Secrets — never commit |
| `data/tomewhisperer.db` | Mac → VM `rsync` | ~1.2 GB Open Library catalog + user data |
| Ollama models | `ollama pull qwen2.5:14b` on VM | ~9 GB download first time |
| HF / ModelScope caches | `warmup_models.py` | Embeddings + reranker weights |

---

## Architecture

```
Telegram users
      │
      ▼  outbound HTTPS (polling)
┌─────────────────────────────────────┐
│  Oracle Always Free ARM VM          │
│  Ubuntu 22.04 · ~24 GB RAM        │
│                                     │
│  systemd: ollama.service            │
│  systemd: tomewhisperer-bot.service │
│                                     │
│  run_telegram_polling.py            │
│    → LangGraph agent                │
│    → Ollama (localhost:11434)       │
│    → SQLite data/tomewhisperer.db   │
└─────────────────────────────────────┘
```

**Rejected for v1:** Webhook + reverse proxy; managed LLM API swap; multi-VM; CI auto-deploy on push.

---

## Phase 0 — User prerequisites (owner: you)

**Exit before repo work:** SSH into a blank Ubuntu VM works.

| Step | Task | Owner |
|------|------|-------|
| 0.1 | Create [Oracle Cloud Free](https://www.oracle.com/cloud/free/) account (card for verification — stay in Always Free tier) | You |
| 0.2 | Generate SSH key: `ssh-keygen -t ed25519 -f ~/.ssh/tomewhisperer_oracle` | You |
| 0.3 | Create **Ampere A1** instance — Ubuntu 22.04, public IPv4, paste **public** SSH key | You |
| 0.4 | Security list: ingress **TCP 22** from your IP | You |
| 0.5 | Confirm SSH: `ssh -i ~/.ssh/tomewhisperer_oracle ubuntu@<PUBLIC_IP>` | You |
| 0.6 | Share with agent: **public IP**, SSH user (`ubuntu`), region name — **not** tokens | You |

**Common blockers:** ARM capacity unavailable in region (try another region or retry later).

---

## Phase 1 — Repo deploy artifacts

| Step | Task | File(s) |
|------|------|---------|
| 1.1 | Bootstrap script: apt packages, Python 3.11+, Ollama install, venv create | `scripts/oracle_setup.sh` |
| 1.2 | Bot `systemd` unit — `run_telegram_polling.py`, restart on failure, `WorkingDirectory` | `deploy/tomewhisperer.service` |
| 1.3 | Optional Ollama `systemd` drop-in or documented `systemctl enable ollama` | docs / script |
| 1.4 | Deploy verify script — remote smoke checklist | `scripts/verify_m167_deploy.py` |
| 1.5 | Expand [DEPLOY_ORACLE.md](./DEPLOY_ORACLE.md) quick-ref | docs |

**Exit criteria:**
- [ ] Scripts exist and are executable
- [ ] `shellcheck` / dry-run review (no secrets in repo)
- [ ] `pytest -q` still green locally (no regressions from deploy files only)

---

## Phase 2 — VM bootstrap (first SSH session)

Run on VM after Phase 0:

```bash
# From Mac — sync repo first (or git clone on VM)
rsync -avz -e "ssh -i ~/.ssh/tomewhisperer_oracle" \
  --exclude '.git' --exclude 'tomewhisperer' --exclude '__pycache__' \
  ~/Desktop/Programming_Projects/TomeWhisperer/ \
  ubuntu@<PUBLIC_IP>:~/TomeWhisperer/

ssh -i ~/.ssh/tomewhisperer_oracle ubuntu@<PUBLIC_IP>
cd ~/TomeWhisperer
bash scripts/oracle_setup.sh
```

| Step | Task |
|------|------|
| 2.1 | `oracle_setup.sh` completes without error |
| 2.2 | `python3 --version` ≥ 3.11 |
| 2.3 | `ollama --version` works |
| 2.4 | venv created at `~/TomeWhisperer/tomewhisperer` (or project convention) |

**Exit criteria:**
- [ ] SSH + setup script green
- [ ] `which ollama` on PATH

---

## Phase 3 — Secrets + database sync

| Step | Task |
|------|------|
| 3.1 | `scp .env` to `~/TomeWhisperer/.env` on VM |
| 3.2 | `rsync data/tomewhisperer.db` to `~/TomeWhisperer/data/` |
| 3.3 | Verify `DATABASE_PATH` in `.env` matches VM path |
| 3.4 | Confirm `TELEGRAM_BOT_TOKEN` present (do not log token) |

```bash
scp -i ~/.ssh/tomewhisperer_oracle .env ubuntu@<PUBLIC_IP>:~/TomeWhisperer/.env
rsync -avz --progress -e "ssh -i ~/.ssh/tomewhisperer_oracle" \
  data/tomewhisperer.db ubuntu@<PUBLIC_IP>:~/TomeWhisperer/data/
```

**Exit criteria:**
- [ ] `.env` on VM; `data/tomewhisperer.db` exists and size ~expected
- [ ] `ls -lh data/tomewhisperer.db` on VM

---

## Phase 4 — Ollama + LLM model

| Step | Task |
|------|------|
| 4.1 | `sudo systemctl enable --now ollama` (if not done by setup) |
| 4.2 | `ollama pull qwen2.5:14b` |
| 4.3 | `curl http://localhost:11434/api/tags` shows model |
| 4.4 | Quick generate smoke: `ollama run qwen2.5:14b "say ok"` |

**Exit criteria:**
- [ ] Model pulled; Ollama responds on localhost:11434
- [ ] RAM headroom acceptable (`free -h`)

---

## Phase 5 — Python deps + model warmup

```bash
cd ~/TomeWhisperer
source tomewhisperer/bin/activate   # or path from setup script
pip install -r requirements.txt
python scripts/warmup_models.py
```

| Step | Task |
|------|------|
| 5.1 | `pip install -r requirements.txt` succeeds on ARM |
| 5.2 | `warmup_models.py` — embedding + reranker caches |
| 5.3 | `python -c "from app.store import Store; import asyncio; ..."` — book count > 0 |

**Exit criteria:**
- [ ] Warmup completes
- [ ] `Store.count_books()` matches local catalog expectation

---

## Phase 6 — Telegram connectivity smoke

```bash
python scripts/check_telegram.py
```

| Step | Task | Pass |
|------|------|------|
| 6.1 | `check_telegram.py` | `OK: connected. Bot @TomeWhispererBot` |
| 6.2 | Stop any **local** polling process | Only one poller |
| 6.3 | Manual: `python scripts/run_telegram_polling.py` (foreground) | Bot prints ready + book count |
| 6.4 | Telegram: send `hi` to `@TomeWhispererBot` | Memory-first welcome (M1.68 Act 1) |

**Exit criteria:**
- [ ] `check_telegram.py` OK **on VM** (not just Mac)
- [ ] One-turn reply on real Telegram

---

## Phase 7 — M1.68 regression on Telegram

Repeat key gates from [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md) on **Telegram** (fresh phone / cleared user):

| Step | User action | Pass |
|------|-------------|------|
| 7.1 | `hi` or `/start` | Import · Decide · Discuss · Whisper · Find; **reading memory** |
| 7.2 | Paste messy combined read/want (Act 2) | Grouped read block + want block + next steps |
| 7.3 | `I loved X because …` | Single `log_read` + note in DB |
| 7.4 | `help me find Dune` | Acquisition links (M1.69) |
| 7.5 | `what should I read next?` | Rec reply (catalog path until M1.7a) |

**Automated guards (run on Mac before/after deploy doc PR):**

```bash
python scripts/verify_m168_phase89.py
pytest -q
```

**Exit criteria:**
- [ ] Acts 1–2 pass on Telegram
- [ ] No duplicate-title false skip (e.g. Deep Learning + Understanding Deep Learning both save)

---

## Phase 8 — systemd + reboot survival

| Step | Task |
|------|------|
| 8.1 | Install `deploy/tomewhisperer.service` → `/etc/systemd/system/` |
| 8.2 | `sudo systemctl daemon-reload && sudo systemctl enable --now tomewhisperer-bot` |
| 8.3 | `journalctl -u tomewhisperer-bot -f` — no crash loop |
| 8.4 | `sudo reboot` — after ~2 min, bot responds on Telegram without manual SSH |

**Exit criteria:**
- [ ] Bot auto-starts after reboot
- [ ] Ollama auto-starts after reboot

---

## Phase 9 — Playbook, docs, milestone close

| Step | Task |
|------|------|
| 9.1 | Document update flow in DEPLOY_ORACLE.md | `git pull` + `pip install` + `systemctl restart` |
| 9.2 | Mark M1.67 ✅ in PRODUCT_ROADMAP.md | |
| 9.3 | Add TW-REG / Suite row for Telegram deploy smoke (optional) | REGRESSION_CASES.md |
| 9.4 | `scripts/verify_m167_deploy.py` — SSH optional remote checks | |

**M1.67 exit criteria (milestone done):**

- [ ] `check_telegram.py` → OK on VM
- [ ] `@TomeWhispererBot` replies within one turn
- [ ] Paste 5+ titles → grouped import confirmation (M1.68)
- [ ] Bot survives VM reboot
- [ ] Deploy playbook documented; owner can update without agent

---

## Regression suite (run after every phase)

```bash
# Local (always)
pytest -q
python scripts/verify_m168_phase89.py

# On VM (Phases 6+)
python scripts/check_telegram.py
python scripts/verify_m167_deploy.py   # after Phase 1 ships
```

| # | Scenario | Must still work |
|---|----------|-----------------|
| R1 | Telegram `hi` | M1.68 welcome |
| R2 | Telegram messy paste | Grouped read/want confirmation |
| R3 | Telegram `help` | Memory-first help text |
| R4 | CLI `chat_cli.py` | Still works locally for dev |
| R5 | `verify_m168_phase89.py` | 175+ tests pass |

---

## Suggested PR / session sequence

| Session | Phase | Risk |
|---------|-------|------|
| 1 | Phase 0 (you) + Phase 1 (repo scripts) | Low |
| 2 | Phases 2–5 (bootstrap + models) | Medium — ARM deps, download time |
| 3 | Phases 6–7 (Telegram smoke + M1.68 gates) | Medium |
| 4 | Phases 8–9 (systemd + docs) | Low |

**Do not enable VM bot until Phase 6 manual smoke passes in foreground.**

---

## Files to create / modify

| Phase | New | Modified |
|-------|-----|----------|
| 1 | `scripts/oracle_setup.sh`, `deploy/tomewhisperer.service`, `scripts/verify_m167_deploy.py` | `docs/DEPLOY_ORACLE.md` |
| 9 | — | `docs/PRODUCT_ROADMAP.md`, `tests/REGRESSION_CASES.md` |

---

## Owner checklist (what you need before we implement Phase 1)

- [ ] Oracle account created
- [ ] VM running with public IP
- [ ] SSH works with your key
- [ ] Ready to `rsync` repo + `.env` + `tomewhisperer.db`
- [ ] Will stop local Telegram polling when cloud bot goes live

---

## After M1.67

```
M1.67 ✅ → M1.7a (backlog-first rec) → M1.696 (Whisper) → M1.7 (playtest)
```

See [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) and [M1_696_WHISPER.md](./M1_696_WHISPER.md).
