# Data discovery

Source: Attack on Titan Wiki on Fandom, MediaWiki API `https://attackontitan.fandom.com/api.php`
(User-Agent `CMSC4323-student-project/1.0`, ≤ 2 requests/sec, retry with backoff).
Every API response is cached in `data/raw/` (`scripts/fetch_wiki.py`); all imports run offline from that cache.

## Categories crawled

| Group | Category (crawl depth) | Pages fetched | Infobox used |
|---|---|---|---|
| characters | `Characters` (+ subcategories, depth 2) | 274 | `Infobox character` (204) + `Infobox character 2` (6, main characters) |
| titans | `Nine Titans` | 11 | `Infobox Titan power` (9 of the Nine Titans used) |
| organizations | `Organizations` (+1 level) | 25 | `Infobox organization` (18) |
| locations | `Locations` (+1 level) | 34 | `Infobox location` (33) |
| episodes | `Episodes` | 103 | `Infobox episode` (87 usable) |
| chapters | `Chapters` | 144 | `Infobox chapter` (139 usable, 5 side stories skipped) |

No pages exist for volumes, seasons or voice actors; those are derived from chapter/episode infoboxes and the episode `Cast` sections.

## Fields found (filled / present)

- **Character**: Species 204/204, Status 202/204, Gender 197/198, Debut chapter 194/196, Birthday 141/197, Height 115/202,
  Affiliation 142/199, Rank 55/199, Birthplace 12/198 (low), Relatives 96/199.
- **Episode**: Season, Number (in season), Air date (JA) all 90/90; Number (overall) 88/90.
- **Chapter**: Volume, Number (overall), Release date (JA) all 144/144.
- **Titan power**: Abilities 11/11, Former inheritor(s) 10/11, Current inheritor(s) 1/11.

## Junction tables that reach the thousands

- `Characters in order of appearance` sections on every episode and chapter page: link targets resolve to character pages
  (anime pages like `Eren Jaeger (Anime)` are mapped back through each character's `Media icons | A =` field).
- Episode `Cast` sections (`* {{W|Yuki Kaji}} as [[Eren Jaeger (Anime)|…]]`) give Japanese/English voice actors per character.
- `Relatives` bullets (`[[Grisha Yeager]] ''(father, deceased)''`) give typed relationships.

## Result

Total 6,956 rows in 18 tables, every table ≥ 3 rows (`docs/evidence/row_counts.txt`).
Skipped/unparseable records, with reasons, are in `data/import_report.json` (non-character pages in the category, links to pages that are not
characters, side-story chapters without numeric ids, OVAs with no season).
No synthetic rows: each row carries a `wiki_url` or is a lookup value taken from a wiki field.
Text is limited to structured facts and at most a one-sentence description (the page's own meta description).
