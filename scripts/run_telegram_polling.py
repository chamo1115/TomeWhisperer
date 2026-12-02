#!/usr/bin/env python3
"""
Run the bot via Telegram long polling (no ngrok / webhook required).

Use this when set_telegram_webhook.py fails or for simpler local testing.
Requires your Mac to reach https://api.telegram.org (see scripts/check_telegram.py).

Only one local poller is allowed (exclusive flock). A second start exits immediately
instead of racing getUpdates and double-replying in Telegram.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv()

import httpx

from app.embedder import warmup_embedding_model
from app.reranker import reranker_enabled, warmup_reranker
from app.store import Store
from app.telegram_client import (
    delete_webhook,
    get_updates,
    set_chat_menu_button_default,
    set_my_commands,
    set_my_description,
)
from app.telegram_handlers import process_telegram_update
from app.telegram_polling_lock import PollingAlreadyRunning, acquire_polling_lock
from app.onboarding import TELEGRAM_BOT_ABOUT
from app.moment_nav import jobs_bot_commands

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("telegram_polling")


async def main() -> None:
    store = Store()
    await store.init_schema()

    # Switch off webhook before model warmup so taps during load stay queued
    # (deleteWebhook no longer drops pending updates by default).
    try:
        await delete_webhook(drop_pending_updates=False)
        print("Polling mode: webhook cleared (normal — using getUpdates).\n")
    except Exception:
        logger.warning("Could not clear webhook (will retry via polling loop)", exc_info=True)
        print("Webhook clear failed — will keep retrying getUpdates.\n")

    try:
        await set_my_description(TELEGRAM_BOT_ABOUT)
        print("Bot description synced.\n")
    except Exception:
        logger.warning("Could not set bot description", exc_info=True)
        print("Bot description sync skipped — polling continues.\n")

    try:
        # Slash (/) suggestions next to the sticker/emoji row need registered
        # commands. Prefer MenuButtonDefault so clients don't force the left
        # blue "Menu" chrome when they can avoid it.
        await set_my_commands(jobs_bot_commands())
        await set_chat_menu_button_default()
        print("Bot slash commands synced (/whatnext, /mybooks, /addbooks).\n")
    except Exception:
        logger.warning("Could not set bot commands / menu button", exc_info=True)
        print("Bot menu sync skipped — polling continues.\n")

    print("Loading embedding model…")
    warmup_embedding_model()
    if reranker_enabled():
        warmup_reranker()
    count = await store.count_books()
    print(f"TomeWhisperer ready — {count} books. Long-polling Telegram…")
    print("Press Ctrl+C to stop.\n")

    offset = 0
    while True:
        try:
            updates = await get_updates(offset=offset, timeout=30)
            for update in updates:
                offset = max(offset, int(update["update_id"]) + 1)
                await process_telegram_update(update)
        except asyncio.CancelledError:
            raise
        except httpx.HTTPStatusError as exc:
            if exc.response is not None and exc.response.status_code == 409:
                logger.error(
                    "Telegram 409 Conflict: another getUpdates client is active "
                    "(second poller or webhook). Stop the other client — "
                    "retrying in 5s."
                )
                await asyncio.sleep(5)
                continue
            logger.exception("Polling error; retrying in 5s")
            await asyncio.sleep(5)
        except Exception:
            logger.exception("Polling error; retrying in 5s")
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        # Acquire before model warmup so a second start fails fast.
        _lock_fh = acquire_polling_lock()
    except PollingAlreadyRunning as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        try:
            _lock_fh.close()
        except Exception:
            pass
