-- A club newly present in the league and its membership a season later.
WITH newcomers AS (
  SELECT r.season, r.club,
         EXISTS (SELECT 1 FROM roster n
                 WHERE n.season = r.season + 1 AND n.club = r.club) AS stayed
  FROM roster r
  WHERE r.season BETWEEN :start AND :end
    AND NOT EXISTS (SELECT 1 FROM roster p
                    WHERE p.season = r.season - 1 AND p.club = r.club)
), team_games AS (
  SELECT season, date, home AS club, away AS opponent,
         home_goals AS gf, away_goals AS ga, 'H' AS venue
  FROM matches
  UNION ALL
  SELECT season, date, away, home, away_goals, home_goals, 'A'
  FROM matches
), numbered AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY season, club ORDER BY date, opponent) AS game,
         CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END AS pts
  FROM team_games
), club_summary AS (
  SELECT season, club, COUNT(*) AS played,
         SUM(CASE WHEN game <= 19 THEN pts ELSE 0 END) AS first_19_points,
         SUM(CASE WHEN game > 19 THEN pts ELSE 0 END) AS last_19_points,
         SUM(pts) AS total_earned_points,
         SUM(CASE WHEN game <= 19 THEN gf ELSE 0 END) AS first_19_goals_for,
         SUM(CASE WHEN game <= 19 THEN ga ELSE 0 END) AS first_19_goals_against,
         SUM(CASE WHEN game <= 19 AND venue = 'H' THEN 1 ELSE 0 END) AS first_19_home_games
  FROM numbered
  GROUP BY season, club
)
SELECT n.season, n.club, n.stayed, s.played,
       s.first_19_points, s.last_19_points, s.total_earned_points,
       s.first_19_goals_for, s.first_19_goals_against, s.first_19_home_games
FROM newcomers n
JOIN club_summary s USING (season, club)
ORDER BY n.season, n.club;
