"""Read-only endpoints for the remaining tables + report/view/procedure endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from .. import models as m, queries
from ..db import get_db
from .entities import row_dict

ref = APIRouter(prefix="/api", tags=["reference (read-only)"])

SIMPLE = {
    "species": m.Species, "ranks": m.Rank, "relationship-types": m.RelationshipType,
    "locations": m.Location, "titans": m.NineTitan, "seasons": m.Season, "volumes": m.Volume,
    "chapters": m.Chapter, "voice-actors": m.VoiceActor,
}


def _make(path: str, model):
    @ref.get(f"/{path}", summary=f"List {path.replace('-', ' ')}", name=f"list_{path}")
    def _list(db: Session = Depends(get_db), limit: int = Query(100, ge=1, le=500),
              offset: int = Query(0, ge=0), q: str | None = None):
        stmt = select(model)
        if q and hasattr(model, "name"):
            stmt = stmt.where(model.name.like(f"%{q}%"))
        total = db.scalar(select(func.count()).select_from(stmt.subquery()))
        order = getattr(model, "number", None) or getattr(model, "chapter_number", None) or model.id
        if model is m.Chapter:
            order = m.Chapter.chapter_number
        objs = db.scalars(stmt.order_by(order).limit(limit).offset(offset)).all()
        return {"total": total, "limit": limit, "offset": offset, "items": [row_dict(o) for o in objs]}


for _p, _m in SIMPLE.items():
    _make(_p, _m)


@ref.get("/characters/{character_id}/relationships", summary="Relationships of one character")
def relationships(character_id: int, db: Session = Depends(get_db)):
    o = aliased(m.Character)
    stmt = (select(m.Character.name.label("character"), m.RelationshipType.name.label("relationship"),
                   o.name.label("related_character"))
            .select_from(m.CharacterRelationship)
            .join(m.Character, m.Character.id == m.CharacterRelationship.character_id)
            .join(o, o.id == m.CharacterRelationship.related_character_id)
            .join(m.RelationshipType, m.RelationshipType.id == m.CharacterRelationship.relationship_type_id)
            .where(m.CharacterRelationship.character_id == character_id)
            .order_by(m.RelationshipType.name, o.name))
    return [dict(r) for r in db.execute(stmt).mappings()]


reports = APIRouter(prefix="/api", tags=["reports: join / view / stored procedures"])


@reports.get("/reports/character-roster", summary="JOIN: 7-table character roster")
def roster(db: Session = Depends(get_db), org: str | None = None, species: str | None = None,
           titan: str | None = None, q: str | None = None,
           limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    return queries.character_roster(db, org, species, titan, q, limit, offset)


@reports.get("/views/character-profiles", summary="VIEW: vw_character_profile via ORM")
def profiles(db: Session = Depends(get_db), q: str | None = None, status: str | None = None,
             limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    return queries.character_profiles(db, q, status, limit, offset)


@reports.get("/procs/titan-lineage/{titan_name}", summary="STORED PROCEDURE: sp_titan_lineage")
def titan_lineage(titan_name: str):
    rows = queries.titan_lineage(titan_name)
    if not rows:
        raise HTTPException(404, f"No inheritors found for '{titan_name}'. Try e.g. 'Attack Titan'.")
    return rows


@reports.get("/procs/character-appearances/{character_id}", summary="STORED PROCEDURE: sp_character_appearances")
def character_appearances(character_id: int):
    return queries.character_appearances(character_id)


@reports.get("/stats", summary="Row counts per table")
def stats(db: Session = Depends(get_db)):
    out = {t: db.scalar(select(func.count()).select_from(m.Base.metadata.tables[t]))
           for t in sorted(m.Base.metadata.tables)}
    return {"tables": out, "total_rows": sum(out.values())}
