#!/usr/bin/env python3
"""Generate the ERD from the SQLAlchemy metadata so it always matches the database.

Outputs:
  docs/erd.drawio : draw.io diagram (open at app.diagrams.net) with crow's-foot edges
  docs/erd.svg    : same layout rendered as SVG (converted to docs/erd.png by scripts/render_erd.js)
  docs/erd.mmd    : Mermaid ER diagram (also pasted into README.md)
"""
from __future__ import annotations

import html
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.models import Base  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "docs"
W, HEAD, ROW = 300, 30, 20

# domain -> (colour fill, header colour)
DOMAIN = {
    "people": ("#f5ecd5", "#8a6a1f"), "military": ("#e3ecdf", "#3f6b3a"), "titans": ("#f1dfdc", "#9b3a2c"),
    "media": ("#dfe7f0", "#2f5d8a"), "places": ("#e8e0ee", "#5d3f7a"),
}
TABLE_DOMAIN = {
    "characters": "people", "species": "people", "relationship_types": "people", "character_relationships": "people",
    "voice_actors": "people", "character_voice_actors": "people",
    "organizations": "military", "character_organizations": "military", "ranks": "military",
    "nine_titans": "titans", "titan_inheritances": "titans",
    "seasons": "media", "episodes": "media", "volumes": "media", "chapters": "media",
    "character_episode_appearances": "media", "character_chapter_appearances": "media",
    "locations": "places", "character_residences": "places",}
POS = {  # table -> (x, y)
    "species": (680, 40), "locations": (300, 130), "characters": (680, 230),
    "character_residences": (300, 10),    "nine_titans": (1420, 60), "titan_inheritances": (1060, 130),
    "character_organizations": (1060, 330), "organizations": (1420, 330), "ranks": (1060, 540),
    "character_relationships": (300, 330), "relationship_types": (-40, 330),
    "character_voice_actors": (300, 520), "voice_actors": (-40, 520),
    "character_episode_appearances": (400, 660), "character_chapter_appearances": (900, 660),
    "seasons": (0, 820), "episodes": (340, 820), "chapters": (900, 820), "volumes": (1260, 820),
}


def short_type(col) -> str:
    t = str(col.type).lower().replace("varchar", "varchar").replace("integer", "int")
    return "enum" if t.startswith("enum") else t


def table_rows(t):
    pk = {c.name for c in t.primary_key.columns}
    fk = {c.name for c in t.columns if c.foreign_keys}
    uq = {c.name for c in t.columns if c.unique}
    for cons in t.constraints:
        if cons.__class__.__name__ == "UniqueConstraint":
            uq |= {c.name for c in cons.columns}
    rows = []
    for c in t.columns:
        tag = "PK,FK" if c.name in pk and c.name in fk else ("PK" if c.name in pk else ("FK" if c.name in fk else "  "))
        if c.name in uq and tag == "  ":
            tag = "UQ"
        elif c.name in uq:
            tag += ",UQ"
        rows.append((tag, c.name, short_type(c), c.nullable))
    checks = [str(c.sqltext) for c in t.constraints if c.__class__.__name__ == "CheckConstraint"]
    return rows, checks


def height(t) -> int:
    rows, checks = table_rows(t)
    return HEAD + ROW * (len(rows) + len(checks)) + 6


def edges():
    out = []
    for t in Base.metadata.sorted_tables:
        for c in t.columns:
            for fk in c.foreign_keys:
                out.append((t.name, fk.column.table.name, c.name, c.nullable))
    return out


def anchor(a, b):
    """Pick connection points on the sides of boxes a, b = (x, y, w, h)."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    acx, acy, bcx, bcy = ax + aw / 2, ay + ah / 2, bx + bw / 2, by + bh / 2
    if abs(bcx - acx) > aw / 2 + bw / 2 + 5:  # horizontally separated
        if bcx > acx:
            return (ax + aw, acy), (bx, bcy), (1, 0)
        return (ax, acy), (bx + bw, bcy), (-1, 0)
    if bcy > acy:
        return (acx, ay + ah), (bcx, by), (0, 1)
    return (acx, ay), (bcx, by + bh), (0, -1)


def foot(p, d, nullable_many):
    """Crow's foot at box edge point p; d = unit vector pointing away from the box along the line."""
    x, y = p
    dx, dy = d
    px, py = -dy, dx  # perpendicular
    s = 14
    sx, sy = x + dx * s, y + dy * s  # stem point on the line
    parts = [f'<path d="M{sx:.1f},{sy:.1f} L{x + px * 8:.1f},{y + py * 8:.1f} '
             f'M{sx:.1f},{sy:.1f} L{x:.1f},{y:.1f} '
             f'M{sx:.1f},{sy:.1f} L{x - px * 8:.1f},{y - py * 8:.1f}" stroke="#444" fill="none" stroke-width="1.4"/>']
    if nullable_many:
        cx, cy = x + dx * (s + 7), y + dy * (s + 7)
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="#fff" stroke="#444" stroke-width="1.4"/>')
    return "".join(parts)


