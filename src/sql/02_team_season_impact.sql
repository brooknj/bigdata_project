-- Final dataset: one row per team x regular season
-- Team offence / defence = possession-weighted mean RAPTOR x 5 (5 players on court)
CREATE OR REPLACE TABLE team_season_impact AS
SELECT
    season,
    team,
    SUM(poss)                                         AS poss,
    5 * SUM(raptor_offense * poss) / SUM(poss)        AS team_off,
    5 * SUM(raptor_defense * poss) / SUM(poss)        AS team_def,
    5 * SUM(raptor_total   * poss) / SUM(poss)        AS team_net,
    SUM(war_reg_season)                               AS team_war,
    COUNT(*)                                          AS n_players
FROM team_stints
WHERE season_type = 'RS'
GROUP BY season, team;

-- Answer to the research question, per season
CREATE OR REPLACE TABLE season_summary AS
SELECT
    season,
    COUNT(*)                          AS n_teams,
    stddev_samp(team_off)             AS sd_off,
    stddev_samp(team_def)             AS sd_def,
    corr(team_off, team_war)          AS r_off_war,
    corr(team_def, team_war)          AS r_def_war,
    arg_max(team, team_war)           AS top_team_by_war
FROM team_season_impact
GROUP BY season
ORDER BY season;
