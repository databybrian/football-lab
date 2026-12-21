#!/usr/bin/env python3
"""Football Lab - independent recount of the Team summary card's "Up/down N places from GWg" line.
Reads data/epl_current.json (match list only, not the cumulative series the page uses).
g = most games played by any club minus 1. Places after each club's first g games: points, then goal
difference, then goals scored, then name. Compared with the current table places.
Run from the repo root:  python analysis/check_tablemove.py [--json out.json]"""
import json, sys

def table_after(cur, g):
    """Places after each club's first g games (a club with fewer games uses all it has played)."""
    t = {}
    for m in cur["matches"]:  # match list is in date order
        for team, gf, ga in ((m[2], m[4], m[5]), (m[3], m[5], m[4])):
            d = t.setdefault(team, [])
            d.append((3 if gf > ga else 1 if gf == ga else 0, gf - ga, gf))
    rows = []
    for team, games in t.items():
        k = games[:g]
        rows.append((-sum(x[0] for x in k), -sum(x[1] for x in k), -sum(x[2] for x in k), team))
    rows.sort()
    return {r[3]: i + 1 for i, r in enumerate(rows)}, {team: len(v) for team, v in t.items()}

def moves(cur):
    maxn = max(table_after(cur, 99)[1].values())
    g = maxn - 1
    prev, _ = table_after(cur, g)
    now, _ = table_after(cur, 99)
    out = {}
    for team in now:
        d = prev[team] - now[team]
        pl = lambda n: f"{n} place" + ("" if n == 1 else "s")
        out[team] = dict(prev=prev[team], now=now[team],
                         txt=(f"Up {pl(d)} from GW{g}" if d > 0 else f"Down {pl(-d)} from GW{g}" if d < 0 else f"No change from GW{g}"))
    return out

if __name__ == "__main__":
    cur = json.load(open("data/epl_current.json", encoding="utf-8"))
    res = moves(cur)
    tab = {r["team"]: r["rank"] for r in cur["table"]}
    bad = [t for t in res if res[t]["now"] != tab[t]]
    print("current places agree with the table in the file:", "yes" if not bad else f"NO: {bad}")
    for t, v in sorted(res.items(), key=lambda kv: kv[1]["now"]): print(f"  {v['now']:>2} {t:<24} was {v['prev']:>2}  {v['txt']}")
    if "--json" in sys.argv: json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
