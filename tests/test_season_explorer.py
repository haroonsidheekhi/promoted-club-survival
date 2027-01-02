import csv
import json
import tempfile
import unittest
from pathlib import Path

from season_explorer import build_paths, export
from survival import ROOT, analyse


class SeasonExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = build_paths()
        cls.lookup = {(p["season"], p["club"]): p for p in cls.paths}

    def test_complete_unique_paths(self):
        self.assertEqual(len(self.paths), 30)
        self.assertEqual(len(self.lookup), 30)
        self.assertEqual(sum(len(p["matches"]) for p in self.paths), 1140)
        self.assertEqual(sum(p["stayed"] for p in self.paths), 14)

    def test_all_rows_against_raw_results(self):
        """Independently derive each match and cumulatives from the raw JSON."""
        for p in self.paths:
            raw = json.loads((ROOT / "data" / f"{p['season']}-{str(p['season']+1)[-2:]}.json").read_text())["matches"]
            def norm(s):
                s = s.strip()
                return s[:-3] if s.endswith(" FC") else s[:-4] if s.endswith(" AFC") else s
            expected = []
            for m in raw:
                h, a = norm(m["team1"]), norm(m["team2"])
                if p["club"] not in (h, a): continue
                ft = m["score"]["ft"] if isinstance(m["score"], dict) else m["score"]
                opp, venue, gf, ga = (a, "H", *ft) if h == p["club"] else (h, "A", ft[1], ft[0])
                expected.append((m["date"], opp, venue, gf, ga))
            expected.sort()
            self.assertEqual(len(expected), 38)
            total = w = d = lost = scored = conceded = 0
            for i, ((day, opp, venue, gf, ga), r) in enumerate(zip(expected,p["matches"]),1):
                result = "W" if gf>ga else "D" if gf==ga else "L"
                pts = 3 if result=="W" else 1 if result=="D" else 0
                total += pts; w += result=="W"; d += result=="D"; lost += result=="L"
                scored += gf; conceded += ga
                self.assertEqual((r["date"],r["opponent"],r["venue"],r["goals_for"],r["goals_against"]),
                                 (day,opp,venue,gf,ga))
                self.assertEqual((r["match"],r["result"],r["match_points"],r["points"],r["wins"],r["draws"],r["losses"],r["goals_for_total"],r["goals_against_total"],r["goal_difference"]),
                                 (i,result,pts,total,w,d,lost,scored,conceded,scored-conceded))

    def test_original_summaries_unchanged(self):
        for s in analyse():
            p = self.lookup[(s["season"],s["club"])]
            a,b = p["matches"][18],p["matches"][-1]
            self.assertEqual((p["stayed"],a["points"],b["points"]-a["points"],b["points"],a["goals_for_total"],a["goals_against_total"]),
                             (s["stayed"],s["first_19_points"],s["last_19_points"],s["total_earned_points"],s["first_19_goals_for"],s["first_19_goals_against"]))

    def test_three_halfway_examples(self):
        cases = {(p["club"],p["season"]):(p["stayed"],p["matches"][-1]["points"])
                 for p in self.paths if p["matches"][18]["points"] == 18}
        self.assertEqual(cases,{("Newcastle United",2017):(1,44),("Aston Villa",2019):(1,35),("Middlesbrough",2016):(0,28)})

    def test_hosted_page_matches_offline_example(self):
        self.assertEqual((ROOT / "docs" / "index.html").read_bytes(),
                         (ROOT / "examples" / "season-explorer.html").read_bytes())

    def test_offline_exports_match_examples(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); export(self.paths,out)
            for name in ("match_paths.csv","season-explorer.html"):
                self.assertEqual((out/name).read_bytes(), (ROOT/"examples"/name).read_bytes(),name)
            with (out/"match_paths.csv").open() as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),1140)
            self.assertEqual(len({(r["season"],r["club"],r["match"]) for r in rows}),1140)
            html = (out/"season-explorer.html").read_text()
            payload=html.split('<script id="path-data" type="application/json">',1)[1].split("</script>",1)[0]
            self.assertEqual(json.loads(payload),self.paths)
            self.assertNotIn("__PATH_DATA__",html)
            self.assertNotIn("<script src=",html)


if __name__=="__main__":
    unittest.main()
