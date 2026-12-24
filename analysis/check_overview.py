"""Recount the League at a glance figures from the match list (this season). --json prints them."""
import json, sys
from pathlib import Path

cur = json.loads((Path(__file__).resolve().parent.parent / "data/epl_current.json").read_text(encoding="utf-8"))
s = {}
for m in cur["matches"]:
    r = dict(zip(cur["match_columns"], m))
    for t, f, a, x, y in ((r["home"], r["fthg"], r["ftag"], r.get("hxg"), r.get("axg")),
                          (r["away"], r["ftag"], r["fthg"], r.get("axg"), r.get("hxg"))):
        v = s.setdefault(t, {"p": 0, "gf": 0, "ga": 0, "pts": 0, "xg": 0.0, "xga": 0.0})
        v["p"] += 1; v["gf"] += f; v["ga"] += a; v["xg"] += x or 0; v["xga"] += y or 0
        v["pts"] += 3 if f > a else 1 if f == a else 0
even = len({v["p"] for v in s.values()}) == 1
items = [("gf", lambda v: v["gf"], True), ("ga", lambda v: v["ga"], True), ("gd", lambda v: v["gf"] - v["ga"], True),
         ("ppg", lambda v: v["pts"] / v["p"], False)]
if cur.get("xg"):
    items += [("gxg", lambda v: v["gf"] - v["xg"], True), ("cxg", lambda v: v["ga"] - v["xga"], True)]
out = {}
for key, f, per in items:
    vals = {t: round(f(v) / (v["p"] if per and not even else 1), 6) for t, v in s.items()}
    out[key] = [sorted(t for t in vals if vals[t] == pick(vals.values())) + [pick(vals.values())] for pick in (max, min)]
if "--json" in sys.argv:
    print(json.dumps(out))
else:
    for k, v in out.items():
        print(k, v)
