"""FastAPI app: Telegram webhook + CLI chat endpoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from pydantic import BaseModel

load_dotenv()

from app.embedder import warmup_embedding_model
from app.graph import run_agent
from app.reranker import reranker_enabled, warmup_reranker
from app.store import Store
from app.telegram_client import get_webhook_secret
from app.telegram_handlers import process_telegram_update

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = Store()
    await store.init_schema()
    count = await store.count_books()
    print("Loading embedding model (cached locally after first run)...")
    warmup_embedding_model()
    if reranker_enabled():
        warmup_reranker()
    print(f"TomeWhisperer ready — {count} books in database")
    yield


app = FastAPI(title="TomeWhisperer", version="0.1.0", lifespan=lifespan)


class ChatRequest(BaseModel):
    phone: str = "+10000000000"
    message: str


class ChatResponse(BaseModel):
    reply: str


@app.get("/health")
async def health():
    store = Store()
    return {"status": "ok", "books": await store.count_books()}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """CLI-friendly test endpoint."""
    reply = await run_agent(req.phone, req.message)
    return ChatResponse(reply=reply)


@app.post("/webhook")
async def telegram_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Telegram Bot API webhook.
    Responds immediately; agent runs in the background (Ollama can take 30s+).
    """
    secret = get_webhook_secret()
    if secret:
        header = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if header != secret:
            raise HTTPException(status_code=403, detail="Invalid webhook secret")

    try:
        update = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc

    if not isinstance(update, dict):
        raise HTTPException(status_code=400, detail="Expected JSON object")

    background_tasks.add_task(process_telegram_update, update)
    return {"ok": True}
