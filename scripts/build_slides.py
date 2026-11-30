#!/usr/bin/env python3
"""Build presentation/AOT_DB_Final.pptx with python-pptx (dark parchment theme, text + our own screenshots only)."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "docs" / "evidence"
BG, PANEL, INK, MUTED, GOLD, RED = (RGBColor(0x14, 0x11, 0x0D), RGBColor(0x24, 0x1E, 0x15), RGBColor(0xF0, 0xE6, 0xCE),
                                    RGBColor(0xB5, 0xA6, 0x86), RGBColor(0xD4, 0xAA, 0x4F), RGBColor(0xE0, 0x6C, 0x55))
SERIF, MONO = "Georgia", "Consolas"
LIVE_URL = "https://web-production-9e319b44.up.railway.app"
REPO_URL = "https://github.com/RobertBurkeEagle/Attack-On-Titan-DB-Final"
M1, M2, M3 = "Robert Burke", "Katie Bosley", "Lance Hutter"

sys.path.insert(0, str(ROOT))
from sqlalchemy import text as sql  # noqa: E402
from app.db import engine  # noqa: E402


def table_text(query: str, widths: list[int]) -> str:
    """Run a query and format rows as a fixed-width text table (for slide code boxes)."""
    with engine.connect() as c:
        res = c.exec_driver_sql(query)
        cols = list(res.keys())
        rows = res.fetchall()
    def cell(v, w):
        v = "" if v is None else str(v)
        return (v if len(v) <= w else v[: w - 1] + "…").ljust(w)
    lines = ["  ".join(cell(h, w) for h, w in zip(cols, widths)), "  ".join("-" * w for w in widths)]
    lines += ["  ".join(cell(v, w) for v, w in zip(r, widths)) for r in rows]
    return "\n".join(lines)


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def slide(title: str | None, notes: str, presenter: str = ""):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    if title:
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.12))
        bar.fill.solid(); bar.fill.fore_color.rgb = GOLD; bar.line.fill.background()
        text(s, title, 0.6, 0.3, 12.1, 0.9, 34, GOLD, bold=True)
    if presenter:
        text(s, presenter, 10.3, 7.0, 2.8, 0.4, 12, MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = notes
    return s


def text(s, t, x, y, w, h, size=20, color=INK, bold=False, font=SERIF, align=PP_ALIGN.LEFT, bullets=False):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    lines = t if isinstance(t, list) else [t]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run(); r.text = ("•  " + line) if bullets else line
        r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(size), bold, font, color
        p.space_after = Pt(6)
    return tb


def code(s, t, x, y, w, h, size=14):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0x0D, 0x0B, 0x08); box.line.color.rgb = RGBColor(0x4A, 0x3E, 0x2A)
    box.adjustments[0] = 0.04
    tf = box.text_frame; tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.15); tf.margin_top = Inches(0.1)
    for i, line in enumerate(t.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run(); r.text = line
        r.font.size, r.font.name, r.font.color.rgb = Pt(size), MONO, RGBColor(0xE8, 0xD9, 0xB0)
    return box


def image(s, name: str, x, y, w=None, h=None):
    path = EV / name if not name.startswith("/") else Path(name)
    iw, ih = Image.open(path).size
    if w and h:  # fit within box, keep ratio
        scale = min(w / iw, h / ih); w, h = iw * scale, ih * scale
    elif w:
        h = w * ih / iw
    else:
        w = h * iw / ih
    s.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    return w, h


def panel(s, x, y, w, h):
    p = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    p.fill.solid(); p.fill.fore_color.rgb = PANEL; p.line.color.rgb = RGBColor(0x3A, 0x31, 0x24); p.adjustments[0] = 0.05
    return p


# ---------------------------------------------------------------- 1 title
s = slide(None, "Robert (~15s): introduce the project, the course, and the team. We built a normalized relational database from the Attack on Titan "
                "wiki, with an ORM, an API, a GUI, an LLM question feature and an online deployment.", "Presenter: Robert")
text(s, "ARCHIVE OF THE WALLS", 0.8, 2.0, 11.7, 1.2, 54, GOLD, bold=True)
text(s, "An Attack on Titan wiki relational database", 0.8, 3.2, 11.7, 0.7, 28, INK)
text(s, "CMSC 4323 Database Systems · Oklahoma Christian University · Final Project", 0.8, 4.1, 11.7, 0.5, 18, MUTED)
text(s, f"{M1}  ·  {M2}  ·  {M3}", 0.8, 5.2, 11.7, 0.6, 22, INK)
text(s, "Python · FastAPI · SQLAlchemy 2 · Alembic · MySQL 8", 0.8, 6.4, 11.7, 0.5, 16, MUTED)

# ---------------------------------------------------------------- 2 data
s = slide("Topic and data source", "Robert (~30s): the topic is the Attack on Titan Fandom wiki. We pulled it through the MediaWiki API with a polite, cached "
          "crawler, so imports are offline and repeatable. Every row traces to a wiki page; we store structured facts and one-sentence "
          "descriptions only. The wiki is CC BY-SA, which we credit in the README and the GUI footer. 6,956 rows in 18 tables.", "Presenter: Robert")
text(s, ["Source: attackontitan.fandom.com via the MediaWiki API (cached JSON in data/raw/)",
         "Infobox templates parsed with mwparserfromhell: characters, titans, organizations, locations, episodes, chapters",
         "Appearances come from each page's \"Characters in order of appearance\" list; voice actors from episode Cast sections",
         "No synthetic rows: every row traces to a wiki page. Text is limited to structured facts + a one-sentence description",
         "Content licensed CC BY-SA 3.0 (attribution in README + GUI footer)"], 0.6, 1.4, 7.4, 5.4, 19, bullets=True)
panel(s, 8.4, 1.5, 4.4, 5.0)
text(s, "6,956", 8.6, 1.7, 4.0, 1.2, 66, GOLD, bold=True, align=PP_ALIGN.CENTER)
text(s, "rows across 18 tables", 8.6, 2.9, 4.0, 0.5, 20, INK, align=PP_ALIGN.CENTER)
text(s, ["2,258 episode appearances", "2,651 chapter appearances", "462 relationships", "303 voice actors", "210 characters · 87 episodes · 139 chapters"],
     8.7, 3.7, 4.0, 2.6, 16, MUTED, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------- 3 ERD
s = slide("Entity-relationship diagram (3NF, 18 tables)", "Robert (~30s): this ERD is generated from the SQLAlchemy metadata, so it cannot drift from the real database. "
          "Normalization: lookups (species, ranks, relationship types) split out; memberships carry the rank; junction tables for appearances "
          "and voice actors; titan power facts separate from who inherited it. Full notes in docs/normalization.md.", "Presenter: Robert")
image(s, str(ROOT / "docs" / "erd.png"), 0.4, 1.2, w=9.3, h=5.4)
text(s, ["Generated from metadata (scripts/gen_drawio.py)", "Lookups split out: species, ranks, relationship types, locations",
         "Rank lives on the membership, not the character", "Junction tables carry no extra attributes: 3NF"], 9.8, 1.5, 3.3, 5, 15, bullets=True)

# ---------------------------------------------------------------- 4 constraints
s = slide("Schema: CHECK, UNIQUE, INDEX", f"{M2} (~40s): the required constraints all live in the models and the Alembic migration. CHECK on height, "
          "episode number and self-relationships; UNIQUE on slug, (season, episode) and (titan, order); explicit indexes on character name and air date. "
          "The EXPLAIN shows the optimizer using idx_characters_name. Try a bad insert and MySQL rejects it.", f"Presenter: {M2}")
code(s, "CHECK  height_cm IS NULL OR\n       height_cm BETWEEN 50 AND 10000\nCHECK  episode_number > 0\nCHECK  character_id <> related_character_id\n\n"
        "UNIQUE slug\nUNIQUE (season_id, episode_number)\nUNIQUE (titan_id, inheritance_order)\n\n"
        "INDEX  idx_characters_name(name)\nINDEX  idx_episode_air_date(air_date)\n+ reverse-FK composite indexes on junctions",
     0.5, 1.4, 5.9, 5.4, 15)
code(s, "EXPLAIN ... WHERE name = 'Eren Yeager'\n  type: ref   key: idx_characters_name   rows: 1", 6.6, 1.4, 6.3, 1.3, 14)
code(s, "INSERT ... height_cm = 5\n ERROR 3819 Check constraint\n  'ck_characters_height_range' is violated\nINSERT ... slug = 'eren-yeager'\n ERROR 1062 Duplicate entry for key\n  'uq_characters_slug'", 6.6, 2.9, 6.3, 3.9, 14)

# ---------------------------------------------------------------- 5 ORM + API
s = slide("ORM + API", f"{M2} (~40s): SQLAlchemy 2 models define the database, Alembic builds it from zero, FastAPI exposes it. Full CRUD for characters, "
          "organizations, episodes and memberships with pagination and search; constraint violations come back as readable 400s. "
          "Swagger at /docs is our API demo.", f"Presenter: {M2}")
for i, (a, b) in enumerate([("Browser GUI", "vanilla JS"), ("FastAPI", "routers + Pydantic"), ("SQLAlchemy 2", "ORM + Alembic"), ("MySQL 8", "tables, view, procs")]):
    panel(s, 0.5, 1.5 + i * 1.25, 3.4, 1.0)
    text(s, a, 0.65, 1.55 + i * 1.25, 3.1, 0.5, 20, GOLD, bold=True)
    text(s, b, 0.65, 2.0 + i * 1.25, 3.1, 0.4, 15, MUTED)
text(s, ["GET/POST/PUT/DELETE: characters, organizations, episodes, memberships", "GET /api/reports/character-roster (7-table JOIN)",
         "GET /api/views/character-profiles (VIEW)", "GET /api/procs/titan-lineage/{titan} (PROC)", "IntegrityError → HTTP 400 with a readable message"],
     4.2, 1.4, 4.4, 5, 15, bullets=True)
image(s, "swagger_docs.png", 8.7, 1.5, w=4.3)

# ---------------------------------------------------------------- 6 JOIN
s = slide("Multi-table JOIN (7 tables)", f"{M2} (~25s): the roster report joins characters, memberships, organizations, ranks, species, titan inheritances and the nine "
          "titans. It is an ORM query in app/queries.py, exposed at /api/reports/character-roster with filters.", f"Presenter: {M2}")
code(s, "select(Character.name, Species.name,\n  Organization.name, Rank.name,\n  NineTitan.name)\n .select_from(Character)\n .join(CharacterOrganization)\n .join(Organization)\n"
        " .outerjoin(Rank).outerjoin(Species)\n .outerjoin(TitanInheritance)\n .outerjoin(NineTitan)", 0.5, 1.5, 5.6, 4.2, 15)
code(s, table_text("SELECT c.name AS character_name, o.name AS organization, r.name AS rank_name FROM characters c JOIN character_organizations co ON co.character_id=c.id JOIN organizations o ON o.id=co.organization_id LEFT JOIN ranks r ON r.id=co.rank_id WHERE o.name='Survey Corps' AND co.is_current=1 AND r.name IS NOT NULL ORDER BY c.name LIMIT 8", [18, 13, 16]), 6.3, 1.5, 6.7, 4.2, 14)
text(s, "app/queries.py · character_roster()", 0.5, 6.0, 5.6, 0.5, 16, MUTED)

# ---------------------------------------------------------------- 7 VIEW + PROC
s = slide("VIEW and STORED PROCEDURE", f"{M3} (~45s): vw_character_profile is a MySQL view, mapped as a read-only SQLAlchemy model: one row per character with species, "
          "birthplace, primary organization and rank, titans held and appearance counts. sp_titan_lineage returns the inheritors of a titan in order. "
          "sp_character_appearances returns two result sets, which we read with the DBAPI cursor and nextset().", f"Presenter: {M3}")
code(s, "SELECT * FROM vw_character_profile;", 0.5, 1.4, 6.0, 0.6, 15)
code(s, table_text("SELECT name, primary_organization AS org, titans_held, episode_appearances AS eps FROM vw_character_profile ORDER BY episode_appearances DESC LIMIT 6", [14, 12, 13, 4]), 0.5, 2.1, 6.1, 3.0, 14)
code(s, "CALL sp_titan_lineage('Attack Titan');", 6.9, 1.4, 6.0, 0.6, 15)
from app.queries import titan_lineage  # noqa: E402
_rows = titan_lineage("Attack Titan")
_txt = "\n".join(["#  inheritor       organization", "-  --------------  ----------------------"] +
                 [f"{r['inheritance_order']}  {r['character_name']:<14.14}  {r['organization'] or ''}" for r in _rows])
code(s, _txt, 6.9, 2.1, 6.0, 3.0, 14)
text(s, "Both created in Alembic migration 0002 and dropped in downgrade(). View mapped read-only in the ORM; procs called via the DBAPI cursor.",
     0.5, 6.3, 12.3, 0.8, 16, MUTED)

# ---------------------------------------------------------------- 8 GUI + Ask
s = slide("Extra credit: GUI + Ask the Wiki", f"{M3} (~40s): the GUI is plain HTML/JS served by FastAPI: tabs with search, pagination, create/edit modals, delete with confirm, and error "
          "toasts. Ask the Wiki sends our schema to Claude, gets one SELECT, validates it with sqlglot, runs it on a read-only MySQL user with a 5 second timeout and "
          "a 200 row cap, then answers only from the returned rows. Rate limited to 10 per minute per IP.", f"Presenter: {M3}")
image(s, "gui_characters_list.png", 0.4, 1.4, w=4.1)
image(s, "gui_constraint_error_toast.png", 4.6, 1.4, w=4.1)
image(s, "gui_ask_the_wiki.png", 8.8, 1.4, w=4.1)
text(s, ["CRUD tabs with search, pagination, modals, confirm-delete, error toasts", "CHECK / UNIQUE violations shown as readable messages",
         "Ask the Wiki: question → SQL (sqlglot-validated, SELECT-only, LIMIT 200, 5 s timeout, read-only DB user) → answer from rows only"],
     0.5, 4.3, 12.3, 2.5, 16, bullets=True)

# ---------------------------------------------------------------- 9 live + evidence
s = slide("Extra credit: online, GitHub, 2,000+ rows", f"{M3} (~30s): the code is in a public GitHub repo and deployed on Railway with a MySQL service; the cache of raw wiki "
          "data is committed so the cloud database is populated offline. Row counts: 6,956 rows, every table at least 3.", f"Presenter: {M3}")
text(s, "Live site:", 0.6, 1.4, 2.0, 0.5, 20, GOLD, bold=True); text(s, LIVE_URL, 2.5, 1.4, 10, 0.5, 20, INK)
text(s, "GitHub:", 0.6, 2.0, 2.0, 0.5, 20, GOLD, bold=True); text(s, REPO_URL, 2.5, 2.0, 10, 0.5, 18, INK, font=MONO)
code(s, table_text("SELECT 'episode appearances' AS tbl, COUNT(*) AS n FROM character_episode_appearances UNION ALL SELECT 'chapter appearances', COUNT(*) FROM character_chapter_appearances UNION ALL SELECT 'relationships', COUNT(*) FROM character_relationships UNION ALL SELECT 'characters', COUNT(*) FROM characters UNION ALL SELECT 'episodes', COUNT(*) FROM episodes UNION ALL SELECT 'chapters', COUNT(*) FROM chapters", [22, 6]), 0.6, 2.8, 5.4, 3.0, 14)
text(s, ["18 tables, 6,956 rows (≥ 2,000 required)", "Every table ≥ 3 rows", "Rows come from the wiki API cache, no filler", "docs/evidence/row_counts.txt"],
     6.3, 3.0, 6.5, 3.5, 18, bullets=True)

# ---------------------------------------------------------------- 10 problems
s = slide("Problems we hit and what we learned", "Robert (~45s): real issues from this build. (1) The main characters use a different infobox template, so a strict parser silently "
          "dropped Armin, Reiner and Zeke. (2) MySQL stored procedures return several result sets, which needs nextset(). (3) MySQL reports CHECK violations as "
          "OperationalError 3819, not IntegrityError. (4) Our unique index on name made the explicit name index redundant. (5) LLM SQL must be treated as untrusted.", "Presenter: Robert")
text(s, ["Wikitext parsing: main characters use \"Infobox character 2\", so a strict match silently dropped Armin, Reiner and Zeke. The import report caught it",
         "Stored procedures return multiple result sets (+ OK packet): read them with the DBAPI cursor and nextset()",
         "CHECK enforcement: MySQL 8.0.16+ raises error 3819 as OperationalError, not IntegrityError: handled to return HTTP 400",
         "Redundant index: UNIQUE(name) made idx_characters_name unused in EXPLAIN. Slug is now the unique key",
         "Deployment: Alembic procedures need privileges on managed MySQL; the wiki cache keeps imports offline",
         "LLM SQL safety: read-only MySQL user, sqlglot SELECT-only check, forced LIMIT, 5 s timeout, rate limit"],
     0.6, 1.4, 12.1, 5.5, 18, bullets=True)

# ---------------------------------------------------------------- 11 contributions
s = slide("Team contributions", "Each member presents their section live; extra credit is shared equally.", "")
rows = [
    ("Member", "Contribution"),
    (M1, "Data model / 3NF, ERD, wiki import pipeline, Alembic schema, project setup, intro slides"),
    (M2, "CHECK/UNIQUE/INDEX demo, multi-table JOIN report, ORM CRUD + FastAPI entity endpoints"),
    (M3, "VIEW + stored procedures, GUI CRUD front end, Ask the Wiki LLM, Railway deploy"),
]
tbl = s.shapes.add_table(4, 2, Inches(0.8), Inches(1.7), Inches(11.7), Inches(3.6)).table
tbl.columns[0].width, tbl.columns[1].width = Inches(3.2), Inches(8.5)
for r, (a, b) in enumerate(rows):
    for c, v in enumerate((a, b)):
        cell = tbl.cell(r, c); cell.text = v
        cell.fill.solid(); cell.fill.fore_color.rgb = GOLD if r == 0 else PANEL
        for p in cell.text_frame.paragraphs:
            for run in p.runs:
                run.font.size, run.font.name = Pt(18 if c == 1 and r > 0 else 20), SERIF
                run.font.color.rgb = RGBColor(0x1A, 0x14, 0x08) if r == 0 else INK
text(s, "Adjust wording if anyone's actual work differed from this split.", 0.8, 5.6, 11.7, 0.5, 16, MUTED)

# ---------------------------------------------------------------- 12 demo
s = slide("Live demo · Questions", "Follow docs/demo_runbook.md. If Wi-Fi or Railway fails, switch to the screenshots in docs/evidence/.", "")
text(s, "Live demo", 0.8, 2.4, 11.7, 1.2, 54, GOLD, bold=True, align=PP_ALIGN.CENTER)
text(s, "CHECK/UNIQUE · INDEX · JOIN · VIEW · PROCEDURE · UPDATE · GUI · Ask the Wiki", 0.8, 3.8, 11.7, 0.6, 20, INK, align=PP_ALIGN.CENTER)
text(s, LIVE_URL, 0.8, 4.8, 11.7, 0.6, 20, MUTED, align=PP_ALIGN.CENTER)

out = ROOT / "presentation" / "AOT_DB_Final.pptx"
out.parent.mkdir(exist_ok=True)
prs.save(out)
print("saved", out, len(prs.slides.__iter__.__self__._sldIdLst), "slides")
