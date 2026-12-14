-- Clean player x team x season x season_type rows
-- Rules (counts are logged by 02_pipeline.py):
--   R1 drop rows with mp = 0 (1 possession, ratings meaningless: up to +103)
--   R2 drop rows with NULL ratings
--   R3 flag low-sample rows (poss < 100); kept for team totals, excluded from player rankings
--   R4 one canonical name per player_id (latest season's spelling)
CREATE OR REPLACE TABLE team_stints AS
WITH raw AS (
    SELECT * FROM read_csv_auto('{raw_team}', header = true)
),
names AS (
    SELECT player_id, arg_max(player_name, season) AS player_name
    FROM raw GROUP BY player_id
)
SELECT
    r.player_id,
    n.player_name,
    r.season,
    r.season_type,
    r.team,
    r.poss,
    r.mp,
    r.raptor_offense,
    r.raptor_defense,
    r.raptor_total,
    r.war_reg_season,
    r.war_playoffs,
    r.war_total,
    r.poss < 100 AS low_sample
FROM raw r
JOIN names n USING (player_id)
WHERE r.mp > 0
  AND r.raptor_offense IS NOT NULL
  AND r.raptor_defense IS NOT NULL
  AND r.war_total IS NOT NULL;
