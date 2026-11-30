-- Read-only account used by the "Ask the Wiki" LLM feature (SELECT only).
CREATE USER IF NOT EXISTS 'aot_ro'@'%' IDENTIFIED BY 'aotropass';
GRANT SELECT ON aot_wiki.* TO 'aot_ro'@'%';
FLUSH PRIVILEGES;
