#!/usr/bin/env python3
"""
Run the bot via Telegram long polling (no ngrok / webhook required).

Use this when set_telegram_webhook.py fails or for simpler local testing.
Requires your Mac to reach https://api.telegram.org (see scripts/check_telegram.py).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv()

from app.embedder import warmup_embedding_model
from app.reranker import reranker_enabled, warmup_reranker
from app.store import Store
from app.telegram_client import delete_webhook, get_updates, set_my_description
from app.telegram_handlers import process_telegram_update
from app.onboarding import TELEGRAM_BOT_ABOUT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("telegram_polling")


async def main() -> None:
    store = Store()
    await store.init_schema()
    print("Loading embedding model…")
    warmup_embedding_model()
    if reranker_enabled():
        warmup_reranker()
    count = await store.count_books()
    print(f"TomeWhisperer ready — {count} books. Long-polling Telegram…")
    print("Press Ctrl+C to stop.\n")

    try:
        await delete_webhook()
        print("(Cleared any webhook — using getUpdates instead.)\n")
    except Exception:
        logger.warning("Could not clear webhook (will retry via polling loop)", exc_info=True)
        print("(Webhook clear failed — will keep retrying getUpdates.)\n")

    try:
        await set_my_description(TELEGRAM_BOT_ABOUT)
        print("(Updated Telegram bot description.)\n")
    except Exception:
        logger.warning("Could not set bot description", exc_info=True)
        print("(Bot description sync skipped — polling continues.)\n")

    offset = 0
    while True:
        try:
            updates = await get_updates(offset=offset, timeout=30)
            for update in updates:
                offset = max(offset, int(update["update_id"]) + 1)
                await process_telegram_update(update)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Polling error; retrying in 5s")
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
