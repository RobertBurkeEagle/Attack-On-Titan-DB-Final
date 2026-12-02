#!/usr/bin/env python3
"""Import the cached Attack on Titan wiki data (data/raw/) into the database via the ORM.

Offline and idempotent: safe to re-run, never touches the network. Every row traces to a
wiki page (wiki_url / title). Skipped or unparseable records go to data/import_report.json.
Run scripts/seed_lookup.py first.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select

from common import upsert
import wikiparse as wp
from seed_lookup import clean_rank, clean_species, relationship_type
from app.db import SessionLocal
from app.models import (
    Chapter, Character, CharacterChapterAppearance, CharacterEpisodeAppearance,
    CharacterOrganization, CharacterRelationship, CharacterResidence, CharacterVoiceActor, Episode, Location,
    NineTitan, Organization, Rank, RelationshipType, Season, Species, TitanInheritance,
    VoiceActor, Volume,
)

REPORT = {"skipped": defaultdict(list), "counts": {}}
NINE = {"Attack Titan", "Armored Titan", "Beast Titan", "Cart Titan", "Colossus Titan",
        "Female Titan", "Founding Titan", "Jaw Titan", "War Hammer Titan"}


def skip(kind: str, what: str, why: str) -> None:
    REPORT["skipped"][kind].append({"record": what, "reason": why})


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip()).lower()


class Importer:
    def __init__(self, db):
        self.db = db
        self.char_pages = wp.load_pages("characters")
        self.canon: dict[str, str] = {}      # any known page title -> canonical character name
        self.chars: dict[str, Character] = {}  # canonical name (lower) -> ORM object
        self.orgs: dict[str, Organization] = {}
        self.locs: dict[str, Location] = {}

    # ---------------------------------------------------------------- locations / orgs
    def location(self, title: str, **fields) -> Location:
        title = title.split("#")[0].strip()
        key = norm(title)
        if key in self.locs:
            loc = self.locs[key]
            for k, v in fields.items():
                if v is not None and getattr(loc, k) != v:
                    setattr(loc, k, v)
            return loc
        loc = upsert(self.db, Location, {"name": title}, wiki_url=wp.wiki_url(title), **fields)
        self.locs[key] = loc
        return loc

    def org(self, title: str, **fields) -> Organization:
        title = title.split("#")[0].strip()
        key = norm(title)
        if key in self.orgs:
            o = self.orgs[key]
            for k, v in fields.items():
                if v is not None and getattr(o, k) != v:
                    setattr(o, k, v)
            return o
        o = upsert(self.db, Organization, {"name": title}, wiki_url=wp.wiki_url(title), **fields)
        self.orgs[key] = o
        return o

    def import_locations(self):
        for title, p in wp.load_pages("locations").items():
            box = wp.infobox(p["wikitext"], "infobox location")
            if box is None:
                skip("locations", title, "no Infobox location")
                continue
            kind = "District" if re.search(r"district", title, re.I) else (
                "Wall" if title.lower().startswith("wall") else "Location")
            status = wp.first_item(wp.param(box, "Status")) or None
            loc = self.location(title, location_type=kind, status=status)
            terr = wp.entity_lines(wp.param(box, "Territory"))
            if terr and norm(terr[0][1]) != norm(title):
                loc.parent_location_id = self.location(terr[0][1]).id
        self.db.flush()

    def import_orgs(self):
        for title, p in wp.load_pages("organizations").items():
            box = wp.infobox(p["wikitext"], "infobox organization")
            if box is None:
                skip("organizations", title, "no Infobox organization (probably a character/event page)")
                continue
            desc = re.search(r"\{\{Meta description\|(.+?)\}\}", p["wikitext"], re.S)
            o = self.org(title, short_description=wp.one_sentence(desc.group(1)) if desc else None)
            aff = wp.entity_lines(wp.param(box, "Affiliation"))
            if aff and norm(aff[0][1]) != norm(title):
                o.parent_org_id = self.org(aff[0][1]).id
        self.db.flush()

    # ---------------------------------------------------------------- characters
    def build_canon(self):
        for title, p in self.char_pages.items():
            box = wp.infobox(p["wikitext"], "infobox character")
            if box is None:
                skip("characters", title, "no Infobox character (not a character page)")
                continue
            self.canon[title] = title
            for r in p.get("redirected_from") or []:
                self.canon.setdefault(r, title)
            for t in wp.mw.parse(p["wikitext"]).filter_templates():
                if str(t.name).strip().lower() == "media icons" and t.has("A"):
                    self.canon.setdefault(str(t.get("A").value).strip(), title)
        self.canon_l = {norm(k): v for k, v in self.canon.items()}

    def resolve(self, title: str) -> Character | None:
        name = self.canon_l.get(norm(title.split("#")[0]))
        return self.chars.get(norm(name)) if name else None

    def import_characters(self):
        species_by = {norm(s.name): s for s in self.db.scalars(select(Species))}
        rank_by = {norm(r.name): r for r in self.db.scalars(select(Rank))}
        for title, p in self.char_pages.items():
            if title not in self.canon:
                continue
            box = wp.infobox(p["wikitext"], "infobox character")
            wt = p["wikitext"]
            sp = species_by.get(norm(clean_species(wp.param(box, "Species"))))
            gender = wp.first_item(wp.param(box, "Gender"))
            status = wp.first_item(wp.param(box, "Status"))
            month, day = wp.parse_birthday(wp.param(box, "Birthday"))
            weight = wp.parse_weight_kg(wp.param(box, "Weight"))
            titan_kills = wp.parse_titan_kills(wp.param(box, "Titan kills"))
            height = wp.parse_height_cm(wp.param(box, "Height"))
            if height is not None and not 50 <= height <= 10000:
                skip("characters.height", title, f"height {height} cm outside CHECK range")
                height = None
            if weight is not None and not 0 < weight <= 1000:
                skip("characters.weight", title, f"weight {weight} kg outside CHECK range")
                weight = None
            bp = wp.entity_lines(wp.param(box, "Birthplace"))
            desc = re.search(r"\{\{Meta description\|(.+?)\}\}", wt, re.S)
            ch = upsert(
                self.db, Character, {"name": title},
                slug=wp.slugify(title),
                gender=gender if gender in ("Male", "Female") else None,
                status=status if status in ("Alive", "Deceased", "Unknown") else "Unknown",
                height_cm=height, weight_kg=weight, titan_kills=titan_kills,
                birth_month=month, birth_day=day,
                species_id=sp.id if sp else None,
                birthplace_location_id=self.location(bp[0][1]).id if bp else None,
                wiki_url=wp.wiki_url(title),
                short_description=wp.one_sentence(desc.group(1)) if desc else None,
            )
            self.chars[norm(title)] = ch
        self.db.flush()
        residence_existing = {(r.character_id, r.location_id)
                              for r in self.db.scalars(select(CharacterResidence))}  
        # residences + affiliations + ranks
        residence_existing = {(r.character_id, r.location_id)
                              for r in self.db.scalars(select(CharacterResidence))}
        existing = {(m.character_id, m.organization_id, m.is_current)
                    for m in self.db.scalars(select(CharacterOrganization))}
        for title, p in self.char_pages.items():
            if title not in self.canon:
                continue
            ch = self.chars[norm(title)]
            box = wp.infobox(p["wikitext"], "infobox character")

            for _, tgt, _ in wp.entity_lines(wp.param(box, "Residence")):
                loc = self.location(tgt)
                key = (ch.id, loc.id)
                if key in residence_existing:
                    continue
                residence_existing.add(key)
                self.db.add(CharacterResidence(character_id=ch.id, location_id=loc.id))

            
            for aff_key, rank_key, current in (("Affiliation", "Rank", True), ("F. Affiliation", "F. Rank", False)):
                entries = wp.entity_lines(wp.param(box, aff_key))
                ranks = clean_rank(wp.param(box, rank_key))
                stack: dict[int, Organization] = {}
                for i, (depth, org_title, _) in enumerate(entries):
                    org = self.org(org_title)
                    stack[depth] = org
                    parent = stack.get(depth - 1)
                    if parent is not None and org.parent_org_id is None and parent.id != org.id:
                        org.parent_org_id = parent.id
                    for d in [k for k in stack if k > depth]:
                        del stack[d]
                    key = (ch.id, org.id, current)
                    if key in existing:
                        continue
                    existing.add(key)
                    rank = rank_by.get(norm(ranks[0])) if (i == 0 and ranks) else None
                    self.db.add(CharacterOrganization(
                        character_id=ch.id, organization_id=org.id, is_current=current,
                        rank_id=rank.id if rank else None))
        self.db.flush()

    def import_relationships(self):
        types = {norm(t.name): t for t in self.db.scalars(select(RelationshipType))}
        existing = {(r.character_id, r.related_character_id, r.relationship_type_id)
                    for r in self.db.scalars(select(CharacterRelationship))}
        n = 0
        for title, p in self.char_pages.items():
            if title not in self.canon:
                continue
            ch = self.chars[norm(title)]
            box = wp.infobox(p["wikitext"], "infobox character")
            for depth, tgt, rest in wp.entity_lines(wp.param(box, "Relatives")):
                other = self.resolve(tgt)
                if other is None:
                    skip("relationships", f"{title} -> {tgt}", "target is not an imported character")
                    continue
                if other.id == ch.id:
                    continue
                rt = relationship_type(rest)
                typ = types.get(norm(rt))
                if typ is None:
                    typ = upsert(self.db, RelationshipType, {"name": rt})
                    types[norm(rt)] = typ
                key = (ch.id, other.id, typ.id)
                if key in existing:
                    continue
                existing.add(key)
                self.db.add(CharacterRelationship(
                    character_id=ch.id, related_character_id=other.id, relationship_type_id=typ.id))
                n += 1
        self.db.flush()

    # ---------------------------------------------------------------- titans
    def import_titans(self):
        for title, p in wp.load_pages("titans").items():
            box = wp.infobox(p["wikitext"], "infobox titan power")
            if box is None or title not in NINE:
                skip("titans", title, "not one of the Nine Titans pages")
                continue
            abil = wp.strip_markup(wp.param(box, "Abilities")).replace("\n", "; ")[:300] or None
            titan = upsert(self.db, NineTitan, {"name": title}, abilities=abil,
                           height_cm=wp.parse_height_cm(wp.param(box, "Height")),
                           wiki_url=wp.wiki_url(title))
            cur = [t for _, t, _ in wp.entity_lines(wp.param(box, "Current inheritor(s)"))]
            former = [t for _, t, _ in wp.entity_lines(wp.param(box, "Former inheritor(s)"))]
            # the wiki lists most recent first; store chronological order (1 = first holder)
            chrono = [(t, False) for t in reversed(former)] + [(t, True) for t in reversed(cur)]
            existing = {(i.titan_id, i.character_id) for i in
                        self.db.scalars(select(TitanInheritance).filter_by(titan_id=titan.id))}
            order = 0
            for tgt, is_cur in chrono:
                ch = self.resolve(tgt)
                if ch is None:
                    skip("titan_inheritances", f"{title}: {tgt}", "inheritor is not an imported character")
                    continue
                order += 1
                if (titan.id, ch.id) in existing:
                    continue
                self.db.add(TitanInheritance(titan_id=titan.id, character_id=ch.id,
                                             inheritance_order=order, is_current=is_cur))
        self.db.flush()

    # ---------------------------------------------------------------- episodes / chapters
    def import_episodes(self):
        seasons = {s.number: s for s in self.db.scalars(select(Season))}
        pages = wp.load_pages("episodes")
        self.ep_by_title: dict[str, Episode] = {}
        va_cache: dict[tuple[str, str], VoiceActor] = {}
        cva_existing = {(c.character_id, c.voice_actor_id) for c in self.db.scalars(select(CharacterVoiceActor))}
        cea_existing = {(a.character_id, a.episode_id) for a in self.db.scalars(select(CharacterEpisodeAppearance))}
        for title, p in pages.items():
            box = wp.infobox(p["wikitext"], "infobox episode")
            if box is None:
                skip("episodes", title, "no Infobox episode (OVA/special/other)")
                continue
            sn, num = wp.parse_int(wp.param(box, "Season")), wp.parse_int(wp.param(box, "Number (in season)"))
            if sn not in seasons or not num:
                skip("episodes", title, f"unparseable season/number ({wp.param(box, 'Season')!r}/{wp.param(box, 'Number (in season)')!r})")
                continue
            overall = wp.parse_int(wp.param(box, "Number (overall)"))
            clash = overall is not None and self.db.scalar(
                select(Episode.id).where(Episode.overall_number == overall,
                                         ~((Episode.season_id == seasons[sn].id) & (Episode.episode_number == num))))
            ep_title = re.sub(r"\s*\(Episode\)$", "", title)
            ep = upsert(self.db, Episode, {"season_id": seasons[sn].id, "episode_number": num},
                        overall_number=None if clash else overall, title=ep_title,
                        air_date=wp.parse_date(wp.param(box, "Air date (JA)")), wiki_url=wp.wiki_url(title))
            self.ep_by_title[title] = ep
            # appearances
            sec = wp.section(p["wikitext"], "Characters in order of appearance")
            seen = set()
            for tgt in wp.link_targets(sec):
                ch = self.resolve(tgt)
                if ch and ch.id not in seen:
                    seen.add(ch.id)
                    if (ch.id, ep.id) not in cea_existing:
                        cea_existing.add((ch.id, ep.id))
                        self.db.add(CharacterEpisodeAppearance(character_id=ch.id, episode_id=ep.id))
                elif not ch:
                    skip("episode_appearances", f"{title}: {tgt}", "link is not an imported character")
            # voice actors
            cast = wp.section(p["wikitext"], "Cast")
            for lang in ("Japanese", "English"):
                for line in wp.subsection(cast, lang).splitlines():
                    if not re.match(r"\*[^*]", line) or " as " not in line:
                        continue
                    who, _, role = line[1:].partition(" as ")
                    name = wp.strip_markup(who).strip()
                    if not name or len(name) > 120:
                        continue
                    ch = next((c for c in (self.resolve(t) for t in wp.link_targets(role)) if c), None)
                    if ch is None:
                        continue
                    key = (norm(name), lang)
                    if key not in va_cache:
                        va_cache[key] = upsert(self.db, VoiceActor, {"name": name, "language": lang})
                    va = va_cache[key]
                    if (ch.id, va.id) not in cva_existing:
                        cva_existing.add((ch.id, va.id))
                        self.db.add(CharacterVoiceActor(character_id=ch.id, voice_actor_id=va.id))
        self.db.flush()

    def import_chapters(self):
        volumes = {v.number: v for v in self.db.scalars(select(Volume))}
        cca_existing = {(a.character_id, a.chapter_id) for a in self.db.scalars(select(CharacterChapterAppearance))}
        for title, p in wp.load_pages("chapters").items():
            box = wp.infobox(p["wikitext"], "infobox chapter")
            if box is None:
                skip("chapters", title, "no Infobox chapter")
                continue
            v, n = wp.parse_int(wp.param(box, "Volume")), wp.parse_int(wp.param(box, "Number (overall)"))
            if v not in volumes or not n:
                skip("chapters", title, f"unparseable volume/number ({wp.param(box, 'Volume')!r}/{wp.param(box, 'Number (overall)')!r})")
                continue
            ch = upsert(self.db, Chapter, {"chapter_number": n}, volume_id=volumes[v].id,
                        number_in_volume=wp.parse_int(wp.param(box, "Number (in vol.)")),
                        title=re.sub(r"\s*\(Chapter\)$", "", title),
                        release_date=wp.parse_date(wp.param(box, "Release date (JA)")),
                        wiki_url=wp.wiki_url(title))
            seen = set()
            for tgt in wp.link_targets(wp.section(p["wikitext"], "Characters in order of appearance")):
                c = self.resolve(tgt)
                if c and c.id not in seen:
                    seen.add(c.id)
                    if (c.id, ch.id) not in cca_existing:
                        cca_existing.add((c.id, ch.id))
                        self.db.add(CharacterChapterAppearance(character_id=c.id, chapter_id=ch.id))
                elif not c:
                    skip("chapter_appearances", f"{title}: {tgt}", "link is not an imported character")
        self.db.flush()

    def run(self):
        self.import_locations()
        self.import_orgs()
        self.build_canon()
        self.import_characters()
        self.import_relationships()
        self.import_titans()
        self.import_episodes()
        self.import_chapters()


def main() -> None:
    with SessionLocal() as db:
        # preload caches so reruns reuse existing rows
        imp = Importer(db)
        imp.locs = {norm(l.name): l for l in db.scalars(select(Location))}
        imp.orgs = {norm(o.name): o for o in db.scalars(select(Organization))}
        imp.run()
        db.commit()
    skipped = {k: v for k, v in REPORT["skipped"].items()}
    out = Path(__file__).resolve().parent.parent / "data" / "import_report.json"
    out.write_text(json.dumps({"skipped_counts": {k: len(v) for k, v in skipped.items()},
                               "skipped": {k: v[:200] for k, v in skipped.items()}}, indent=1, ensure_ascii=False))
    print("import complete; skipped:", {k: len(v) for k, v in skipped.items()})


if __name__ == "__main__":
    main()
