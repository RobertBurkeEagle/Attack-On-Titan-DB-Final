#!/usr/bin/env python3
"""Seed lookup tables from the cached wiki data: species, ranks, relationship types,
seasons, volumes. Idempotent. Run before import_wiki.py."""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from common import upsert
import wikiparse as wp
from app.db import SessionLocal
from app.models import Rank, RelationshipType, Season, Species, Volume

SEASON_TITLES = {1: "Season 1", 2: "Season 2", 3: "Season 3", 4: "The Final Season"}


def clean_species(raw: str) -> str:
    return wp.first_item(raw)


def clean_rank(raw: str) -> list[str]:
    out = []
    for line in wp.strip_markup(raw).splitlines():
        line = line.strip(" *#:;")
        line = re.sub(r"\s*\(.*?\)\s*$", "", line).strip()
        if line and len(line) <= 120:
            out.append(line)
    return out


def relationship_type(rest: str) -> str:
    m = re.search(r"\(([^)]*)\)", wp.strip_markup(rest) if "(" not in rest else rest)
    if not m:
        return "relative"
    first = m.group(1).split(",")[0].strip().lower()
    first = re.sub(r"[^\w\- ]", "", first).strip()
    return first if first and first not in ("deceased", "unknown", "alive") else "relative"


def main() -> None:
    chars = wp.load_pages("characters")
    species, ranks, rels = Counter(), Counter(), Counter()
    for title, p in chars.items():
        box = wp.infobox(p["wikitext"], "infobox character")
        if box is None:
            continue
        s = clean_species(wp.param(box, "Species"))
        if s:
            species[s] += 1
        for key in ("Rank", "F. Rank"):
            for r in clean_rank(wp.param(box, key)):
                ranks[r] += 1
        for _, _, rest in wp.entity_lines(wp.param(box, "Relatives")):
            rels[relationship_type(rest)] += 1

    # seasons / volumes from the episode & chapter infoboxes
    season_year: dict[int, int] = {}
    for p in wp.load_pages("episodes").values():
        box = wp.infobox(p["wikitext"], "infobox episode")
        if box is None:
            continue
        sn, d = wp.parse_int(wp.param(box, "Season")), wp.parse_date(wp.param(box, "Air date (JA)"))
        if sn and d:
            season_year[sn] = min(season_year.get(sn, 9999), d.year)
    vol_date: dict[int, tuple[int, object]] = {}
    for p in wp.load_pages("chapters").values():
        box = wp.infobox(p["wikitext"], "infobox chapter")
        if box is None:
            continue
        v, n = wp.parse_int(wp.param(box, "Volume")), wp.parse_int(wp.param(box, "Number (overall)"))
        d = wp.parse_date(wp.param(box, "Release date (JA)"))
        if v is not None and n is not None and (v not in vol_date or n < vol_date[v][0]):
            vol_date[v] = (n, d)

    with SessionLocal() as db:
        for name, n in species.items():
            upsert(db, Species, {"name": name}, wiki_url=None)
        for name in ranks:
            upsert(db, Rank, {"name": name})
        for name in rels:
            upsert(db, RelationshipType, {"name": name})
        for num, year in sorted(season_year.items()):
            upsert(db, Season, {"number": num}, title=SEASON_TITLES.get(num, f"Season {num}"), year=year)
        for num, (_, d) in sorted(vol_date.items()):
            upsert(db, Volume, {"number": num}, first_chapter_date=d)
        db.commit()
    print(f"species={len(species)} ranks={len(ranks)} relationship_types={len(rels)} "
          f"seasons={len(season_year)} volumes={len(vol_date)}")


if __name__ == "__main__":
    main()
