"""view vw_character_profile + stored procedures

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

VIEW = """
CREATE VIEW vw_character_profile AS
SELECT
    c.id   AS character_id,
    c.name AS name,
    c.slug AS slug,
    c.gender AS gender,
    c.status AS status,
    s.name AS species,
    l.name AS birthplace,
    o.name AS primary_organization,
    r.name AS primary_rank,
    (SELECT GROUP_CONCAT(nt.name ORDER BY ti.inheritance_order SEPARATOR ', ')
       FROM titan_inheritances ti
       JOIN nine_titans nt ON nt.id = ti.titan_id
      WHERE ti.character_id = c.id) AS titans_held,
    (SELECT COUNT(*) FROM character_episode_appearances cea WHERE cea.character_id = c.id) AS episode_appearances,
    (SELECT COUNT(*) FROM character_chapter_appearances cca WHERE cca.character_id = c.id) AS chapter_appearances
FROM characters c
LEFT JOIN species   s ON s.id = c.species_id
LEFT JOIN locations l ON l.id = c.birthplace_location_id
LEFT JOIN character_organizations co ON co.id = (
        SELECT co2.id FROM character_organizations co2
         WHERE co2.character_id = c.id
         ORDER BY co2.is_current DESC, co2.id
         LIMIT 1)
LEFT JOIN organizations o ON o.id = co.organization_id
LEFT JOIN ranks         r ON r.id = co.rank_id
"""

SP_TITAN_LINEAGE = """
CREATE PROCEDURE sp_titan_lineage(IN p_titan_name VARCHAR(100))
BEGIN
    SELECT ti.inheritance_order,
           c.id   AS character_id,
           c.name AS character_name,
           c.status AS character_status,
           ti.is_current,
           o.name AS organization,
           r.name AS rank_name
      FROM nine_titans nt
      JOIN titan_inheritances ti ON ti.titan_id = nt.id
      JOIN characters c          ON c.id = ti.character_id
      LEFT JOIN character_organizations co ON co.id = (
              SELECT co2.id FROM character_organizations co2
               WHERE co2.character_id = c.id
               ORDER BY co2.is_current DESC, co2.id LIMIT 1)
      LEFT JOIN organizations o ON o.id = co.organization_id
      LEFT JOIN ranks r         ON r.id = co.rank_id
     WHERE nt.name = p_titan_name
     ORDER BY ti.inheritance_order;
END
"""

SP_CHARACTER_APPEARANCES = """
CREATE PROCEDURE sp_character_appearances(IN p_character_id INT)
BEGIN
    -- result set 1: episodes with season
    SELECT 'episode' AS kind, se.number AS season_or_volume, e.episode_number AS number,
           e.title AS title, e.air_date AS release_date
      FROM character_episode_appearances cea
      JOIN episodes e  ON e.id = cea.episode_id
      JOIN seasons se  ON se.id = e.season_id
     WHERE cea.character_id = p_character_id
     ORDER BY se.number, e.episode_number;
    -- result set 2: chapters with volume
    SELECT 'chapter' AS kind, v.number AS season_or_volume, ch.chapter_number AS number,
           ch.title AS title, ch.release_date AS release_date
      FROM character_chapter_appearances cca
      JOIN chapters ch ON ch.id = cca.chapter_id
      JOIN volumes v   ON v.id = ch.volume_id
     WHERE cca.character_id = p_character_id
     ORDER BY ch.chapter_number;
END
"""


def upgrade() -> None:
    op.execute(VIEW)
    op.execute(SP_TITAN_LINEAGE)
    op.execute(SP_CHARACTER_APPEARANCES)


def downgrade() -> None:
    op.execute("DROP PROCEDURE IF EXISTS sp_character_appearances")
    op.execute("DROP PROCEDURE IF EXISTS sp_titan_lineage")
    op.execute("DROP VIEW IF EXISTS vw_character_profile")
