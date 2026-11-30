# Live demo runbook (about 5 minutes)

Open before starting: MySQL Workbench with `docs/demo.sql`; browser tabs for the live site, `/docs`, and the slide deck. Keep `docs/evidence/` open as the fallback.

| Time | Who | Do | Say / show |
|---|---|---|---|
| 0:00 | Robert | Title + data slides | 18 tables, 6,956 rows from the wiki API |
| 0:30 | Robert | ERD slide | generated from the ORM metadata, 3NF |
| 1:00 | Katie | Workbench: `demo.sql` §1 (CONSTRAINTS) | CHECK error 3819, UNIQUE error 1062 |
| 1:30 | Katie | §2 INDEX | `SHOW INDEX`, `EXPLAIN` → `idx_characters_name` |
| 2:00 | Katie | §3 JOIN, then `/docs` → `/api/reports/character-roster` | same query via the ORM |
| 2:30 | Lance | §4 VIEW, §5 `CALL sp_titan_lineage('Attack Titan')` | view + procedure, then the same in the GUI tabs |
| 3:15 | Lance | §6 UPDATE, re-select | change visible immediately |
| 3:30 | Lance | GUI: create a character with height 5 → error toast; fix to 172 → saved; edit; delete | readable constraint errors |
| 4:15 | Lance | Ask the Wiki: "Who has inherited the Attack Titan, in order?" | show the generated SQL, then the answer |
| 4:45 | all | Slides: URL, GitHub, contributions | questions |

## Fallbacks

- **No Wi-Fi / Railway down:** run locally (`docker compose up -d`, `uvicorn app.main:app`) or switch to the screenshots in `docs/evidence/`.
- **Ask the Wiki fails** (rate limit, API credit, no network): show `docs/evidence/gui_ask_the_wiki.png` and the SQL validation test; the rest of the demo does not depend on it.
- **Workbench cannot reach the cloud DB:** run `demo.sql` against the local database (same data).

## Demo questions for Ask the Wiki

1. Who has inherited the Attack Titan, in order?
2. Which organization has the most members in the database?
3. List characters who appear in more than 20 episodes.
4. Who voiced Levi Ackerman in Japanese and English?
5. Which characters hold more than one of the Nine Titans?
