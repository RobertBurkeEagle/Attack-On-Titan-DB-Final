"""CRUD operations through the ORM (generic helpers + per-entity search)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as m
from .models import Base


def paginate(db: Session, stmt, limit: int, offset: int):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(limit).offset(offset)).all()
    return total, rows


def get_or_none(db: Session, model: type[Base], obj_id: int):
    return db.get(model, obj_id)


def create(db: Session, model: type[Base], data: dict[str, Any]):
    obj = model(**data)
    db.add(obj)
    db.commit()  # IntegrityError (CHECK/UNIQUE/FK) propagates to the API layer
    db.refresh(obj)
    return obj


def update(db: Session, obj: Base, data: dict[str, Any]):
    for k, v in data.items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


def delete(db: Session, obj: Base) -> None:
    db.delete(obj)
    db.commit()


# ---- list/search statements ---------------------------------------------------
def characters_stmt(q: str | None, status: str | None, species_id: int | None):
    residences = (select(func.group_concat(m.Location.name))
                  .select_from(m.CharacterResidence)
                  .join(m.Location, m.Location.id == m.CharacterResidence.location_id)
                  .where(m.CharacterResidence.character_id == m.Character.id)
                  .correlate(m.Character)
                  .scalar_subquery())
    s = (select(m.Character, m.Species.name.label("species_name"), residences.label("residence_names"))
         .outerjoin(m.Species, m.Species.id == m.Character.species_id)
         .order_by(m.Character.name))
    if q:
        s = s.where(m.Character.name.like(f"%{q}%"))
    if status:
        s = s.where(m.Character.status == status)
    if species_id:
        s = s.where(m.Character.species_id == species_id)
    return s


def organizations_stmt(q: str | None):
    s = select(m.Organization).order_by(m.Organization.name)
    return s.where(m.Organization.name.like(f"%{q}%")) if q else s


def episodes_stmt(q: str | None, season_id: int | None):
    s = (select(m.Episode, m.Season.number.label("season_number"))
         .join(m.Season, m.Season.id == m.Episode.season_id)
         .order_by(m.Season.number, m.Episode.episode_number))
    if q:
        s = s.where(m.Episode.title.like(f"%{q}%"))
    if season_id:
        s = s.where(m.Episode.season_id == season_id)
    return s


def memberships_stmt(q: str | None, character_id: int | None, organization_id: int | None):
    s = (select(m.CharacterOrganization,
                m.Character.name.label("character_name"),
                m.Organization.name.label("organization_name"),
                m.Rank.name.label("rank_name"))
         .join(m.Character, m.Character.id == m.CharacterOrganization.character_id)
         .join(m.Organization, m.Organization.id == m.CharacterOrganization.organization_id)
         .outerjoin(m.Rank, m.Rank.id == m.CharacterOrganization.rank_id)
         .order_by(m.Character.name, m.Organization.name))
    if q:
        s = s.where(m.Character.name.like(f"%{q}%") | m.Organization.name.like(f"%{q}%"))
    if character_id:
        s = s.where(m.CharacterOrganization.character_id == character_id)
    if organization_id:
        s = s.where(m.CharacterOrganization.organization_id == organization_id)
    return s
