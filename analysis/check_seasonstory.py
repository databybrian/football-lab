"""Recount the Season story numbers from the match list (this season).
--json prints {club: [rank, points, goals for, goals against, trailed games, points from them, led games, points dropped]}."""
import json, sys
from pathlib import Path

cur = json.loads((Path(__file__).resolve().parent.parent / "data/epl_current.json").read_text(encoding="utf-8"))
s = {}
for m in cur["matches"]:
    r = dict(zip(cur["match_columns"], m))
    for t, f, a, hf, ha in ((r["home"], r["fthg"], r["ftag"], r["hthg"], r["htag"]),
                            (r["away"], r["ftag"], r["fthg"], r["htag"], r["hthg"])):
        x = s.setdefault(t, [0] * 7)  # pts, gf, ga, trail, trail pts, lead, dropped
        p = 3 if f > a else 1 if f == a else 0
        x[0] += p; x[1] += f; x[2] += a
        if hf < ha: x[3] += 1; x[4] += p
        if hf > ha: x[5] += 1; x[6] += 3 - p
order = sorted(s, key=lambda t: (-s[t][0], -(s[t][1] - s[t][2]), -s[t][1], t))
out = {t: [i] + s[t] for i, t in enumerate(order, 1)}
if "--json" in sys.argv:
    print(json.dumps(out))
else:
    table = {r["team"]: [r["rank"], r["pts"], r["gf"], r["ga"]] for r in cur["table"]}
    bad = [t for t in out if out[t][:4] != table.get(t)]
    print("FAIL " + ", ".join(bad) if bad else f"OK: {len(out)} clubs match the table")
    sys.exit(1 if bad else 0)