def bar(p, d):
    """Mandatory-one bar near the parent box edge; d points away from the parent box."""
    x, y = p
    dx, dy = d
    px, py = -dy, dx
    bx, by = x + dx * 10, y + dy * 10
    return (f'<path d="M{bx + px * 7:.1f},{by + py * 7:.1f} L{bx - px * 7:.1f},{by - py * 7:.1f}" '
            f'stroke="#444" stroke-width="1.6"/>')


def build_svg(tables, boxes):
    minx = min(b[0] for b in boxes.values()) - 40
    miny = min(b[1] for b in boxes.values()) - 60
    maxx = max(b[0] + b[2] for b in boxes.values()) + 40
    maxy = max(b[1] + b[3] for b in boxes.values()) + 50
    w, h = maxx - minx, maxy - miny
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{minx} {miny} {w} {h}" '
         f'font-family="Consolas, Menlo, \'DejaVu Sans Mono\', monospace">',
         f'<rect x="{minx}" y="{miny}" width="{w}" height="{h}" fill="#ffffff"/>',
         f'<text x="{minx + 20}" y="{miny + 36}" font-size="26" font-weight="700" fill="#222" '
         f'font-family="Georgia, serif">Attack on Titan Wiki DB: ERD ({len(tables)} tables, 3NF)</text>']
    # legend
    lx = maxx - 640
    s.append(f'<text x="{lx}" y="{miny + 34}" font-size="13" fill="#444">PK · FK · UQ · ○ = nullable FK · crow\'s foot = many</text>')
    for i, (d, (fill, head)) in enumerate(DOMAIN.items()):
        x = lx + i * 100
        s.append(f'<rect x="{x}" y="{miny + 44}" width="14" height="14" fill="{fill}" stroke="{head}"/>'
                 f'<text x="{x + 19}" y="{miny + 56}" font-size="13" fill="#333">{d}</text>')
    # edges first (boxes drawn on top)
    for child, parent, col, nullable in edges():
        if child == parent:  # self reference: small loop on the right side
            x, y, bw, bh = boxes[child]
            s.append(f'<path d="M{x + bw},{y + 40} h28 v34 h-28" fill="none" stroke="#666" stroke-width="1.4"/>')
            s.append(foot((x + bw, y + 74), (1, 0), nullable))
            continue
        pa, pb, d = anchor(boxes[child], boxes[parent])
        (x1, y1), (x2, y2) = pa, pb
        s.append(f'<path d="M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}" stroke="#666" stroke-width="1.4" fill="none"/>')
        s.append(foot(pa, d, nullable))
        s.append(bar(pb, (-d[0], -d[1])))
    for t in tables:
        x, y, bw, bh = boxes[t.name]
        fill, head = DOMAIN[TABLE_DOMAIN[t.name]]
        rows, checks = table_rows(t)
        s.append(f'<g><rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="5" fill="{fill}" stroke="{head}" stroke-width="1.6"/>'
                 f'<rect x="{x}" y="{y}" width="{bw}" height="{HEAD}" rx="5" fill="{head}"/>'
                 f'<text x="{x + 10}" y="{y + 20}" font-size="15" font-weight="700" fill="#fff">{t.name}</text>')
        for i, (tag, name, typ, nullable) in enumerate(rows):
            ry = y + HEAD + ROW * i + 14
            weight = "700" if tag.startswith("PK") else "400"
            s.append(f'<text x="{x + 8}" y="{ry}" font-size="12" fill="#8a2d1f" font-weight="700">{tag.strip()}</text>'
                     f'<text x="{x + 52}" y="{ry}" font-size="12.5" fill="#222" font-weight="{weight}">{html.escape(name)}</text>'
                     f'<text x="{x + bw - 8}" y="{ry}" font-size="11" fill="#666" text-anchor="end">{html.escape(typ)}</text>')
        for j, ck in enumerate(checks):
            ry = y + HEAD + ROW * (len(rows) + j) + 14
            label = "CHECK " + ck.replace("`", "")
            label = label if len(label) < 36 else label[:34] + "…"
            s.append(f'<text x="{x + 8}" y="{ry}" font-size="11" fill="#2f6b2f" font-style="italic">{html.escape(label)}</text>')
        s.append("</g>")
    s.append("</svg>")
    return "\n".join(s)


