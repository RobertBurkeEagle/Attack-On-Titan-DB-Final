"""POST /api/ask : LLM natural-language questions answered from our database."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request

from .. import llm, schemas

router = APIRouter(prefix="/api", tags=["ask the wiki (LLM)"])

LIMIT, WINDOW = 10, 60.0  # 10 requests / minute / IP
_hits: dict[str, deque] = defaultdict(deque)


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")


def rate_limit(ip: str) -> None:
    now, q = time.monotonic(), _hits[ip]
    while q and now - q[0] > WINDOW:
        q.popleft()
    if len(q) >= LIMIT:
        raise HTTPException(429, f"Rate limit: {LIMIT} questions per minute. Try again in a few seconds.",
                            headers={"Retry-After": str(int(WINDOW - (now - q[0])) + 1)})
    q.append(now)


@router.post("/ask", summary="Ask a natural-language question (answered only from the DB)")
def ask(body: schemas.AskRequest, request: Request):
    rate_limit(client_ip(request))
    try:
        return llm.ask(body.question)
    except llm.AskError as e:
        raise HTTPException(e.status, {"message": e.message, "sql": e.sql})
