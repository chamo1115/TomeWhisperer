"""Guards against double Telegram replies from competing pollers."""

from __future__ import annotations

import pytest

from app.telegram_polling_lock import PollingAlreadyRunning, acquire_polling_lock


def test_polling_lock_blocks_second_acquirer(tmp_path):
    lock_path = tmp_path / "telegram_polling.lock"
    first = acquire_polling_lock(lock_path)
    try:
        with pytest.raises(PollingAlreadyRunning) as exc:
            acquire_polling_lock(lock_path)
        assert str(exc.value.lock_path) == str(lock_path)
        assert exc.value.holder_pid is not None
    finally:
        first.close()

    # After release, another process can take the lock.
    second = acquire_polling_lock(lock_path)
    second.close()


@pytest.mark.asyncio
async def test_claim_telegram_update_is_once_only(test_store):
    assert await test_store.claim_telegram_update(42) is True
    assert await test_store.claim_telegram_update(42) is False
    assert await test_store.claim_telegram_update(43) is True
