"""Shared DB helpers for seed/import scripts."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402


def upsert(db: Session, model, key: dict, **fields):
    """Get-or-create by unique `key`; update `fields` when they differ. Idempotent."""
    obj = db.execute(select(model).filter_by(**key)).scalar_one_or_none()
    if obj is None:
        obj = model(**key, **fields)
        db.add(obj)
        db.flush()
    else:
        for k, v in fields.items():
            if v is not None and getattr(obj, k) != v:
                setattr(obj, k, v)
    return obj
