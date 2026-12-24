"""Recount the Next match card: venue records from epl_current.json, past meetings from the
source files (downloaded into data/raw if missing). --json writes the values the browser test compares."""
import json
import sys

import build_data as b
from clubs import load_clubs

lg = b.CFG["leagues"]["epl"]
cur = json.loads((b.OUT / "epl_current.json").read_text(encoding="utf-8"))
h2h = json.loads((b.OUT / "epl_h2h.json").read_text(encoding="utf-8"))
teams = [r["team"] for r in cur["table"]]
venue = {}
for t in teams:
    venue[t] = {}
    for side, me in (("home", 2), ("away", 3)):
        n = p = f = a = 0
        for m in cur["matches"]:
            if m[me] != t:
                continue
            x, y = (m[4], m[5]) if side == "home" else (m[5], m[4])
            n, f, a = n + 1, f + x, a + y
            p += 3 if x > y else 1 if x == y else 0
        venue[t][side] = {"n": n, "p": p, "f": f, "a": a}

clubs, meetings = load_clubs(), []
for key, sub, ext, parse in (("footballcsv", "fc", "csv", b.parse_fc), ("openfootball", "of", "txt", b.parse_of)):
    src = lg["sources"][key]
    for s in b.season_list(*src["seasons"]):
        if s == lg["current_season"]:
            continue
        p = b.RAW / sub / f"{s}.{ext}"
        b.fetch(src["url"].format(season=s, decade=f"{int(s[:4]) // 10 * 10}s"), p)
        rows = parse(p, clubs) if key == "footballcsv" else parse(p, clubs, s)
        meetings += [(s, m[0], m[2], m[3], m[4], m[5]) for m in rows]
meetings.sort(reverse=True)
bad = 0
for home in teams:
    for away in teams:
        if home == away:
            continue
        want = [[m[0], m[4], m[5]] for m in meetings if m[2] == home and m[3] == away][:5]
        if want != h2h["pairs"].get(f"{home}|{away}", []):
            bad += 1
            print("DIFF", home, away, want, h2h["pairs"].get(f"{home}|{away}"))
if h2h["season"] != cur["season"]:
    bad += 1
    print("epl_h2h.json is for another season")
if "--json" in sys.argv:
    print(json.dumps({"venue": venue, "h2h": h2h["pairs"]}, ensure_ascii=False))
else:
    print(f"{len(teams)} clubs, {len(teams) * (len(teams) - 1)} pairs: {bad} differences")
sys.exit(1 if bad else 0)
