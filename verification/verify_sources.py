"""Verify data/matches.csv.  Run from the project folder:  python verification/verify_sources.py
 1. Structure: every completed season has the right teams and games per team, no duplicate fixtures.
 2. Outcome check: relegated teams computed from the results == an independent published list (34 seasons).
 3. Cross-source check (needs internet): 2000-01..2020-21 results in matches.csv (footballcsv) vs openfootball, match by match.
"""
import re, sys, urllib.request
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import config as C, analysis as A, update_data as U

m = pd.read_csv(C.DATA / "matches.csv")
print("1. structure:", U.validate(m[m.season != C.CURRENT_SEASON], "none") or "OK")

ts = A.build_team_seasons(m); fin = ts[ts.relegated.notna()].drop_duplicates(["season", "team"])
bad = 0
for line in (Path(__file__).parent / "external_relegated_nbcsports.txt").read_text().splitlines():
    s, t = line.split(": "); ext = {x.strip() for x in t.split(",")}
    mine = set(fin[(fin.season == s) & (fin.relegated == True)].team)
    if ext != mine: bad += 1; print("   MISMATCH", s, "external-only:", ext - mine, "mine-only:", mine - ext)
print(f"2. relegated teams vs independent list: {bad} mismatches in {fin.season.nunique()} seasons")

# 4. Hand-check: full 1996-97 final table (P W D L GF GA Pts) vs RSSSF (rsssf.org/tablese/eng97.html)
t = ts[ts.season == "1996-97"].groupby("team").agg(P=("game", "max"), W=("pts", lambda x: (x == 3).sum()), D=("pts", lambda x: (x == 1).sum()),
        L=("pts", lambda x: (x == 0).sum()), GF=("gf", "sum"), GA=("ga", "sum"), Pts=("final_pts", "first"))
d4 = 0
for l in (Path(__file__).parent / "rsssf_1996-97_table.txt").read_text().splitlines():
    p = l.split(); name, v = " ".join(p[:-7]), list(map(int, p[-7:]))
    if list(map(int, t.loc[name])) != v: d4 += 1; print("   DIFF", name, v, list(t.loc[name]))
print(f"4. 1996-97 final table vs RSSSF: {d4} differences in 20 teams")
# 5. Spot facts from published sources
f = fin.set_index(["season", "team"]).final_pts
facts = {("2007-08", "Derby County"): 11, ("2025-26", "West Ham United"): 39, ("2023-24", "Everton"): 40,
         ("2023-24", "Nottingham Forest"): 32, ("2023-24", "Luton Town"): 26, ("2009-10", "Portsmouth"): 19}
print("5. spot facts:", {k: ("OK" if f[k] == v else f"MISMATCH {f[k]}!={v}") for k, v in facts.items()})

def parse_of(text):
    rows = []
    for l in text.splitlines():
        g = re.match(r"^\s+(?:\d\d:\d\d\s+)?(.+?)\s+v\s+(.+?)\s+(\d+)-(\d+)\s*(?:\(|$)", l) 
        if g: rows.append((C.clean_team(g[1]), C.clean_team(g[2]), int(g[3]), int(g[4]))); continue
        g = re.match(r"^\s+(?:\d\d:\d\d\s+)?(.+?)\s+(\d+)-(\d+)\s+(?:\(\d+-\d+\)\s+)?(.+?)\s*$", l)
        if g and not l.strip().startswith("("): rows.append((C.clean_team(g[1]), C.clean_team(g[4]), int(g[2]), int(g[3])))
    return pd.DataFrame(rows, columns=["home", "away", "hg", "ag"])
tot = diff = 0
try:
    for y in range(2000, 2021):
        s = f"{y}-{(y + 1) % 100:02d}"
        url = f"https://raw.githubusercontent.com/openfootball/england/master/{s}/1-premierleague.txt"
        o = parse_of(urllib.request.urlopen(url, timeout=30).read().decode("utf-8"))
        a = m[m.season == s][["home", "away", "home_goals", "away_goals"]].rename(columns={"home_goals": "hg", "away_goals": "ag"})
        j = a.merge(o, on=["home", "away"], how="outer", suffixes=("_a", "_b"), indicator=True)
        d = j[(j._merge != "both") | (j.hg_a != j.hg_b) | (j.ag_a != j.ag_b)]; tot += len(a); diff += len(d)
        if len(d): print("   ", s, d.head(3).to_string())
    print(f"3. footballcsv vs openfootball 2000-01..2020-21: {tot} matches compared, {diff} differences")
except Exception as e:
    print("3. skipped (no internet):", e)
