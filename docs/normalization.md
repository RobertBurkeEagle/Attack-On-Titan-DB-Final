# Normalization (3NF)

Every table has a surrogate or composite primary key; every non-key column depends on
"the key, the whole key, and nothing but the key".

## Functional dependencies of the main entities

| Entity | Key | Dependencies |
|---|---|---|
| characters | id | id → name, slug, gender, status, height_cm, birth_month, birth_day, birthplace_location_id, species_id, wiki_url, short_description. Candidate key: slug (name is indexed via idx_characters_name but not unique: two wiki pages may share a title). |
| organizations | id | id → name, parent_org_id, wiki_url, short_description. Candidate key: name. |
| episodes | id | id → season_id, episode_number, overall_number, title, air_date, wiki_url. Candidate keys: (season_id, episode_number), overall_number. |
| chapters | id | id → volume_id, chapter_number, number_in_volume, title, release_date. Candidate key: chapter_number. |
| titan_inheritances | id | id → titan_id, character_id, inheritance_order, is_current. Candidate key: (titan_id, inheritance_order). |
| character_organizations | id | id → character_id, organization_id, rank_id, is_current, notes. Candidate key: (character_id, organization_id, is_current). |
| voice_actors | id | id → name, language. Candidate key: (name, language). |

## What was split out, and why

- **species, ranks, relationship_types**: repeated text values (`Human`, `Squad Captain`, `father`) moved into lookup tables.
  This removes update anomalies (renaming a rank touches one row) and makes the values referenceable by FK.
- **locations (self-FK)**: a birthplace was a free-text string. `locations` stores each place once, with `parent_location_id`
  for the hierarchy (district → wall). The parent is a property of the location, not of the character.
- **character_organizations**: the character↔organization relationship is many-to-many, and a rank belongs to the
  *membership* (rank in this organization), not to the character or the organization.
  Putting `rank` on `characters` would be a transitive/partial dependency. Current vs. former membership is kept as `is_current`.
- **nine_titans + titan_inheritances**: the power's own facts (abilities, height) depend on the titan only. Who held it and in which
  order depends on the (titan, inheritor) pair. A single table would repeat titan facts per inheritor.
- **seasons / episodes and volumes / chapters**: season facts (title, year) depend on the season, not on each episode; same for volume.
- **character_episode_appearances, character_chapter_appearances**: pure many-to-many junction tables with composite PKs; they carry no
  non-key attributes, so there is nothing to violate 2NF/3NF.
- **voice_actors + character_voice_actors**: `language` is functionally dependent on the voice actor (a person row is per language),
  so it lives in `voice_actors`, not in the junction table (which would make it a redundant, repeatable attribute).
- **character_relationships**: (character, related character, relationship type) with a CHECK forbidding self-relationships.

## Deliberate, documented simplifications

- `characters.species_id` stores the first-listed species (e.g. `Human` for "Human, Intelligent Titan"). A character with several species
  would need a junction table; the wiki field is mostly single-valued, so this was not worth an extra join.
- `volumes.first_chapter_date` is derived from the first chapter of the volume: the wiki has no volume pages with release dates.
- Birthdays are stored as `birth_month` + `birth_day` (the wiki gives no birth year), each with a CHECK range.
