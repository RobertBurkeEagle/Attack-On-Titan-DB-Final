-- CMSC 4323 demo script: paste into MySQL Workbench, run each block in order.
USE aot_wiki;

-- ========== 1. CONSTRAINTS ==========
-- CHECK violation (height must be 50..10000)  -> expect Error 3819
INSERT INTO characters (name, slug, status, height_cm) VALUES ('Demo Person', 'demo-person', 'Alive', 5);

-- UNIQUE violation (slug already exists)       -> expect Error 1062
INSERT INTO characters (name, slug, status) VALUES ('Eren Yeager Copy', 'eren-yeager', 'Alive');

-- CHECK violation (episode_number > 0)        -> expect Error 3819
INSERT INTO episodes (season_id, episode_number, title) VALUES (1, 0, 'Bad episode');

-- UNIQUE (season_id, episode_number)           -> expect Error 1062
INSERT INTO episodes (season_id, episode_number, title) VALUES (1, 1, 'Duplicate of S1E1');

-- CHECK (no self relationship)                 -> expect Error 3819
INSERT INTO character_relationships (character_id, related_character_id, relationship_type_id)
SELECT c.id, c.id, (SELECT MIN(id) FROM relationship_types) FROM characters c WHERE c.name = 'Eren Yeager';

-- ========== 2. INDEX ==========
SHOW INDEX FROM characters;
EXPLAIN SELECT * FROM characters WHERE name = 'Eren Yeager';          -- key: idx_characters_name (type ref)
EXPLAIN SELECT title FROM episodes WHERE air_date BETWEEN '2013-04-01' AND '2013-06-30';  -- idx_episode_air_date

-- ========== 3. JOIN (7 tables) ==========
SELECT c.name AS character_name, sp.name AS species, o.name AS organization, r.name AS rank_name, nt.name AS titan
FROM characters c
JOIN character_organizations co ON co.character_id = c.id
JOIN organizations o            ON o.id = co.organization_id
LEFT JOIN ranks r               ON r.id = co.rank_id
LEFT JOIN species sp            ON sp.id = c.species_id
LEFT JOIN titan_inheritances ti ON ti.character_id = c.id
LEFT JOIN nine_titans nt        ON nt.id = ti.titan_id
WHERE o.name = 'Survey Corps' AND co.is_current = 1
ORDER BY c.name LIMIT 20;

-- ========== 4. VIEW ==========
SELECT * FROM vw_character_profile ORDER BY episode_appearances DESC LIMIT 10;

-- ========== 5. STORED PROCEDURES ==========
CALL sp_titan_lineage('Attack Titan');
CALL sp_character_appearances((SELECT id FROM characters WHERE name = 'Levi Ackerman'));  -- two result sets

-- ========== 6. UPDATE ==========
SELECT id, name, status FROM characters WHERE name = 'Levi Ackerman';
UPDATE characters SET status = 'Deceased' WHERE name = 'Levi Ackerman';
SELECT id, name, status FROM characters WHERE name = 'Levi Ackerman';
UPDATE characters SET status = 'Alive' WHERE name = 'Levi Ackerman';   -- put it back
