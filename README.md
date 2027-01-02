# Premier League: Promoted Club Survival

What does a promoted club's season look like at the halfway point? This project compares the first 19 league games with the last 19 for 30 promoted club-seasons, from 2016/17 to 2025/26. It uses Python and SQL, and produces a CSV and a three-chart report.

## What the results show

- 14 of 30 promoted club-seasons ended with the club staying in the Premier League; 16 went down.
- The median points from the first 19 games were 22.5 for clubs that stayed and 12.5 for clubs that went down.
- All three promoted clubs stayed in 2017/18 and 2022/23. All three went down in 2023/24 and 2024/25. In 2025/26, Leeds and Sunderland stayed, while Burnley went down.

![Promoted club survival report](examples/survival.png)

The sample is small. First-half results are only one part of the story; this is not a model predicting relegation or proof that a particular points target guarantees safety.

## Run it

Requires Python 3.10+ and Matplotlib. SQLite is included with Python. The data snapshots are part of the repository, so the analysis runs offline once Matplotlib is installed.

```bash
python -m pip install -r requirements.txt
python survival.py
python -m unittest discover -s tests -v
```

The script writes `output/club_seasons.csv` and `output/survival.png`. To look at only the 2022/23 to 2025/26 seasons:

```bash
python survival.py --start 2022 --end 2025 --out recent
```

The example report and CSV are in [examples](examples/). The CSV can also be imported into Power BI or Excel.

## How it works

1. Read each season's clubs and match results. A club present in one season but not the previous season is treated as newly promoted. Names are matched after removing a trailing FC or AFC suffix.
2. Turn each match into one row per team. The SQL query numbers a club's games in actual date order, then sums points in games 1–19 and 20–38 (3 for a win, 1 for a draw, 0 for a loss).
3. A promoted club is considered to have stayed up if it appears in the following season's schedule. This avoids guessing league position from points, which can be affected by official deductions and tie-break rules.
4. Check the source file hashes, the full 380-fixture schedule, unique home/away matchups and complete results for each season analysed. A separate Python test checks every SQL result directly against the source matches.

The opening 19 games are not necessarily the first 19 matchweeks because rearranged matches can change the order. Points here are earned on the pitch, not an official table total after deductions. The current 2026/27 season is used only to identify which clubs stayed up the previous season; none of its match results are used.

## Data

- [OpenFootball football.json](https://github.com/openfootball/football.json) (CC0 public domain). Original JSON files are pinned to commit [d2e7f3a](https://github.com/openfootball/football.json/tree/d2e7f3a19cc33c927bc094a6206e6251475cfa20). Sources and hashes are in [data/manifest.json](data/manifest.json); the upstream data licence is in [data/LICENSE.md](data/LICENSE.md).
- Official Premier League references: [2025/26 clubs](https://www.premierleague.com/en/news/4322828/202526-season-begins-as-change-to-new-campaign-is-formalised), [2026/27 clubs](https://www.premierleague.com/en/news/4673099/the-202627-premier-league-season-officially-starts), [Sunderland's 2025/26 season](https://www.premierleague.com/en/news/4670840/how-sunderland-had-one-of-the-best-promoted-campaigns-ever), and [promoted club outcomes](https://www.premierleague.com/en/news/4406279/premier-league-season-review-what-we-have-learned-so-far-after-matchweek-3-in-2025-26). These serve as checks on the historical examples, rather than inputs to the calculations.

Prepared with AI-assisted coding and independently checked against the open data. The results are descriptive and can be reproduced using the files above.

## Explore a full season, match by match

The halfway tally is useful, but a club can reach it in very different ways. The season explorer lets you compare any three of the 30 promoted club-seasons from the report. [Open the interactive dashboard](https://haroonsidheekhi.github.io/promoted-club-survival/) in your browser, with no sign-in or download. You can also [download the offline HTML version](examples/season-explorer.html) and open it locally; it needs no internet connection.

Choose the teams and move the match slider to compare points, wins, draws, losses, goal difference and the last opponent at the same stage of a season. Switch the chart between cumulative points and goal difference. The default compares the three clubs in the sample that all had 18 points after 19 matches; the match paths show how they reached 44, 35 and 28 points respectively.

To rebuild the explorer from the same checked data:

```bash
python season_explorer.py
```

This creates `output/season-explorer.html`. The hosted page (`docs/index.html`) and offline example use the same HTML; when refreshing them, copy the generated HTML to both locations and run the tests. The script also writes a [match-by-match CSV](examples/match_paths.csv) with 1,140 team-match rows. The CSV can also be used for further analysis in Python, SQL or Power BI. It records actual match order, opponent, home/away, goals, result and cumulative match-earned points. Final survival status is retrospective, not information known at the selected match. The original report and its calculations are unchanged.
