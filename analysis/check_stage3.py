#!/usr/bin/env python3
"""Football Lab - Stage 3 checks. Run from the repo root after build_data.py and build_targets.py:
   python analysis/check_stage3.py
Pinned checks: numbers that must never change when the data is rebuilt (relegation lines, champion total, Top four and Title lines)."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent / "data"
lines = {l["n"]: l for l in json.loads((R / "epl_lines.json").read_text())["lines"]}
tg = json.loads((R / "epl_targets.json").read_text())
tgames = json.loads((R / "epl_teamgames.json").read_text())["seasons"]
bad = []
def eq(label, got, want):
    ok = got == want
    print(("ok   " if ok else "FAIL ") + label, got, "" if ok else f"(wanted {want})")
    if not ok: bad.append(label)
eq("no-return at games 13, 16, 24", [lines[n]["no_return"] for n in (13, 16, 24)], [3, 8, 15])
eq("60% line at games 14, 16, 20, 24, 30", [lines[n]["line60"] for n in (14, 16, 20, 24, 30)], [11, 13, 17, 23, 30])
champ = {s: max(v["final_pts"] for v in t.values()) for s, t in tgames.items()}
low38 = min(v for s, v in champ.items() if len(next(iter(tgames[s].values()))["cum"]) == 38)
eq("lowest 38-game champion total (Man Utd 1996-97)", low38, 75)
eq("Man Utd 1996-97 champion", [k for k, v in tgames["1996-97"].items() if v["final_rank"] == 1], ["Manchester United"])
t4 = {l["n"]: l for l in tg["targets"]["top4"]["lines"]}
ti = {l["n"]: l for l in tg["targets"]["title"]["lines"]}
eq("top four floor / 60% line at game 14", (t4[14]["floor"], t4[14]["line60"]), (17, 24))
eq("top four floor / 60% line at game 38", (t4[38]["floor"], t4[38]["line60"]), (59, 60))
eq("title floor / 60% line at game 14", (ti[14]["floor"], ti[14]["line60"]), (20, 34))
eq("title floor / 60% line at game 38", (ti[38]["floor"], ti[38]["line60"]), (71, 82))
eq("title reached / cases at game 14", (ti[14]["reached"], ti[14]["cases"]), (34, 686))
for name in ("top4", "title"):
    l60 = [l["line60"] for l in tg["targets"][name]["lines"] if l["line60"] is not None]
    eq(name + " 60% line never falls", l60 == sorted(l60), True)
eq("tie-break seasons at 4th/5th", tg["tie_seasons"]["top4"], ["1995-96", "2015-16"])
print("\nALL CHECKS PASSED" if not bad else "\nFAILED: " + ", ".join(bad))
sys.exit(1 if bad else 0)
