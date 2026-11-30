"""Engine / session setup from environment variables."""
from __future__ import annotations

import os
from typing import Iterator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

load_dotenv()


def _normalize(url: str) -> str:
    """Railway hands out mysql://...; SQLAlchemy needs the pymysql driver."""
    if url.startswith("mysql://"):
        url = "mysql+pymysql://" + url[len("mysql://"):]
    return url


DATABASE_URL = _normalize(os.getenv("DATABASE_URL", "mysql+pymysql://aot:aotpass@127.0.0.1:3306/aot_wiki"))
READONLY_DATABASE_URL = _normalize(os.getenv("READONLY_DATABASE_URL", ""))

if "charset=" not in DATABASE_URL:
    DATABASE_URL += ("&" if "?" in DATABASE_URL else "?") + "charset=utf8mb4"

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

_ro_engine = None


def get_readonly_engine():
    """Separate engine using the SELECT-only MySQL account (used by /api/ask)."""
    global _ro_engine
    if _ro_engine is None:
        url = READONLY_DATABASE_URL
        if not url:
            raise RuntimeError("READONLY_DATABASE_URL is not configured")
        if "charset=" not in url:
            url += ("&" if "?" in url else "?") + "charset=utf8mb4"
        _ro_engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800)
    return _ro_engine


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
