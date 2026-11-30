#!/usr/bin/env python3
"""Fetch raw MediaWiki API data for the Attack on Titan Fandom wiki and cache it.

Every API response is stored under data/raw/ as JSON, keyed by a hash of the
request. Re-running this script is offline once the cache is populated.
Imports (scripts/import_wiki.py) only read from the cache.

Politeness: descriptive User-Agent, <= 2 requests/sec, retry with backoff.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import requests

API = "https://attackontitan.fandom.com/api.php"
UA = "CMSC4323-student-project/1.0 (educational; Oklahoma Christian University)"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

_last = 0.0
_session = requests.Session()
_session.headers["User-Agent"] = UA


def api(params: dict) -> dict:
    """Cached, rate-limited GET against the MediaWiki API."""
    global _last
    params = {**params, "format": "json", "formatversion": "2"}
    key = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
    path = RAW / f"{params.get('action')}_{key}.json"
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(6):
        wait = 0.55 - (time.time() - _last)
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
        try:
            r = _session.get(API, params=params, timeout=40)
            if r.status_code == 200:
                data = r.json()
                path.write_text(json.dumps({"params": params, "response": data}))
                return {"params": params, "response": data}
            print(f"  HTTP {r.status_code}, retry {attempt}", file=sys.stderr)
        except (requests.RequestException, ValueError) as e:
            print(f"  error {e!r}, retry {attempt}", file=sys.stderr)
        time.sleep(2 ** attempt)
    raise RuntimeError(f"failed: {params}")


def category_members(cat: str, cmtype: str = "page|subcat") -> list[dict]:
    out, cont = [], {}
    while True:
        d = api({"action": "query", "list": "categorymembers", "cmtitle": cat,
                 "cmlimit": "500", "cmtype": cmtype, **cont})["response"]
        out += d["query"]["categorymembers"]
        if "continue" not in d:
            return out
        cont = d["continue"]


def crawl(cat: str, depth: int, skip: set[str] = frozenset()) -> dict[str, str]:
    """Return {page title: category it was found in}, descending `depth` levels."""
    pages: dict[str, str] = {}
    seen, frontier = {cat}, [cat]
    for _ in range(depth + 1):
        nxt = []
        for c in frontier:
            for m in category_members(c):
                if m["ns"] == 14:
                    if m["title"] not in seen and m["title"] not in skip:
                        seen.add(m["title"])
                        nxt.append(m["title"])
                elif m["ns"] == 0:
                    pages.setdefault(m["title"], c)
        frontier = nxt
    return pages


def fetch_wikitext(titles: list[str]) -> dict[str, dict]:
    """Batch of up to 50 titles -> {resolved title: {wikitext, pageid, redirected_from}}."""
    out: dict[str, dict] = {}
    titles = sorted(set(titles))
    for i in range(0, len(titles), 50):
        batch = titles[i:i + 50]
        d = api({"action": "query", "prop": "revisions", "rvprop": "content|timestamp",
                 "rvslots": "main", "redirects": "1", "titles": "|".join(batch)})["response"]
        redirects: dict[str, list[str]] = {}
        for r in d["query"].get("redirects", []):
            redirects.setdefault(r["to"], []).append(r["from"])
        for p in d["query"]["pages"]:
            if p.get("missing") or "revisions" not in p:
                continue
            rev = p["revisions"][0]
            out[p["title"]] = {
                "pageid": p["pageid"],
                "wikitext": rev["slots"]["main"]["content"],
                "revision_timestamp": rev["timestamp"],
                "redirected_from": redirects.get(p["title"], []),
            }
        print(f"  fetched {min(i + 50, len(titles))}/{len(titles)}", file=sys.stderr)
    return out


GROUPS = {
    # name -> (root category, crawl depth, skipped subcategories)
    "characters": ("Category:Characters", 2, {"Category:Ethnic groups", "Category:Characters by group"}),
    "titans": ("Category:Nine Titans", 0, set()),
    "organizations": ("Category:Organizations", 1, set()),
    "locations": ("Category:Locations", 1, set()),
    "episodes": ("Category:Episodes", 0, set()),
    "chapters": ("Category:Chapters", 0, set()),
}


def main() -> None:
    manifest = {}
    for name, (cat, depth, skip) in GROUPS.items():
        print(f"== {name}: crawling {cat} (depth {depth})", file=sys.stderr)
        members = crawl(cat, depth, skip)
        # skip non-article namespaces that leak in via titles (User:, Board Thread:, ...)
        titles = [t for t in members if ":" not in t.split(" ")[0] or t.startswith("Attack on Titan:")]
        pages = fetch_wikitext(titles)
        manifest[name] = {
            "category": cat,
            "category_members": len(members),
            "pages_fetched": len(pages),
            "titles": sorted(pages),
            "found_in": {t: members.get(t) for t in pages},
        }
        (RAW / f"pages_{name}.json").write_text(json.dumps(
            {t: {k: v for k, v in p.items()} for t, p in pages.items()}))
    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=1))
    for n, m in manifest.items():
        print(f"{n:14s} members={m['category_members']:4d} fetched={m['pages_fetched']:4d}")


if __name__ == "__main__":
    main()
