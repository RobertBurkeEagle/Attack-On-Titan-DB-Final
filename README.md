# Archive of the Walls: Attack on Titan Wiki Database

CMSC 4323 Database Systems final project (Oklahoma Christian University).
Group: Rob, [MEMBER_2_NAME], [MEMBER_3_NAME].

A normalized (3NF) MySQL database of the [Attack on Titan Wiki](https://attackontitan.fandom.com), built with SQLAlchemy 2 + Alembic,
exposed by a FastAPI API, a vanilla-JS GUI with full CRUD, and an LLM "Ask the Wiki" panel that answers questions from the database.

- **Live site:** _[add Railway URL after deploy; see docs/deploy_railway.md]_
- **Repo:** https://github.com/RobertBurkeEagle/Attack-On-Titan-DB-Final
- **Data:** 18 tables, **6,956 rows**, every table ≥ 3 rows ([docs/evidence/row_counts.txt](docs/evidence/row_counts.txt))

## Requirement map

| Requirement | Artifact |
|---|---|
| Normalized model, 12+ tables, draw.io | `docs/erd.drawio`, `docs/erd.png`, `docs/normalization.md` (18 tables) |
| DB created from ORM | `app/models.py`, `alembic/versions/0001_initial_schema.py` |
| CHECK + UNIQUE | models + migration 0001 (`ck_characters_height_range`, `ck_episodes_episode_number_positive`, `uq_characters_slug`, `season_episode`, `titan_order` ...) |
| INDEX | `idx_characters_name`, `idx_episode_air_date`, reverse-FK composites on junction tables |
| Populated, ≥ 3 rows per table | `scripts/seed_lookup.py`, `scripts/import_wiki.py`, `scripts/row_counts.py` |
| CRUD via ORM | `app/crud.py`, `app/routers/entities.py` |
| 3+ table JOIN | `app/queries.py::character_roster` → `GET /api/reports/character-roster` |
| VIEW | `vw_character_profile` (migration 0002), ORM-mapped → `GET /api/views/character-profiles` |
| STORED PROCEDURES | `sp_titan_lineage`, `sp_character_appearances` (migration 0002) → `/api/procs/...` |
| API endpoints | FastAPI, Swagger at `/docs` |
| EC: GUI CRUD | `app/static/` |
| EC: LLM questions | `POST /api/ask`, `app/llm.py`, "Ask the Wiki" tab |
| EC: online | Railway (`Dockerfile`, `railway.json`, `docs/deploy_railway.md`) |
| EC: 2000+ rows | 6,956 rows from the wiki API cache (`data/raw/`) |
| Slides | `presentation/AOT_DB_Final.pptx` |

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # add ANTHROPIC_API_KEY for Ask the Wiki
docker compose up -d                                    # MySQL 8 (aot / aotpass, read-only user aot_ro created automatically)
alembic upgrade head                                    # tables, constraints, indexes, view, procedures
python scripts/seed_lookup.py && python scripts/import_wiki.py   # offline, from data/raw/
uvicorn app.main:app --reload                           # GUI at http://localhost:8000, API docs at /docs
pytest                                                  # smoke tests (CRUD, join, view, procs, constraints)
```

`scripts/fetch_wiki.py` re-downloads the wiki (cached, polite); normal runs never touch the network.
Docker is optional: any MySQL 8.0.16+ works (CHECK constraints are enforced from 8.0.16).
Regenerate the ERD with `python scripts/gen_drawio.py` (+ `node scripts/render_erd.js` for the PNG).

## Endpoints (see `/docs`)

- `GET|POST /api/characters`, `GET|PUT|DELETE /api/characters/{id}`: same for `/api/organizations`, `/api/episodes`, `/api/memberships` (pagination `limit/offset`, search `q`)
- Read-only: `/api/species`, `/ranks`, `/relationship-types`, `/locations`, `/titans`, `/seasons`, `/volumes`, `/chapters`, `/voice-actors`, `/characters/{id}/relationships`, `/stats`
- `GET /api/reports/character-roster`: 7-table JOIN with filters
- `GET /api/views/character-profiles`: the view
- `GET /api/procs/titan-lineage/{titan_name}`, `GET /api/procs/character-appearances/{id}`: stored procedures
- `POST /api/ask`: LLM question answered only from the database (read-only DB user, sqlglot SELECT-only validation, LIMIT 200, 5 s timeout, 10 req/min/IP)
- CHECK/UNIQUE violations return HTTP 400 with a readable message.

## ERD

![ERD](docs/erd.png)

```mermaid
erDiagram
    locations ||--o{ locations : "parent_location_id"
    organizations ||--o{ organizations : "parent_org_id"
    volumes ||--|{ chapters : "volume_id"
    locations ||--o{ characters : "birthplace_location_id"
    species ||--o{ characters : "species_id"
    seasons ||--|{ episodes : "season_id"
    characters ||--|{ character_chapter_appearances : "character_id"
    chapters ||--|{ character_chapter_appearances : "chapter_id"
    characters ||--|{ character_episode_appearances : "character_id"
    episodes ||--|{ character_episode_appearances : "episode_id"
    characters ||--|{ character_organizations : "character_id"
    organizations ||--|{ character_organizations : "organization_id"
    ranks ||--o{ character_organizations : "rank_id"
    characters ||--|{ character_relationships : "character_id"
    characters ||--|{ character_relationships : "related_character_id"
    relationship_types ||--|{ character_relationships : "relationship_type_id"
    characters ||--|{ character_voice_actors : "character_id"
    voice_actors ||--|{ character_voice_actors : "voice_actor_id"
    nine_titans ||--|{ titan_inheritances : "titan_id"
    characters ||--|{ titan_inheritances : "character_id"
    locations {
        int id PK
        varchar name UQ
        varchar location_type
        varchar status
        int parent_location_id FK
        varchar wiki_url
    }
    nine_titans {
        int id PK
        varchar name UQ
        varchar abilities
        int height_cm
        varchar wiki_url
    }
    organizations {
        int id PK
        varchar name UQ
        int parent_org_id FK
        varchar wiki_url
        varchar short_description
    }
    ranks {
        int id PK
        varchar name UQ
    }
    relationship_types {
        int id PK
        varchar name UQ
    }
    seasons {
        int id PK
        int number UQ
        varchar title
        int year
    }
    species {
        int id PK
        varchar name UQ
        varchar wiki_url
    }
    voice_actors {
        int id PK
        varchar name UQ
        varchar language UQ
    }
    volumes {
        int id PK
        int number UQ
        date first_chapter_date
    }
    chapters {
        int id PK
        int volume_id FK
        int chapter_number UQ
        int number_in_volume
        varchar title
        date release_date
        varchar wiki_url
    }
    characters {
        int id PK
        varchar name
        varchar slug UQ
        varchar gender
        varchar status
        int height_cm
        int birth_month
        int birth_day
        int birthplace_location_id FK
        int species_id FK
        varchar wiki_url
        varchar short_description
    }
    episodes {
        int id PK
        int season_id FK,UQ
        int episode_number UQ
        int overall_number UQ
        varchar title
        date air_date
        varchar wiki_url
    }
    character_chapter_appearances {
        int character_id PK
        int chapter_id PK
    }
    character_episode_appearances {
        int character_id PK
        int episode_id PK
    }
    character_organizations {
        int id PK
        int character_id FK,UQ
        int organization_id FK,UQ
        int rank_id FK
        boolean is_current UQ
        varchar notes
    }
    character_relationships {
        int id PK
        int character_id FK,UQ
        int related_character_id FK,UQ
        int relationship_type_id FK,UQ
    }
    character_voice_actors {
        int character_id PK
        int voice_actor_id PK
    }
    titan_inheritances {
        int id PK
        int titan_id FK,UQ
        int character_id FK
        int inheritance_order UQ
        boolean is_current
    }
```

## Attribution

Data comes from the [Attack on Titan Wiki](https://attackontitan.fandom.com) on Fandom, available under
[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Each row links back to its wiki page (`wiki_url`).
We store structured facts and at most a one-sentence description per record. This is a student project, not affiliated with the
franchise or its rights holders; the GUI uses no franchise art or logos.
