#!/usr/bin/env python3
"""Football Lab - Stage 3 checks. Run from the repo root after build_data.py and build_targets.py:
   python analysis/check_stage3.py

Three groups:
  1. PINNED: numbers that must never change. A difference fails the run.
  2. STRUCTURE: rules that must hold after every rebuild, whatever the season count (lines never fall,
     counts add up, file fields agree). A difference fails the run.
  3. SNAPSHOT: numbers that grow or move as seasons are added (case counts, Top four and Title lines,
     safety levels). They are compared exactly only while the last finished season is SNAP_SEASON.
     After a season rollover they are printed as INFO and never fail the run; when you have looked at
     them, set SNAP_SEASON and the values below to the new season.
"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent / "data"
J = lambda n: json.loads((R / n).read_text(encoding="utf-8"))
lines = {l["n"]: l for l in J("epl_lines.json")["lines"]}
tg = J("epl_targets.json")
tgames = J("epl_teamgames.json")["seasons"]
meta = J("meta.json")["leagues"]["epl"]
cur = J("epl_current.json")
bad = []

def eq(label, got, want):
    ok = got == want
    print(("ok   " if ok else "FAIL ") + label, got, "" if ok else f"(wanted {want})")
    if not ok: bad.append(label)

# ---------- 1. PINNED (never change) ----------
print("== Pinned ==")
eq("no-return line at games 13, 16, 24", [lines[n]["no_return"] for n in (13, 16, 24)], [3, 8, 15])
eq("60% line at games 14, 16, 20, 24, 30", [lines[n]["line60"] for n in (14, 16, 20, 24, 30)], [11, 13, 17, 23, 30])
champ = {s: max(v["final_pts"] for v in t.values()) for s, t in tgames.items()}
low38 = min(v for s, v in champ.items() if len(next(iter(tgames[s].values()))["cum"]) == 38)
eq("lowest 38-game champion total", low38, 75)
eq("1996-97 champion", [k for k, v in tgames["1996-97"].items() if v["final_rank"] == 1], ["Manchester United"])

# ---------- 2. STRUCTURE (must hold after every rebuild) ----------
print("\n== Structure ==")
t4 = {l["n"]: l for l in tg["targets"]["top4"]["lines"]}
ti = {l["n"]: l for l in tg["targets"]["title"]["lines"]}
for name in ("top4", "title"):
    L = tg["targets"][name]["lines"]
    l60 = [l["line60"] for l in L if l["line60"] is not None]
    eq(name + " 60% line never falls", l60 == sorted(l60), True)
    eq(name + " floor is below the 60% line everywhere", all(l["floor"] < l["line60"] for l in L if l["line60"] is not None), True)
for name, d in tg["safety"].items():
    lv = [x["level"] for x in d["lines"] if x["level"] is not None]
    eq("safety " + name + " level never falls", lv == sorted(lv), True)
    eq("safety " + name + " counts at the level are consistent (k <= cases)", all(x["k"] <= x["cases"] for x in d["lines"]), True)
for n in (1, 14, 38):
    eq(f"cases at game {n} equal team-seasons with that many games", lines[n]["cases"],
       sum(1 for s in tgames.values() for v in s.values() if len(v["cum"]) >= n))
eq("meta season count matches the data", (meta["season_count"], meta["last_season"], meta["first_season"]),
   (len(tgames), list(tgames)[-1], list(tgames)[0]))
eq("default_past exists in the data", meta.get("default_past", {}).get("team") in tgames.get(meta.get("default_past", {}).get("season"), {}), True)
eq("known tie-break seasons are still flagged", set(["1995-96", "2015-16"]) <= set(tg["tie_seasons"]["top4"]), True)

# current table: exact places from goals (only when the file has the Stage 3c fields)
if cur["table"] and "gd" in cur["table"][0]:
    T = cur["table"]
    eq("current table is in order: points, goal difference, goals scored",
       all((T[i]["pts"], T[i]["gd"], T[i]["gf"]) >= (T[i + 1]["pts"], T[i + 1]["gd"], T[i + 1]["gf"]) for i in range(len(T) - 1)), True)
    eq("current places are exactly 1 to N, no ranges", [r["rank"] for r in T], list(range(1, len(T) + 1)))
    eq("goal difference equals goals for minus against", all(r["gd"] == r["gf"] - r["ga"] for r in T), True)
    eq("last cumulative goal difference equals the table", all(r["gd_cum"][-1] == r["gd"] and len(r["gd_cum"]) == r["played"] for r in T), True)
    eq("every match is in the match list", len(cur["matches"]), cur["matches_played"])
    eq("match list agrees with the table (goals for)", sum(m[4] + m[5] for m in cur["matches"]), sum(r["gf"] for r in T))
    eq("card columns present exactly when flagged", all(("yc" in r) == bool(cur["cards"]) for r in T), True)
    eq("no odds column is ever stored", not any(k.lower().startswith(("b365", "ps", "wh", "max", "avg", "bw", "iw", "vc")) for k in cur["match_columns"]), True)
else:
    print("FAIL current table has no exact-place fields: run analysis/build_data.py")
    bad.append("current table fields")

# ---------- 3. SNAPSHOT (grow with each season) ----------
SNAP_SEASON = "2025-26"
print(f"\n== Snapshot (compared exactly while last finished season is {SNAP_SEASON}; now {meta['last_season']}) ==")
def snap(label, got, want):
    if meta["last_season"] == SNAP_SEASON:
        eq(label, got, want)
    else:
        print(("info " if got == want else "INFO ") + label, got, "" if got == want else f"(snapshot said {want})")
sf = {k: {x["n"]: x for x in d["lines"]} for k, d in tg["safety"].items()}
snap("top four floor / 60% line at game 14", (t4[14]["floor"], t4[14]["line60"]), (17, 24))
snap("top four floor / 60% line at game 38", (t4[38]["floor"], t4[38]["line60"]), (59, 60))
snap("title floor / 60% line at game 14", (ti[14]["floor"], ti[14]["line60"]), (20, 34))
snap("title floor / 60% line at game 38", (ti[38]["floor"], ti[38]["line60"]), (71, 82))
snap("title reached / cases at game 14", (ti[14]["reached"], ti[14]["cases"]), (34, 686))
snap("safe level at games 14, 24, 38", [sf["rel"][n]["level"] for n in (14, 24, 38)], [12, 20, 31])
snap("safe level k of cases at game 14", (sf["rel"][14]["k"], sf["rel"][14]["cases"]), (547, 588))
snap("top-four level at games 14, 24, 38", [sf["top4"][n]["level"] for n in (14, 24, 38)], [30, 47, 67])
snap("title level (75%) at games 24, 30, 38", [sf["title"][n]["level"] for n in (24, 30, 38)], [56, 70, 86])
at13 = [v for s in tgames.values() for v in s.values() if len(v["cum"]) >= 13]
snap("on exactly 8 after 13 games: relegated / total", (sum(v["relegated"] for v in at13 if v["cum"][12] == 8), sum(1 for v in at13 if v["cum"][12] == 8)), (10, 18))
snap("on 8 or fewer after 13 games: relegated / total", (sum(v["relegated"] for v in at13 if v["cum"][12] <= 8), sum(1 for v in at13 if v["cum"][12] <= 8)), (26, 40))
snap("tie-break seasons at 4th/5th", tg["tie_seasons"]["top4"], ["1995-96", "2015-16"])
mu = next((r for r in cur["table"] if r["team"] == "Manchester United"), None)
if cur["season"] == "2026-27" and mu and mu["played"] >= 13:
    eq("Man Utd 2026-27 points after 13 games", mu["cum"][12], 8)
else:
    print("info Man Utd 2026-27 game-13 check skipped (different season or fewer than 13 games)")

print("\nALL CHECKS PASSED" if not bad else "\nFAILED: " + ", ".join(bad))
sys.exit(1 if bad else 0)
