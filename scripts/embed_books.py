#!/usr/bin/env python3
"""Re-generate embeddings for books already in the database."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.embedder import book_embed_text, get_embedding_model
from app.store import Store, embedding_to_blob


async def embed_all(batch_size: int = 100) -> None:
    store = Store()
    get_embedding_model()

    async with await store.connect() as conn:
        cur = await conn.execute(
            "SELECT id, title, author, genres, description FROM books ORDER BY id"
        )
        rows = await cur.fetchall()

    if not rows:
        raise SystemExit("No books in database. Run scripts/init_db.py first.")

    print(f"Re-embedding {len(rows)} books...")
    model = get_embedding_model()

    async with await store.connect() as conn:
        for start in range(0, len(rows), batch_size):
            batch = rows[start : start + batch_size]
            texts = [
                book_embed_text(r["title"], r["author"], r["genres"] or "", r["description"] or "")
                for r in batch
            ]
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            for row, vec in zip(batch, vectors):
                blob = embedding_to_blob(np.asarray(vec, dtype=np.float32))
                await conn.execute(
                    "UPDATE books SET embedding = ? WHERE id = ?",
                    (blob, row["id"]),
                )
            await conn.commit()
            print(f"  {min(start + batch_size, len(rows))}/{len(rows)}")

    print("Done.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate book embeddings")
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    asyncio.run(embed_all(args.batch_size))


if __name__ == "__main__":
    main()
