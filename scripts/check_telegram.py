#!/usr/bin/env python3
"""Diagnose connectivity to Telegram Bot API from this machine."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv()


def _proxy_env() -> dict[str, str]:
    keys = (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "http_proxy",
        "https_proxy",
        "ALL_PROXY",
        "all_proxy",
    )
    return {k: os.environ[k] for k in keys if os.environ.get(k)}


async def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    print("=== Telegram connectivity check ===\n")
    if not token:
        print("FAIL: TELEGRAM_BOT_TOKEN missing from .env")
        sys.exit(1)
    print(f"Token present: yes ({len(token)} chars, ends with …{token[-6:]})")

    proxies = _proxy_env()
    if proxies:
        print("\nProxy environment variables (can break Telegram):")
        for k, v in proxies.items():
            print(f"  {k}={v}")
    else:
        print("\nNo HTTP_PROXY/HTTPS_PROXY env vars detected.")

    print("\nCalling api.telegram.org/getMe (60s timeout)…")
    try:
        from app.telegram_client import get_me

        data = await get_me()
        if data.get("ok"):
            bot = data.get("result", {})
            print(f"OK: connected. Bot @{bot.get('username')} ({bot.get('first_name')})")
            sys.exit(0)
        print(f"FAIL: API returned: {data}")
        sys.exit(1)
    except Exception as exc:
        print(f"FAIL: cannot reach Telegram API: {exc}")
        print(
            "\nThis is a network issue on your Mac, not ngrok or TomeWhisperer.\n"
            "Try:\n"
            "  1. Open in a browser: https://api.telegram.org/bot<TOKEN>/getMe\n"
            "  2. Phone hotspot instead of Wi‑Fi\n"
            "  3. VPN (or turn OFF VPN if it blocks Telegram)\n"
            "  4. Use: python scripts/run_telegram_polling.py (after connectivity works)\n"
            "  5. Until fixed, use: python scripts/chat_cli.py\n"
        )
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
