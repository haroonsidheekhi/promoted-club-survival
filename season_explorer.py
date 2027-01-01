"""Build an offline interactive comparison of historical promoted-club seasons."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from survival import ROOT, FIRST, LAST, analyse, load_season, season_name

FIELDS = ("season", "club", "stayed", "match", "date", "opponent", "venue",
          "goals_for", "goals_against", "result", "match_points",
          "points", "wins", "draws", "losses", "goals_for_total",
          "goals_against_total", "goal_difference")


def build_paths(data_dir: Path = ROOT / "data") -> list[dict]:
    """Re-use the verified newcomer/outcome logic and independently walk each fixture."""
    summaries = analyse(data_dir)
    matches = {year: load_season(data_dir, year, True)[1]
               for year in range(FIRST, LAST + 1)}
    paths = []
    for s in summaries:
        year, club = s["season"], s["club"]
        games = []
        for _, day, home, away, hg, ag in matches[year]:
            if club == home:
                games.append((day, away, "H", hg, ag))
            elif club == away:
                games.append((day, home, "A", ag, hg))
        games.sort()
        if len(games) != 38 or len({g[0] for g in games}) != 38:
            raise ValueError(f"Expected 38 distinct match dates for {club}, {year}")
        points = wins = draws = losses = gf = ga = 0
        timeline = []
        for number, (day, opponent, venue, scored, conceded) in enumerate(games, 1):
            result = "W" if scored > conceded else "D" if scored == conceded else "L"
            earned = {"W": 3, "D": 1, "L": 0}[result]
            points += earned
            wins += result == "W"; draws += result == "D"; losses += result == "L"
            gf += scored; ga += conceded
            row = dict(season=year, club=club, stayed=s["stayed"], match=number,
                       date=day, opponent=opponent, venue=venue, goals_for=scored,
                       goals_against=conceded, result=result, match_points=earned,
                       points=points, wins=wins, draws=draws, losses=losses,
                       goals_for_total=gf, goals_against_total=ga, goal_difference=gf-ga)
            timeline.append(row)
        halfway, final = timeline[18], timeline[-1]
        if (halfway["points"], final["points"] - halfway["points"], final["points"],
            halfway["goals_for_total"], halfway["goals_against_total"]) != (
            s["first_19_points"], s["last_19_points"], s["total_earned_points"],
            s["first_19_goals_for"], s["first_19_goals_against"]):
            raise ValueError(f"Match paths disagree with original summary for {club}, {year}")
        paths.append({"season": year, "club": club, "stayed": s["stayed"],
                      "label": f'{club} · {season_name(year).replace("-", "/")}',
                      "matches": timeline})
    return paths


def export(paths: list[dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "match_paths.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(row for path in paths for row in path["matches"])
    template = (ROOT / "explorer_template.html").read_text(encoding="utf-8")
    if template.count("__PATH_DATA__") != 1:
        raise ValueError("The HTML template must have exactly one data placeholder")
    payload = json.dumps(paths, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    (out / "season-explorer.html").write_text(template.replace("__PATH_DATA__", payload), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "output")
    args = parser.parse_args()
    paths = build_paths(args.data)
    export(paths, args.out)
    print(f"Created offline explorer: {len(paths)} club-seasons, {sum(len(p['matches']) for p in paths)} team-matches")


if __name__ == "__main__":
    main()
