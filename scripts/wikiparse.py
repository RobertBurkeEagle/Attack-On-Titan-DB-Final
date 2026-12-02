"""Wikitext parsing helpers shared by the import scripts (offline: reads data/raw cache)."""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
import urllib.parse
from pathlib import Path

import mwparserfromhell as mw

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
WIKI = "https://attackontitan.fandom.com/wiki/"


def load_pages(group: str) -> dict[str, dict]:
    return json.loads((RAW / f"pages_{group}.json").read_text())


def wiki_url(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_:(),'!")


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# Main characters use "Infobox character 2" (multi-form layout) with the same fields.
_ALIASES = {"infobox character": ("infobox character", "infobox character 2")}


def infobox(wikitext: str, name: str):
    names = _ALIASES.get(name, (name,))
    for t in mw.parse(wikitext).filter_templates():
        if str(t.name).strip().lower() in names:
            return t
    return None


def param(box, key: str) -> str:
    if box is not None and box.has(key):
        return str(box.get(key).value).strip()
    return ""


_DROP = {"ref", "deceased", "unreferenced", "incomplete", "citation", "fact", "clear", "br"}


def strip_markup(text: str) -> str:
    """Wikitext -> plain text (refs/templates removed, links reduced to display text)."""
    text = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    code = mw.parse(text)
    for _ in range(6):
        tpls = code.filter_templates(recursive=False)
        if not tpls:
            break
        for t in tpls:
            nm = str(t.name).strip().lower()
            pos = [str(p.value).strip() for p in t.params if not p.showkey]
            if nm in _DROP or not pos:
                rep = ""
            elif nm == "w":
                rep = pos[-1]
            else:  # nihongo, tt, loc, org, fam, ...
                rep = pos[0]
            try:
                code.replace(t, rep)
            except ValueError:
                pass
    out = str(code)
    out = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", out)
    out = re.sub(r"<br\s*/?>", "\n", out, flags=re.I)
    out = re.sub(r"<[^>]+>", "", out)
    out = out.replace("'''", "").replace("''", "")
    return out.strip()


def first_item(text: str) -> str:
    """First list item/line of a (possibly multi-valued) infobox field, as plain text."""
    for line in strip_markup(text).replace(",", "\n").splitlines():
        line = line.strip(" *#:;")
        if line:
            return line
    return ""


def section(wikitext: str, name: str) -> str:
    m = re.search(r"^==\s*" + re.escape(name) + r"\s*==\s*$", wikitext, re.M | re.I)
    if not m:
        return ""
    rest = wikitext[m.end():]
    n = re.search(r"^==[^=]", rest, re.M)
    return rest[: n.start()] if n else rest


def subsection(text: str, name: str) -> str:
    m = re.search(r"^===\s*" + re.escape(name) + r"\s*===\s*$", text, re.M | re.I)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"^===?[^=]", rest, re.M)
    return rest[: n.start()] if n else rest


def link_targets(text: str) -> list[str]:
    out = []
    for l in mw.parse(text).filter_wikilinks():
        tgt = str(l.title).strip()
        if tgt and not tgt.lower().startswith(("file:", "image:", "category:")):
            out.append(tgt)
    return out


def entity_lines(field: str) -> list[tuple[int, str, str]]:
    """Parse a bulleted infobox field into [(depth, target_title, rest_of_line)].

    Target is the first {{org|X}}/{{loc|X}}/[[X]] on the line; depth is the number of
    leading '*'. A field with no bullets (single item or <br />-separated) gets depth 1.
    """
    out = []
    field = re.sub(r"<br\s*/?>", "\n", field, flags=re.I)
    field = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", field, flags=re.S)
    for raw in field.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        depth = len(raw) - len(raw.lstrip("*")) or 1
        m = re.search(r"\{\{\s*(?:org|loc|fam)\s*\|\s*([^|}]+)", raw, re.I) or re.search(r"\[\[([^\]|#]+)", raw)
        if not m:
            continue
        tgt = m.group(1).strip()
        if raw.lower().find("{{fam") >= 0 and "[[" not in raw:
            continue
        out.append((depth, tgt, raw[m.end():]))
    return out


_FMT = ("%B %d, %Y", "%b %d, %Y", "%B %Y", "%Y-%m-%d")


def parse_date(text: str) -> dt.date | None:
    t = strip_markup(text).splitlines()[0].strip() if strip_markup(text) else ""
    t = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", t)
    for f in _FMT:
        try:
            return dt.datetime.strptime(t, f).date()
        except ValueError:
            continue
    return None


def parse_int(text: str) -> int | None:
    m = re.fullmatch(r"\s*(\d+)\s*", strip_markup(text))
    return int(m.group(1)) if m else None


def parse_height_cm(text: str) -> int | None:
    t = strip_markup(text).replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(cm|m)\b", t)
    if not m:
        return None
    v = float(m.group(1)) * (100 if m.group(2) == "m" else 1)
    return int(round(v))

def parse_weight_kg(text: str) -> int | None:
    t = strip_markup(text).replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*kg\b", t)
    if not m:
        return None
    return int(round(float(m.group(1))))

def parse_titan_kills(text: str) -> int | None:
    t = strip_markup(text)
    m = re.search(r"^Total:[ \t]*(?:At least[ \t]*)?(\d+)[ \t]*$", t, re.I | re.M)
    return int(m.group(1)) if m else None

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1)}


def parse_birthday(text: str) -> tuple[int | None, int | None]:
    t = strip_markup(text).lower()
    m = re.search(r"([a-z]+)\s+(\d{1,2})", t)
    if m and m.group(1) in MONTHS:
        d = int(m.group(2))
        return MONTHS[m.group(1)], d if 1 <= d <= 31 else None
    return None, None


def one_sentence(text: str, limit: int = 400) -> str:
    t = strip_markup(text).replace("\n", " ").strip()
    m = re.match(r"(.+?[.!?])(\s|$)", t)
    t = m.group(1) if m else t
    return t[:limit]
