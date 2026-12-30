"""Build a chronological promoted-club report from pinned OpenFootball snapshots."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIRST = 2016
LAST = 2025


def season_name(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def club_name(name: str) -> str:
    # Source names change over time, e.g. Hull City to Hull City AFC.
    return name.strip().removesuffix(" FC").removesuffix(" AFC")


def full_time(match: dict) -> tuple[int, int]:
    score = match.get("score")
    if isinstance(score, dict):
        score = score.get("ft")
    if not isinstance(score, list) or len(score) != 2 or any(
        type(x) is not int or x < 0 for x in score
    ):
        raise ValueError(f"Missing or malformed full-time score: {match.get('date')}")
    return tuple(score)


def load_season(data_dir: Path, year: int, require_results: bool):
    path = data_dir / f"{season_name(year)}.json"
    records = json.loads(path.read_text(encoding="utf-8"))["matches"]
    fixtures = []
    clubs = set()
    seen = set()
    club_dates = set()
    home_counts, away_counts = Counter(), Counter()
    for match in records:
        home, away = (club_name(match[key]) for key in ("team1", "team2"))
        day = date.fromisoformat(match["date"]).isoformat()
        if home == away or (home, away) in seen:
            raise ValueError(f"Duplicate or invalid fixture in {year}: {home} vs {away}")
        seen.add((home, away))
        clubs.update((home, away))
        home_counts[home] += 1
        away_counts[away] += 1
        if require_results:
            if (home, day) in club_dates or (away, day) in club_dates:
                raise ValueError(f"A club played twice on the same date in {year}")
            club_dates.update(((home, day), (away, day)))
            fg, ag = full_time(match)
            fixtures.append((year, day, home, away, fg, ag))
    if len(clubs) != 20 or len(seen) != 380 or any(
        home_counts[c] != 19 or away_counts[c] != 19 for c in clubs
    ):
        raise ValueError(f"Incomplete or inconsistent season roster/schedule: {year}")
    return clubs, fixtures


def verify_manifest(data_dir: Path) -> None:
    manifest = json.loads((data_dir / "manifest.json").read_text())
    expected_names = {f"{season_name(y)}.json" for y in range(FIRST - 1, LAST + 2)}
    if set(manifest["sha256"]) != expected_names:
        raise ValueError("Snapshot list is incomplete or unexpected")
    for name, expected in manifest["sha256"].items():
        actual = hashlib.sha256((data_dir / name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Snapshot checksum mismatch: {name}")


def analyse(data_dir: Path = ROOT / "data", start: int = FIRST, end: int = LAST):
    if not FIRST <= start <= end <= LAST:
        raise ValueError(f"Select a completed season from {FIRST} to {LAST}")
    verify_manifest(data_dir)
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE roster (season INTEGER, club TEXT, PRIMARY KEY(season, club));
            CREATE TABLE matches (season INTEGER, date TEXT, home TEXT, away TEXT,
                                  home_goals INTEGER, away_goals INTEGER,
                                  PRIMARY KEY(season, home, away));
        """)
        prev_clubs = None
        for year in range(start - 1, end + 2):
            clubs, fixtures = load_season(data_dir, year, start <= year <= end)
            if prev_clubs is not None and (
                len(clubs - prev_clubs) != 3 or len(prev_clubs - clubs) != 3
            ):
                raise ValueError(f"Expected three promoted/relegated clubs for {year}")
            prev_clubs = clubs
            db.executemany("INSERT INTO roster VALUES (?,?)", [(year, c) for c in sorted(clubs)])
            db.executemany("INSERT INTO matches VALUES (?,?,?,?,?,?)", fixtures)
        rows = [dict(r) for r in db.execute((ROOT / "survival.sql").read_text(),
                                           {"start": start, "end": end})]
    if len(rows) != (end - start + 1) * 3 or any(r["played"] != 38 for r in rows):
        raise ValueError("Unexpected number of promoted club-seasons or played games")
    return rows


