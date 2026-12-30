import csv
import json
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from statistics import median
import survival


class SurvivalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = survival.analyse()
        cls.by_key = {(r["season"],r["club"]):r for r in cls.rows}

    def test_complete_panel(self):
        self.assertEqual(len(self.rows), 30)
        self.assertEqual(Counter(r["season"] for r in self.rows),
                         {y:3 for y in range(2016,2026)})
        self.assertTrue(all(r["played"]==38 for r in self.rows))

    def test_points_add_up(self):
        for r in self.rows:
            self.assertEqual(r["first_19_points"]+r["last_19_points"],r["total_earned_points"])
            self.assertTrue(0<=r["first_19_points"]<=57)
            self.assertTrue(0<=r["last_19_points"]<=57)

    def test_independent_python_calculation(self):
        # Independent direct walk of raw records, not the production SQL or loader.
        def name(s):
            for suffix in (" FC"," AFC"):
                if s.endswith(suffix):
                    return s[:-len(suffix)]
            return s
        all_matches = {
            y:json.loads((survival.ROOT/"data"/f"{y}-{str(y+1)[-2:]}.json").read_text())["matches"]
            for y in range(2015,2027)
        }
        rosters = {y:{name(m[k]) for m in ms for k in ("team1","team2")}
                   for y,ms in all_matches.items()}
        for y in range(2016,2026):
            added = rosters[y]-rosters[y-1]
            self.assertEqual({r["club"] for r in self.rows if r["season"]==y},added)
            for club in added:
                games=[]
                for m in all_matches[y]:
                    home,away=name(m["team1"]),name(m["team2"])
                    if club not in (home,away): continue
                    score=m["score"]
                    h,a=(score["ft"] if isinstance(score,dict) else score)
                    gf,ga=(h,a) if club==home else (a,h)
                    games.append((m["date"],gf,ga,club==home))
                games.sort()
                first,last=games[:19],games[19:]
                points=lambda ms:3*sum(gf>ga for _,gf,ga,_ in ms)+sum(gf==ga for _,gf,ga,_ in ms)
                r=self.by_key[(y,club)]
                self.assertEqual((r["first_19_points"],r["last_19_points"],r["total_earned_points"]),
                                 (points(first),points(last),points(games)))
                self.assertEqual(r["first_19_goals_for"],sum(gf for _,gf,_,_ in first))
                self.assertEqual(r["first_19_goals_against"],sum(ga for _,_,ga,_ in first))
                self.assertEqual(r["first_19_home_games"],sum(h for *_,h in first))
                self.assertEqual(bool(r["stayed"]),club in rosters[y+1])

    def test_source_format(self):
        self.assertEqual(survival.full_time({"score":{"ft":[2,1],"ht":[0,0]}}),(2,1))
        self.assertEqual(survival.full_time({"score":[0,0]}),(0,0))
        for bad in (None, {"ht":[0,0]}, [1], [True,1], [-1,3]):
            with self.assertRaises(ValueError): survival.full_time({"score":bad})

    def test_names(self):
        self.assertEqual(survival.club_name("Hull City AFC"),"Hull City")
        self.assertEqual(survival.club_name("Hull City"),"Hull City")
        self.assertEqual(survival.club_name("AFC Bournemouth"),"AFC Bournemouth")

    def test_historical_crosschecks(self):
        # Official league confirmations referenced in README.
        for y in [2023,2024]:
            self.assertEqual(sum(r["stayed"] for r in self.rows if r["season"]==y),0)
        self.assertEqual(sum(r["stayed"] for r in self.rows if r["season"]==2022),3)
        latest={r["club"]:r for r in self.rows if r["season"]==2025}
        self.assertEqual({k:v["stayed"] for k,v in latest.items()},
                         {"Leeds United":1,"Sunderland":1,"Burnley":0})
        self.assertEqual(latest["Sunderland"]["total_earned_points"],54)

    def test_expected_summary(self):
        kept=[r["first_19_points"] for r in self.rows if r["stayed"]]
        gone=[r["first_19_points"] for r in self.rows if not r["stayed"]]
        self.assertEqual((len(kept), len(gone)),(14,16))
        self.assertEqual((median(kept),median(gone)),(22.5,12.5))

    def test_season_bounds(self):
        self.assertEqual(survival.analyse(start=2022,end=2022),
                         [r for r in self.rows if r["season"]==2022])
        for start,end in [(2015,2020),(2024,2026),(2024,2023)]:
            with self.assertRaises(ValueError): survival.analyse(start=start,end=end)

    def test_membership_only_for_current_season(self):
        clubs,records=survival.load_season(survival.ROOT/"data",2026,False)
        self.assertEqual(len(clubs),20)
        self.assertEqual(records,[])
        with self.assertRaises(ValueError):
            survival.load_season(survival.ROOT/"data",2026,True)

    def test_source_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"data"
            shutil.copytree(survival.ROOT/"data",target)
            f=target/"2016-17.json"
            f.write_bytes(f.read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError,"checksum mismatch"):
                survival.verify_manifest(target)

    def test_duplicate_fixture_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"2016-17.json"
            payload=json.loads((survival.ROOT/"data"/p.name).read_text())
            payload["matches"][1]=payload["matches"][0]
            p.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError,"Duplicate"):
                survival.load_season(p.parent,2016,True)

    def test_export_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"club_seasons.csv"
            survival.export_csv(self.rows,p)
            with p.open() as f: saved=list(csv.DictReader(f))
            self.assertEqual(len(saved),30)
            self.assertEqual(saved[0]["club"],self.rows[0]["club"])


if __name__ == "__main__":
    unittest.main()