def build_drawio(tables, boxes):
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    ids = {}
    n = 2
    for t in tables:
        ids[t.name] = f"t_{t.name}"
    for child, parent, col, nullable in edges():
        start = "ERzeroToMany" if nullable else "ERmany"
        style = (f"edgeStyle=entityRelationEdgeStyle;fontSize=10;html=1;endArrow=ERmandOne;endFill=0;"
                 f"startArrow={start};startFill=0;strokeColor=#666666;")
        cells.append(f'<mxCell id="e{n}" value={quoteattr(col)} style="{style}" edge="1" parent="1" '
                     f'source="{ids[child]}" target="{ids[parent]}"><mxGeometry relative="1" as="geometry"/></mxCell>')
        n += 1
    for t in tables:
        x, y, bw, bh = boxes[t.name]
        fill, head = DOMAIN[TABLE_DOMAIN[t.name]]
        cells.append(f'<mxCell id="{ids[t.name]}" value={quoteattr(t.name)} style="swimlane;fontStyle=1;childLayout=stackLayout;'
                     f'horizontal=1;startSize={HEAD};horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=0;'
                     f'marginBottom=0;fillColor={head};fontColor=#ffffff;swimlaneFillColor={fill};strokeColor={head};rounded=1;" '
                     f'vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{bw}" height="{bh}" as="geometry"/></mxCell>')
        rows, checks = table_rows(t)
        for i, (tag, name, typ, nullable) in enumerate(rows):
            label = f"{tag.strip():6s} {name}  ({typ})".replace("  ", "&nbsp;&nbsp;") if False else f"{tag.strip()} {name} : {typ}"
            bold = "fontStyle=1;" if tag.startswith("PK") else ""
            cells.append(f'<mxCell id="{ids[t.name]}_c{i}" value={quoteattr(label)} style="text;strokeColor=none;fillColor=none;align=left;'
                         f'verticalAlign=middle;spacingLeft=6;spacingRight=4;overflow=hidden;rotatable=0;fontSize=11;{bold}fontFamily=Courier New;" '
                         f'vertex="1" parent="{ids[t.name]}"><mxGeometry y="{HEAD + ROW * i}" width="{bw}" height="{ROW}" as="geometry"/></mxCell>')
        for j, ck in enumerate(checks):
            cells.append(f'<mxCell id="{ids[t.name]}_k{j}" value={quoteattr("CHECK " + ck.replace(chr(96), ""))} style="text;strokeColor=none;fillColor=none;'
                         f'align=left;verticalAlign=middle;spacingLeft=6;overflow=hidden;fontSize=10;fontStyle=2;fontColor=#2f6b2f;" '
                         f'vertex="1" parent="{ids[t.name]}"><mxGeometry y="{HEAD + ROW * (len(rows) + j)}" width="{bw}" height="{ROW}" as="geometry"/></mxCell>')
    body = "\n".join(cells)
    return (f'<mxfile host="app.diagrams.net"><diagram id="aot-erd" name="AoT Wiki ERD">'
            f'<mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" '
            f'pageScale="1" pageWidth="1700" pageHeight="1300" math="0" shadow="0"><root>\n{body}\n</root></mxGraphModel></diagram></mxfile>')


def build_mermaid(tables):
    out = ["erDiagram"]
    for child, parent, col, nullable in edges():
        card = "o{" if nullable else "|{"
        out.append(f'    {parent} ||--{card} {child} : "{col}"')
    for t in tables:
        out.append(f"    {t.name} {{")
        rows, _ = table_rows(t)
        for tag, name, typ, _n in rows:
            mk = tag.replace(",", " ").strip().split()
            marker = (" " + ",".join(x for x in mk if x in ("PK", "FK", "UQ"))) if mk else ""
            out.append(f"        {typ.split('(')[0].replace(' ', '_')} {name}{marker}")
        out.append("    }")
    return "\n".join(out)


def main() -> None:
    tables = list(Base.metadata.sorted_tables)
    missing = [t.name for t in tables if t.name not in POS]
    assert not missing, f"add layout for: {missing}"
    boxes = {t.name: (POS[t.name][0], POS[t.name][1], W, height(t)) for t in tables}
    DOCS.mkdir(exist_ok=True)
    (DOCS / "erd.drawio").write_text(build_drawio(tables, boxes))
    (DOCS / "erd.svg").write_text(build_svg(tables, boxes))
    (DOCS / "erd.mmd").write_text(build_mermaid(tables))
    print(f"wrote erd.drawio / erd.svg / erd.mmd for {len(tables)} tables, {len(edges())} relationships")


if __name__ == "__main__":
    main()
