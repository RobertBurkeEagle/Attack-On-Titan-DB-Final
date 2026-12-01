"""Pydantic request/response models."""
from __future__ import annotations

import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel):
    total: int
    limit: int
    offset: int
    items: list


# ---- characters
class CharacterBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    slug: Optional[str] = Field(default=None, max_length=160)
    gender: Optional[Literal["Male", "Female"]] = None
    status: Literal["Alive", "Deceased", "Unknown"] = "Unknown"
    height_cm: Optional[int] = None  # range enforced by the DB CHECK constraint (demo!)
    weight_kg: Optional[int] = None
    titan_kills: Optional[int] = None
    birth_month: Optional[int] = None
    birth_day: Optional[int] = None
    species_id: Optional[int] = None
    birthplace_location_id: Optional[int] = None
    wiki_url: Optional[str] = None
    short_description: Optional[str] = Field(default=None, max_length=400)


class CharacterCreate(CharacterBase):
    pass


class CharacterUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    slug: Optional[str] = None
    gender: Optional[Literal["Male", "Female"]] = None
    status: Optional[Literal["Alive", "Deceased", "Unknown"]] = None
    height_cm: Optional[int] = None
    weight_kg: Optional[int] = None
    titan_kills: Optional[int] = None
    birth_year: Optional[int] = None
    birth_month: Optional[int] = None
    birth_day: Optional[int] = None
    species_id: Optional[int] = None
    birthplace_location_id: Optional[int] = None
    wiki_url: Optional[str] = None
    short_description: Optional[str] = None


class CharacterOut(ORM, CharacterBase):
    id: int
    species_name: Optional[str] = None


# ---- organizations
class OrganizationBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    parent_org_id: Optional[int] = None
    wiki_url: Optional[str] = None
    short_description: Optional[str] = Field(default=None, max_length=400)


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    parent_org_id: Optional[int] = None
    wiki_url: Optional[str] = None
    short_description: Optional[str] = None


class OrganizationOut(ORM, OrganizationBase):
    id: int


# ---- episodes
class EpisodeBase(BaseModel):
    season_id: int
    episode_number: int
    overall_number: Optional[int] = None
    title: str = Field(min_length=1, max_length=200)
    air_date: Optional[dt.date] = None
    wiki_url: Optional[str] = None


class EpisodeCreate(EpisodeBase):
    pass


class EpisodeUpdate(BaseModel):
    season_id: Optional[int] = None
    episode_number: Optional[int] = None
    overall_number: Optional[int] = None
    title: Optional[str] = None
    air_date: Optional[dt.date] = None
    wiki_url: Optional[str] = None


class EpisodeOut(ORM, EpisodeBase):
    id: int
    season_number: Optional[int] = None


# ---- memberships
class MembershipBase(BaseModel):
    character_id: int
    organization_id: int
    rank_id: Optional[int] = None
    is_current: bool = True
    notes: Optional[str] = Field(default=None, max_length=255)


class MembershipCreate(MembershipBase):
    pass


class MembershipUpdate(BaseModel):
    character_id: Optional[int] = None
    organization_id: Optional[int] = None
    rank_id: Optional[int] = None
    is_current: Optional[bool] = None
    notes: Optional[str] = None


class MembershipOut(ORM, MembershipBase):
    id: int
    character_name: Optional[str] = None
    organization_name: Optional[str] = None
    rank_name: Optional[str] = None


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
