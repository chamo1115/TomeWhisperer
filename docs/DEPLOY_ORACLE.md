# M1.67 — Oracle Cloud deploy (quick reference)

**Status:** **In progress** — implementation plan: **[M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md)**

**Prerequisite:** **M1.68 ✅** complete.

**Blocks:** **M1.7a** Telegram validation · **M1.696** Whisper · **M1.7** playtest.

---

## Why

Corporate / managed Macs may block outbound TCP to `api.telegram.org:443`. The bot must run somewhere that **can** reach Telegram. Oracle **Always Free** ARM (~24 GB RAM) hosts Ollama + the full stack at **$0/month** for beta scale.

---

## What to copy to the VM

| Asset | Notes |
|-------|--------|
| Git repo | `git clone` or `rsync` from Mac |
| `.env` | **Never commit** — `TELEGRAM_BOT_TOKEN`, `DATABASE_PATH`, catalog flags |
| `data/tomewhisperer.db` | ~1.2 GB — `rsync` / `scp` (not in git) |

---

## First-time setup (summary)

Full phased checklist: **[M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md)**

1. Oracle Always Free Ampere A1 (Ubuntu 22.04, ~4 OCPU / 24 GB RAM)
2. `bash scripts/oracle_setup.sh` on VM
3. Copy `.env` + `data/tomewhisperer.db`
4. `ollama pull qwen2.5:14b` + `python scripts/warmup_models.py`
5. `python scripts/check_telegram.py` → OK on VM
6. `systemd` for Ollama + `run_telegram_polling.py`
7. SSH ingress only; bot uses **outbound** polling (no webhook)

---

## Updating after local dev

```bash
cd ~/TomeWhisperer
git pull
source tomewhisperer/bin/activate
pip install -r requirements.txt   # if deps changed
sudo systemctl restart tomewhisperer-bot
```

Re-sync `tomewhisperer.db` only when catalog changes.

---

## Verification

```bash
# Local regression (M1.68 must stay green)
python scripts/verify_m168_phase89.py
pytest -q

# On VM
python scripts/check_telegram.py
python scripts/verify_m167_deploy.py   # after Phase 1 ships
```

---

## Repo work

| Item | Status |
|------|--------|
| `docs/M1_67_ORACLE_DEPLOY.md` | ✅ Plan |
| `scripts/oracle_setup.sh` | ⬜ Phase 1 |
| `deploy/tomewhisperer.service` | ⬜ Phase 1 |
| `scripts/verify_m167_deploy.py` | ⬜ Phase 1 |

---

*Step-by-step commands are added phase-by-phase in [M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md).*
