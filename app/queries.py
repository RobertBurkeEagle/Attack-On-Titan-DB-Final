"""Reporting queries: multi-join ORM query, view access, stored-procedure calls."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .db import engine


def character_roster(db: Session, org: str | None = None, species: str | None = None,
                     titan: str | None = None, q: str | None = None,
                     limit: int = 100, offset: int = 0):
    """Roster report: 7-table join.

    characters ⋈ character_organizations ⋈ organizations ⋈ ranks ⋈ species
               ⋈ titan_inheritances ⋈ nine_titans   (outer joins keep sparse rows)
    """
    stmt = (
        select(
            m.Character.id.label("character_id"),
            m.Character.name.label("character"),
            m.Species.name.label("species"),
            m.Organization.name.label("organization"),
            m.Rank.name.label("rank"),
            m.CharacterOrganization.is_current.label("is_current"),
            m.NineTitan.name.label("titan"),
        )
        .select_from(m.Character)
        .join(m.CharacterOrganization, m.CharacterOrganization.character_id == m.Character.id)
        .join(m.Organization, m.Organization.id == m.CharacterOrganization.organization_id)
        .outerjoin(m.Rank, m.Rank.id == m.CharacterOrganization.rank_id)
        .outerjoin(m.Species, m.Species.id == m.Character.species_id)
        .outerjoin(m.TitanInheritance, m.TitanInheritance.character_id == m.Character.id)
        .outerjoin(m.NineTitan, m.NineTitan.id == m.TitanInheritance.titan_id)
        .order_by(m.Organization.name, m.Character.name)
    )
    if org:
        stmt = stmt.where(m.Organization.name.like(f"%{org}%"))
    if species:
        stmt = stmt.where(m.Species.name.like(f"%{species}%"))
    if titan:
        stmt = stmt.where(m.NineTitan.name.like(f"%{titan}%"))
    if q:
        stmt = stmt.where(m.Character.name.like(f"%{q}%"))
    rows = db.execute(stmt.limit(limit).offset(offset)).mappings().all()
    return [dict(r) for r in rows]


def character_profiles(db: Session, q: str | None = None, status: str | None = None,
                       limit: int = 50, offset: int = 0):
    """Read the MySQL view through the ORM (read-only mapped class)."""
    stmt = select(m.CharacterProfile).order_by(m.CharacterProfile.name)
    if q:
        stmt = stmt.where(m.CharacterProfile.name.like(f"%{q}%"))
    if status:
        stmt = stmt.where(m.CharacterProfile.status == status)
    objs = db.scalars(stmt.limit(limit).offset(offset)).all()
    cols = [c.key for c in m.CharacterProfile.__table__.columns]
    return [{c: getattr(o, c) for c in cols} for o in objs]


def _call_proc(name: str, args: tuple) -> list[list[dict]]:
    """Call a stored procedure and return *every* result set.

    A MySQL CALL can return several result sets (plus a trailing OK packet), so we use the
    DBAPI cursor directly: fetch, then nextset() until exhausted. Going through
    session.execute(text("CALL ...")) would only surface the first set and leave the
    connection out of sync.
    """
    conn = engine.raw_connection()
    try:
        cur = conn.cursor()
        try:
            cur.callproc(name, args)
            sets = []
            while True:
                if cur.description:
                    cols = [d[0] for d in cur.description]
                    sets.append([dict(zip(cols, r)) for r in cur.fetchall()])
                if not cur.nextset():
                    break
        finally:
            cur.close()
        conn.commit()
        return sets
    finally:
        conn.close()


def titan_lineage(titan_name: str) -> list[dict]:
    sets = _call_proc("sp_titan_lineage", (titan_name,))
    return sets[0] if sets else []


def character_appearances(character_id: int) -> dict:
    sets = _call_proc("sp_character_appearances", (character_id,))
    return {"episodes": sets[0] if len(sets) > 0 else [], "chapters": sets[1] if len(sets) > 1 else []}