def export_csv(rows, out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        fields = list(rows[0])
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def render(rows, out: Path):
    """A fixed report; no interactive controls and no prediction."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    from statistics import median

    colors = {1: "#147D75", 0: "#C5633B"}
    years = sorted({r["season"] for r in rows})
    kept = [r for r in rows if r["stayed"]]
    gone = [r for r in rows if not r["stayed"]]
    fig = plt.figure(figsize=(12, 8.2), facecolor="#F7F8F6")
    gs = fig.add_gridspec(2, 2, left=.09, right=.95, top=.77, bottom=.12,
                          wspace=.35, hspace=.40, height_ratios=[1.2,1])
    ax = fig.add_subplot(gs[0, 0]); bx = fig.add_subplot(gs[0, 1])
    cx = fig.add_subplot(gs[1, :])
    for panel in (ax, bx, cx):
        panel.set_facecolor("#F7F8F6")
        panel.spines[["top", "right"]].set_visible(False)
        panel.grid(axis="y", alpha=.18, zorder=0)

    # Every club-season: opening vs closing half. Draw overlaps with a count.
    limit = max(max(r["first_19_points"], r["last_19_points"]) for r in rows) + 4
    ax.plot([0,limit],[0,limit],color="#AAB4B3",ls="--",lw=1)
    for status, label in [(1, "Stayed"), (0, "Went down")]:
        pair_counts = Counter((r["first_19_points"],r["last_19_points"])
                              for r in rows if r["stayed"] == status)
        for j, ((x, y), n) in enumerate(sorted(pair_counts.items())):
            ax.scatter(x, y, s=48*n, color=colors[status], alpha=.8,
                       marker="o" if status else "D", edgecolor="#F7F8F6",
                       linewidth=.7, zorder=3, label=label if j == 0 else None)
            if n > 1:
                ax.annotate(str(n),(x,y),xytext=(4,4),textcoords="offset points",fontsize=8)
    ax.set(xlim=(0,limit),ylim=(0,limit),xlabel="Points in first 19 games",
           ylabel="Points in last 19 games")
    ax.set_title("Opening half vs closing half",loc="left",fontweight="bold",fontsize=12)
    ax.legend(loc="upper left",frameon=False,fontsize=9)

    # Medians, with every individual opening-half tally.
    for i, (subset, status, label) in enumerate([(gone, 0, "Went down"), (kept, 1, "Stayed")]):
        valu = sorted(r["first_19_points"] for r in subset)
        for v, n in Counter(valu).items():
            offsets = [(k-(n-1)/2)*.045 for k in range(n)]
            bx.scatter([v]*n,[i+o for o in offsets],s=48,color=colors[status],alpha=.8,
                       edgecolor="#F7F8F6",linewidth=.6)
        if valu:
            med = median(valu)
            bx.vlines(med,i-.23,i+.23,color="#223134",linewidth=3)
            bx.text(med,i+.31,f"Median {med:g}",ha="center",fontsize=9,color="#223134")
    bx.set(yticks=[0,1],yticklabels=["Went down","Stayed"],ylim=(-.45,1.5),
           xlim=(0,limit),xlabel="Points in first 19 games")
    bx.set_title("How many points by game 19?",loc="left",fontweight="bold",fontsize=12)
    bx.grid(axis="x",alpha=.18); bx.grid(axis="y",visible=False)

    stay_counts = [sum(r["stayed"] for r in rows if r["season"] == year) for year in years]
    cx.bar(range(len(years)),stay_counts,color=colors[1],width=.7,label="Stayed")
    cx.bar(range(len(years)),[3-n for n in stay_counts],bottom=stay_counts,
           color=colors[0],width=.7,label="Went down")
    for i,n in enumerate(stay_counts):
        if n: cx.text(i,n/2,str(n),ha="center",va="center",color="white",fontweight="bold")
        if n<3: cx.text(i,n+(3-n)/2,str(3-n),ha="center",va="center",color="white",fontweight="bold")
    cx.set(ylim=(0,3.2),xticks=list(range(len(years))),
           xticklabels=[season_name(y)[2:] for y in years],ylabel="Promoted clubs")
    cx.yaxis.set_major_locator(MaxNLocator(integer=True))
    cx.set_title("Survival by promotion season",loc="left",fontweight="bold",fontsize=12)
    fig.text(.09,.935,"PREMIER LEAGUE  /  PROMOTED CLUBS",fontsize=11,weight="bold",color="#147D75")
    fig.text(.09,.873,"What separates promoted clubs by game 19?",fontsize=24,fontweight="bold",color="#223134")
    fig.text(.09,.824,f"{len(rows)} club-seasons  •  {len(kept)} stayed up  •  {len(gone)} went down  •  {season_name(years[0])} to {season_name(years[-1])}",
             fontsize=12,color="#445C5E")
    fig.text(.09,.049,"Source: OpenFootball (CC0). Match-earned points; deductions not applied.",fontsize=9,color="#445C5E")
    fig.text(.09,.028,"Next-season membership identifies survival. Descriptive comparison, not a prediction.",fontsize=9,color="#445C5E")
    out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(out,dpi=170,facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=FIRST, help="First season start year")
    parser.add_argument("--end", type=int, default=LAST, help="Last season start year")
    parser.add_argument("--out", type=Path, default=ROOT / "output")
    args = parser.parse_args()
    rows = analyse(start=args.start,end=args.end)
    export_csv(rows,args.out / "club_seasons.csv")
    render(rows,args.out / "survival.png")
    n=sum(r["stayed"] for r in rows)
    print(f"{len(rows)} promoted club-seasons; {n} stayed up; {len(rows)-n} went down.")
    print(f"CSV and chart written to {args.out}")


if __name__ == "__main__":
    main()
