#!/usr/bin/env python3
"""Football Lab - Stage 3: lines for the Top four and Title targets, and tie-break flags.

Run from the repo root AFTER analysis/build_data.py:   python analysis/build_targets.py
Reads  data/epl_teamgames.json, config/leagues.json
Writes data/epl_targets.json
Standard library only. build_data.py and the existing JSON files are not touched.

Definitions (target = finish in the top k places; k = 4 for top4, 1 for title)
  floor   After n games: the lowest points total ever reached by a past team that went on to
          finish in the target, minus 1. At or below it, no past team made it.
  line60  After n games: the lowest total P above the floor such that at least 60% of all past
          teams with P or more points reached the target; never allowed to fall as n rises.
          null where no such total exists.
  safety  (one-line text in the readout, no chart line) After n games: the lowest total P such that at least
          q of past teams with P or more points reached the outcome (rel: stayed up, q 0.9; top4: top four, q 0.9;
          title: won it, q 0.75, because no 90% level exists for the title) AND at least 10 such teams exist.
          Raw levels are averaged over games n-2..n+2 (window shrinks near game 1 and the last normal game,
          never crosses into the short 42-game seasons; empty if any raw level in the window is empty), rounded
          up, and never allowed to fall as n rises. k of cases are the real counts at the smoothed level.
Tie-break flags: a team is flagged for a cutoff when it finished level on points with a club on
the other side of that cutoff, so its side was decided by the tie-breaker (goal difference, then
goals scored; head-to-head or play-offs are not modelled).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TG = json.loads((ROOT / "data" / "epl_teamgames.json").read_text(encoding="utf-8"))["seasons"]
CFG = json.loads((ROOT / "config" / "leagues.json").read_text(encoding="utf-8"))["leagues"]["epl"]
TARGETS = {"top4": 4, "title": 1}


def rules_for(season):
    r = dict(CFG["default_rules"])
    r.update(CFG.get("season_overrides", {}).get(season, {}))
    return r


def lines_for(k):
    out, prev = [], None
    maxn = max(len(v["cum"]) for s in TG.values() for v in s.values())
    for n in range(1, maxn + 1):
        rows = [(v["cum"][n - 1], v["final_rank"] <= k, s)
                for s, t in TG.items() for v in t.values() if len(v["cum"]) >= n]
        reached = [c for c, r, _ in rows if r]
        floor = min(reached) - 1
        l60 = None
        for P in sorted({c for c, _, _ in rows if c > floor}):
            sub = [r for c, r, _ in rows if c >= P]
            if sum(sub) / len(sub) >= 0.6:
                l60 = P
                break
        if l60 is not None:
            l60 = l60 if prev is None else max(prev, l60)
            prev = l60
        elif prev is not None:
            l60 = None  # a gap: fewer than 60% ever reached the target at this game number
        out.append({"n": n, "floor": floor, "line60": l60, "cases": len(rows),
                    "reached": len(reached), "seasons": len({s for _, _, s in rows})})
    return out


SAFETY = {"rel": ("Safe level", 0.9), "top4": ("Top-four level", 0.9), "title": ("Title level", 0.75)}
SAFE_MIN = 10


def _hit(lens, v):
    return (not v["relegated"]) if lens == "rel" else v["final_rank"] <= (4 if lens == "top4" else 1)


def safety_for(lens, q, w=2):
    maxn = max(len(v["cum"]) for s in TG.values() for v in s.values())
    modern = CFG["default_rules"]["games"]
    rows = {n: [(v["cum"][n - 1], _hit(lens, v)) for t in TG.values() for v in t.values() if len(v["cum"]) >= n]
            for n in range(1, maxn + 1)}
    raw = {}
    for n, r in rows.items():
        raw[n] = None
        for P in sorted({c for c, _ in r}):
            sub = [h for c, h in r if c >= P]
            if len(sub) >= SAFE_MIN and sum(sub) / len(sub) >= q:
                raw[n] = P
                break
    out, prev = [], None
    for n in range(1, maxn + 1):
        if n <= modern:
            ww = min(w, n - 1, modern - n)
            win = [raw[m] for m in range(n - ww, n + ww + 1)]
        else:
            win = [raw[n]]
        level = None
        if all(x is not None for x in win):
            level = -(-sum(win) // len(win))  # ceiling of the mean
            level = level if prev is None else max(prev, level)
            prev = level
        k = cases = 0
        if level is not None:
            sub = [h for c, h in rows[n] if c >= level]
            k, cases = sum(sub), len(sub)
            if not cases:
                level = None
        out.append({"n": n, "raw": raw[n], "level": level, "k": k, "cases": cases})
    return out


def tie_flags():
    flags, detail = {}, {}
    for s, t in TG.items():
        r = rules_for(s)
        T = len(t)
        cut = {"title": 1, "top4": 4, "rel": T - r["rel_spots"]}  # last place on the safe side
        groups = {}
        for team, v in t.items():
            groups.setdefault(v["final_pts"], []).append(v["final_rank"])
        flags[s] = {}
        for team, v in t.items():
            g = groups[v["final_pts"]]
            fl = [c for c, b in cut.items() if min(g) <= b < max(g)]
            if fl:
                flags[s][team] = fl
                for c in fl:
                    detail.setdefault(c, set()).add(s)
        if not flags[s]:
            del flags[s]
    return flags, {c: sorted(v) for c, v in detail.items()}


def main():
    flags, seasons = tie_flags()
    out = {
        "league": "epl",
        "definitions": {
            "floor": "After n games: the lowest points total ever reached by a past team that went on to finish in the target, minus 1. At or below it, no past team made it.",
            "line60": "After n games: the lowest total above the floor such that at least 60% of past teams with that total or more reached the target; never allowed to fall as n rises. Empty where no such total exists.",
            "safety": "After n games: the lowest total such that at least q of past teams with that total or more reached the outcome (q is 90% for staying up and the top four, 75% for the title) and at least 10 such teams exist; smoothed over neighbouring game numbers, rounded up, never falling as n rises. k and cases are counted at the smoothed level.",
            "tie": "Flagged when the team finished level on points with a club on the other side of the cutoff, so its side was decided by goal difference, then goals scored."},
        "targets": {name: {"places": k, "lines": lines_for(k)} for name, k in TARGETS.items()},
        "safety": {k: {"label": lab, "q": q, "min_cases": SAFE_MIN, "lines": safety_for(k, q)} for k, (lab, q) in SAFETY.items()},
        "tie_flags": flags,
        "tie_seasons": seasons,
    }
    (ROOT / "data" / "epl_targets.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print("wrote data/epl_targets.json")
    for c, ss in seasons.items():
        print(f"  tie-break decided the {c} cutoff in {len(ss)} seasons: {', '.join(ss)}")


if __name__ == "__main__":
    main()
