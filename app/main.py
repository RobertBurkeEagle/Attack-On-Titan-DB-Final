"""FastAPI application: JSON API under /api, Swagger at /docs, vanilla-JS GUI at /."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DBAPIError, IntegrityError

from .routers import ask, entities, reference

app = FastAPI(
    title="Attack on Titan Wiki Database API",
    description="CMSC 4323 final project. Data from the Attack on Titan Fandom wiki "
                "(CC BY-SA 3.0). Swagger UI is the API demo.",
    version="1.0.0",
)

for r in entities.routers:
    app.include_router(r)
app.include_router(reference.ref)
app.include_router(reference.reports)
app.include_router(ask.router)


def explain_integrity_error(exc: DBAPIError) -> str:
    """Turn MySQL constraint errors into messages a human can read in a toast."""
    args = getattr(exc.orig, "args", ())
    code = args[0] if args else None
    msg = str(args[1]) if len(args) > 1 else str(exc.orig)
    if code == 3819:  # CHECK constraint violated
        name = re.search(r"constraint '([^']+)'", msg)
        n = name.group(1) if name else "a CHECK constraint"
        hints = {
            "ck_characters_height_range": "height_cm must be between 50 and 10000",
            "ck_characters_birth_month_range": "birth_month must be 1-12",
            "ck_characters_birth_day_range": "birth_day must be 1-31",
            "ck_episodes_episode_number_positive": "episode_number must be greater than 0",
            "ck_chapters_chapter_number_positive": "chapter_number must be greater than 0",
            "ck_character_relationships_no_self_relationship": "a character cannot be related to itself",
            "ck_titan_inheritances_order_positive": "inheritance_order must be greater than 0",
        }
        return f"CHECK constraint violated ({n}): {hints.get(n, 'value out of allowed range')}."
    if code == 1062:  # duplicate entry
        dup = re.search(r"Duplicate entry '([^']*)' for key '([^']*)'", msg)
        if dup:
            return f"UNIQUE constraint violated: '{dup.group(1)}' already exists (key {dup.group(2).split('.')[-1]})."
        return "UNIQUE constraint violated: that value already exists."
    if code == 1452:
        return "Foreign key violated: a referenced row (species, organization, season, ...) does not exist."
    if code == 1048:
        return "A required field is missing (NOT NULL constraint)."
    if code == 1451:
        return "Cannot delete: other rows still reference this record."
    return f"Database constraint error: {msg}"


CONSTRAINT_CODES = {3819, 1062, 1452, 1451, 1048}


@app.exception_handler(DBAPIError)
async def db_error_handler(request: Request, exc: DBAPIError):
    """MySQL reports CHECK violations (3819) as OperationalError, UNIQUE/FK as IntegrityError."""
    args = getattr(exc.orig, "args", ())
    if isinstance(exc, IntegrityError) or (args and args[0] in CONSTRAINT_CODES):
        return JSONResponse(status_code=400, content={"detail": explain_integrity_error(exc)})
    return JSONResponse(status_code=500, content={"detail": "Database error. Please try again."})


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok"}


STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
