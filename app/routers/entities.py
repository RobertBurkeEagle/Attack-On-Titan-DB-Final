"""CRUD routers: characters, organizations, episodes, character_organizations.

Each entity gets: GET list (pagination + search), GET one, POST, PUT, DELETE.
List endpoints are explicit (different filters); single-item routes come from a small factory.
"""

import re
import unicodedata
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import crud, models as m, schemas as s
from ..db import get_db


def slugify(name: str) -> str:
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-") or "character"


def row_dict(obj) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns}


def add_item_routes(router: APIRouter, model, Create, Update, label: str,
                    pre_create=None) -> None:
    def one(db: Session, obj_id: int):
        obj = crud.get_or_none(db, model, obj_id)
        if obj is None:
            raise HTTPException(404, f"{label} {obj_id} not found")
        return obj

    @router.get("/{obj_id}", summary=f"Get one {label}")
    def get_item(obj_id: int, db: Session = Depends(get_db)):
        return row_dict(one(db, obj_id))

    @router.post("", status_code=201, summary=f"Create a {label}")
    def create_item(body: Create, db: Session = Depends(get_db)):  # type: ignore[valid-type]
        data = body.model_dump()
        if pre_create:
            data = pre_create(data)
        return row_dict(crud.create(db, model, data))

    @router.put("/{obj_id}", summary=f"Update a {label}")
    def update_item(obj_id: int, body: Update, db: Session = Depends(get_db)):  # type: ignore[valid-type]
        obj = one(db, obj_id)
        return row_dict(crud.update(db, obj, body.model_dump(exclude_unset=True)))

    @router.delete("/{obj_id}", status_code=204, summary=f"Delete a {label}")
    def delete_item(obj_id: int, db: Session = Depends(get_db)):
        crud.delete(db, one(db, obj_id))


def page(total, limit, offset, items):
    return {"total": total, "limit": limit, "offset": offset, "items": items}


# ------------------------------------------------------------------ characters
characters = APIRouter(prefix="/api/characters", tags=["characters"])


@characters.get("", summary="List/search characters (paginated)")
def list_characters(db: Session = Depends(get_db), limit: int = Query(25, ge=1, le=200),
                    offset: int = Query(0, ge=0), q: str | None = None,
                    status: str | None = None, species_id: int | None = None):
    total, rows = crud.paginate(db, crud.characters_stmt(q, status, species_id), limit, offset)
    items = [{**row_dict(c), "species_name": sp, "residence_names": rn} for c, sp, rn in rows]
    return page(total, limit, offset, items)


add_item_routes(characters, m.Character, s.CharacterCreate, s.CharacterUpdate, "character",
                lambda d: {**d, "slug": d.get("slug") or slugify(d["name"])})

# ------------------------------------------------------------------ organizations
organizations = APIRouter(prefix="/api/organizations", tags=["organizations"])


@organizations.get("", summary="List/search organizations (paginated)")
def list_organizations(db: Session = Depends(get_db), limit: int = Query(25, ge=1, le=200),
                       offset: int = Query(0, ge=0), q: str | None = None):
    total, rows = crud.paginate(db, crud.organizations_stmt(q), limit, offset)
    return page(total, limit, offset, [row_dict(r[0]) for r in rows])


add_item_routes(organizations, m.Organization, s.OrganizationCreate, s.OrganizationUpdate, "organization")

# ------------------------------------------------------------------ episodes
episodes = APIRouter(prefix="/api/episodes", tags=["episodes"])


@episodes.get("", summary="List/search episodes (paginated)")
def list_episodes(db: Session = Depends(get_db), limit: int = Query(25, ge=1, le=200),
                  offset: int = Query(0, ge=0), q: str | None = None, season_id: int | None = None):
    total, rows = crud.paginate(db, crud.episodes_stmt(q, season_id), limit, offset)
    return page(total, limit, offset, [{**row_dict(e), "season_number": sn} for e, sn in rows])


add_item_routes(episodes, m.Episode, s.EpisodeCreate, s.EpisodeUpdate, "episode")

# ------------------------------------------------------------------ memberships
memberships = APIRouter(prefix="/api/memberships", tags=["character_organizations"])


@memberships.get("", summary="List/search character memberships (paginated)")
def list_memberships(db: Session = Depends(get_db), limit: int = Query(25, ge=1, le=200),
                     offset: int = Query(0, ge=0), q: str | None = None,
                     character_id: int | None = None, organization_id: int | None = None):
    total, rows = crud.paginate(db, crud.memberships_stmt(q, character_id, organization_id), limit, offset)
    items = [{**row_dict(mb), "character_name": cn, "organization_name": on, "rank_name": rn}
             for mb, cn, on, rn in rows]
    return page(total, limit, offset, items)


add_item_routes(memberships, m.CharacterOrganization, s.MembershipCreate, s.MembershipUpdate, "membership")

routers = [characters, organizations, episodes, memberships]
