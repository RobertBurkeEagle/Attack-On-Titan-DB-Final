"""SQLAlchemy 2.x ORM models for the Attack on Titan wiki database (3NF).

Constraints required by the course are declared here AND end up in the
Alembic migration (generated from this metadata):
  CHECK  : episodes.episode_number > 0, characters.height_cm range,
           character_relationships.character_id <> related_character_id (+ more)
  UNIQUE : characters.slug, (season_id, episode_number), (titan_id, inheritance_order)
  INDEX  : idx_characters_name, idx_episode_air_date, reverse-order junction indexes
The read-only view `vw_character_profile` lives in a *separate* declarative base
so Alembic autogenerate does not try to create it as a table.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    CheckConstraint, Date, Enum, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
    Boolean, MetaData,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class ViewBase(DeclarativeBase):
    """Separate metadata: views are created by migration SQL, not create_all."""


# --------------------------------------------------------------------------- lookups
class Species(Base):
    __tablename__ = "species"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    wiki_url: Mapped[str | None] = mapped_column(String(300))


class Rank(Base):
    __tablename__ = "ranks"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class RelationshipType(Base):
    __tablename__ = "relationship_types"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)


# --------------------------------------------------------------------------- places
class Location(Base):
    __tablename__ = "locations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    location_type: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str | None] = mapped_column(String(40))
    parent_location_id: Mapped[int | None] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"))
    wiki_url: Mapped[str | None] = mapped_column(String(300))

    parent: Mapped["Location | None"] = relationship(remote_side="Location.id")


# --------------------------------------------------------------------------- people
class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (
        CheckConstraint("height_cm IS NULL OR height_cm BETWEEN 50 AND 10000", name="height_range"),
        CheckConstraint("birth_month IS NULL OR birth_month BETWEEN 1 AND 12", name="birth_month_range"),
        CheckConstraint("birth_day IS NULL OR birth_day BETWEEN 1 AND 31", name="birth_day_range"),
        CheckConstraint("titan_kills IS NULL OR titan_kills >= 0", name="titan_kills_range"),
        CheckConstraint("weight_kg IS NULL OR weight_kg > 0", name="weight_range"),
        Index("idx_characters_name", "name"),
        Index("idx_characters_species", "species_id"),
        Index("idx_characters_birthplace", "birthplace_location_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))  # searched via idx_characters_name; identity is the UNIQUE slug
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    gender: Mapped[str | None] = mapped_column(Enum("Male", "Female", name="gender_enum"))
    status: Mapped[str] = mapped_column(Enum("Alive", "Deceased", "Unknown", name="status_enum"), default="Unknown")
    height_cm: Mapped[int | None] = mapped_column(Integer)
    weight_kg: Mapped[int | None] = mapped_column(Integer)
    titan_kills: Mapped[int | None] = mapped_column(Integer)
    birth_month: Mapped[int | None] = mapped_column(Integer)
    birth_day: Mapped[int | None] = mapped_column(Integer)
    birthplace_location_id: Mapped[int | None] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"))
    species_id: Mapped[int | None] = mapped_column(ForeignKey("species.id", ondelete="SET NULL"))
    wiki_url: Mapped[str | None] = mapped_column(String(300))
    short_description: Mapped[str | None] = mapped_column(String(400))

    species: Mapped[Species | None] = relationship()
    birthplace: Mapped[Location | None] = relationship()
    memberships: Mapped[list["CharacterOrganization"]] = relationship(
        back_populates="character", cascade="all, delete-orphan", passive_deletes=True)

class CharacterResidence(Base):
    __tablename__ = "character_residences"
    __table_args__ = (
        Index("idx_cr_location_character", "location_id", "character_id"),)
    character_id: Mapped[int] = mapped_column(
        ForeignKey("characters.id", ondelete="CASCADE"),
        primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"),
        primary_key=True )

class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = (Index("idx_organizations_parent", "parent_org_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    parent_org_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id", ondelete="SET NULL"))
    wiki_url: Mapped[str | None] = mapped_column(String(300))
    short_description: Mapped[str | None] = mapped_column(String(400))

    parent: Mapped["Organization | None"] = relationship(remote_side="Organization.id")
    memberships: Mapped[list["CharacterOrganization"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan", passive_deletes=True)


class CharacterOrganization(Base):
    __tablename__ = "character_organizations"
    __table_args__ = (
        UniqueConstraint("character_id", "organization_id", "is_current", name="char_org_current"),
        # reverse-FK-order composite index: "who belongs to this organization?"
        Index("idx_char_org_org_char", "organization_id", "character_id"),
        Index("idx_char_org_rank", "rank_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"))
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    rank_id: Mapped[int | None] = mapped_column(ForeignKey("ranks.id", ondelete="SET NULL"))
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(String(255))

    character: Mapped[Character] = relationship(back_populates="memberships")
    organization: Mapped[Organization] = relationship(back_populates="memberships")
    rank: Mapped[Rank | None] = relationship()


# --------------------------------------------------------------------------- titans
class NineTitan(Base):
    __tablename__ = "nine_titans"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    abilities: Mapped[str | None] = mapped_column(String(300))
    height_cm: Mapped[int | None] = mapped_column(Integer)
    wiki_url: Mapped[str | None] = mapped_column(String(300))


class TitanInheritance(Base):
    __tablename__ = "titan_inheritances"
    __table_args__ = (
        UniqueConstraint("titan_id", "inheritance_order", name="titan_order"),
        CheckConstraint("inheritance_order > 0", name="order_positive"),
        Index("idx_titan_inh_character", "character_id", "titan_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    titan_id: Mapped[int] = mapped_column(ForeignKey("nine_titans.id", ondelete="CASCADE"))
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"))
    inheritance_order: Mapped[int] = mapped_column(Integer)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)

    titan: Mapped[NineTitan] = relationship()
    character: Mapped[Character] = relationship()


# --------------------------------------------------------------------------- media
class Season(Base):
    __tablename__ = "seasons"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(Integer, unique=True)
    title: Mapped[str] = mapped_column(String(100))
    year: Mapped[int | None] = mapped_column(Integer)


class Episode(Base):
    __tablename__ = "episodes"
    __table_args__ = (
        UniqueConstraint("season_id", "episode_number", name="season_episode"),
        CheckConstraint("episode_number > 0", name="episode_number_positive"),
        Index("idx_episode_air_date", "air_date"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="RESTRICT"))
    episode_number: Mapped[int] = mapped_column(Integer)
    overall_number: Mapped[int | None] = mapped_column(Integer, unique=True)
    title: Mapped[str] = mapped_column(String(200))
    air_date: Mapped[dt.date | None] = mapped_column(Date)
    wiki_url: Mapped[str | None] = mapped_column(String(300))

    season: Mapped[Season] = relationship()


class Volume(Base):
    __tablename__ = "volumes"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(Integer, unique=True)
    first_chapter_date: Mapped[dt.date | None] = mapped_column(Date)


class Chapter(Base):
    __tablename__ = "chapters"
    __table_args__ = (
        CheckConstraint("chapter_number > 0", name="chapter_number_positive"),
        Index("idx_chapters_volume", "volume_id", "number_in_volume"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    volume_id: Mapped[int] = mapped_column(ForeignKey("volumes.id", ondelete="RESTRICT"))
    chapter_number: Mapped[int] = mapped_column(Integer, unique=True)
    number_in_volume: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    release_date: Mapped[dt.date | None] = mapped_column(Date)
    wiki_url: Mapped[str | None] = mapped_column(String(300))

    volume: Mapped[Volume] = relationship()


class CharacterEpisodeAppearance(Base):
    __tablename__ = "character_episode_appearances"
    __table_args__ = (Index("idx_cea_episode_character", "episode_id", "character_id"),)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True)
    episode_id: Mapped[int] = mapped_column(ForeignKey("episodes.id", ondelete="CASCADE"), primary_key=True)


class CharacterChapterAppearance(Base):
    __tablename__ = "character_chapter_appearances"
    __table_args__ = (Index("idx_cca_chapter_character", "chapter_id", "character_id"),)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"), primary_key=True)


# --------------------------------------------------------------------------- voice actors
class VoiceActor(Base):
    __tablename__ = "voice_actors"
    __table_args__ = (UniqueConstraint("name", "language", name="name_language"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(Enum("Japanese", "English", name="va_language_enum"))


class CharacterVoiceActor(Base):
    __tablename__ = "character_voice_actors"
    __table_args__ = (Index("idx_cva_voice_actor_character", "voice_actor_id", "character_id"),)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"), primary_key=True)
    voice_actor_id: Mapped[int] = mapped_column(ForeignKey("voice_actors.id", ondelete="CASCADE"), primary_key=True)


# --------------------------------------------------------------------------- relationships
class CharacterRelationship(Base):
    __tablename__ = "character_relationships"
    __table_args__ = (
        CheckConstraint("character_id <> related_character_id", name="no_self_relationship"),
        UniqueConstraint("character_id", "related_character_id", "relationship_type_id", name="char_rel_type"),
        Index("idx_char_rel_related", "related_character_id", "character_id"),
        Index("idx_char_rel_type", "relationship_type_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"))
    related_character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"))
    relationship_type_id: Mapped[int] = mapped_column(ForeignKey("relationship_types.id", ondelete="RESTRICT"))


# --------------------------------------------------------------------------- view (read-only)
class CharacterProfile(ViewBase):
    """Maps the MySQL view vw_character_profile (created in migration 0002)."""
    __tablename__ = "vw_character_profile"
    character_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(160))
    gender: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str | None] = mapped_column(String(10))
    species: Mapped[str | None] = mapped_column(String(100))
    birthplace: Mapped[str | None] = mapped_column(String(150))
    primary_organization: Mapped[str | None] = mapped_column(String(150))
    primary_rank: Mapped[str | None] = mapped_column(String(120))
    titans_held: Mapped[str | None] = mapped_column(String(300))
    episode_appearances: Mapped[int] = mapped_column(Integer)
    chapter_appearances: Mapped[int] = mapped_column(Integer)
