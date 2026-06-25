# M1.67 — Oracle Cloud deploy

**Status:** Planned — implement after M1.68 phases 5–6 (or in parallel if blocked on Telegram locally).

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.67; blocks **M1.696 Whisper** and **M1.7 playtest**.

---

## Why

Corporate / managed Macs may block outbound TCP to `api.telegram.org:443`. The bot must run somewhere that **can** reach Telegram. Oracle **Always Free** ARM (24 GB RAM) can host Ollama + the full TomeWhisperer stack at $0/month for beta scale.

## What to copy to the VM

| Asset | Notes |
|-------|--------|
| Git repo | `git clone` |
| `.env` | **Never commit** — `TELEGRAM_BOT_TOKEN`, `DATABASE_PATH`, catalog flags |
| `data/tomewhisperer.db` | ~1.2 GB — `scp` / `rsync` (not in git) |

## First-time setup (outline)

1. Create Oracle Always Free Ampere A1 instance (Ubuntu 22.04).
2. Install Ollama → `ollama pull qwen2.5:14b`
3. Python 3.11+ venv → `pip install -r requirements.txt`
4. `python scripts/check_telegram.py` → must print OK
5. `systemd` service for `python scripts/run_telegram_polling.py`
6. Open port 22 only; bot uses **outbound** polling (no inbound webhook required).

## Updating after local dev

```bash
cd TomeWhisperer
git pull
pip install -r requirements.txt   # if deps changed
sudo systemctl restart tomewhisperer-bot
```

Re-sync `tomewhisperer.db` only when catalog changes.

## Repo work remaining

- [ ] `deploy/tomewhisperer.service` — systemd unit
- [ ] `scripts/oracle_setup.sh` — apt + ollama + venv bootstrap
- [ ] Expand this doc with copy-paste commands

---

*Detailed step-by-step commands will be added when M1.67 implementation starts.*
