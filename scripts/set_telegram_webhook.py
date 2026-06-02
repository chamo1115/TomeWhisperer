#!/usr/bin/env python3
"""Register Telegram webhook URL (requires public HTTPS)."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv()

from app.telegram_client import get_webhook_secret, get_webhook_info, set_webhook


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Set Telegram bot webhook (URL must end with /webhook)"
    )
    parser.add_argument(
        "url",
        help="Public HTTPS base, e.g. https://abc123.ngrok-free.app/webhook",
    )
    args = parser.parse_args()
    url = args.url.rstrip("/")
    if not url.endswith("/webhook"):
        url = f"{url}/webhook"

    secret = get_webhook_secret()
    if not secret:
        print(
            "Warning: TELEGRAM_WEBHOOK_SECRET is empty — "
            "set one in .env for production.",
            file=sys.stderr,
        )

    try:
        result = await set_webhook(url, secret_token=secret or None)
        print("setWebhook:", result)
        info = await get_webhook_info()
        print("getWebhookInfo:", info)
    except Exception as exc:
        print(f"\nFailed to reach Telegram API: {exc}", file=sys.stderr)
        print(
            "\nYour Mac cannot connect to api.telegram.org (timeout or proxy).\n"
            "Run:  python scripts/check_telegram.py\n"
            "Or use polling instead (no ngrok):  python scripts/run_telegram_polling.py\n",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
