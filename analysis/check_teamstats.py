#!/usr/bin/env python3
"""Football Lab - independent recount of the Team stats card (this season).
Reads data/epl_current.json only (match list). Recounts every figure per club from the matches and prints the
strings the card shows; --json writes them to a file the browser test compares with the page.
Rounding: exact binary value, halves away from zero (what JavaScript toFixed does).
Run from the repo root:  python analysis/check_teamstats.py [--json out.json] [CLUB ...]"""
import json, sys
from decimal import Decimal, ROUND_HALF_UP

def fx(x, d):
    return str(Decimal(x).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))

def sg(x, d):
    t = fx(abs(x), d)
    return t if float(t) == 0 else ("+" if x > 0 else "\u2212") + t

def load(path="data/epl_current.json"):
    cur = json.load(open(path, encoding="utf-8"))
    c = {n: i for i, n in enumerate(cur["match_columns"])}
    return cur, c

def club_rows(cur, c, team):
    sh, xg = cur.get("shots"), cur.get("xg")
    g = []
    for m in cur["matches"]:
        if team not in (m[2], m[3]): continue
        h = m[2] == team
        gf, ga = (m[4], m[5]) if h else (m[5], m[4])
        hf, ha = (m[c["hthg"]], m[c["htag"]]) if h else (m[c["htag"]], m[c["hthg"]])
        z = dict(gf=gf, ga=ga, hf=hf, ha=ha, shots=0, sot=0, sota=0, xg=0.0, xga=0.0)
        if sh:
            z["sot"], z["sota"] = (m[c["hst"]], m[c["ast"]]) if h else (m[c["ast"]], m[c["hst"]])
            z["shots"] = m[c["hs"]] if h else m[c["as"]]
        if xg: z["xg"], z["xga"] = (m[c["hxg"]], m[c["axg"]]) if h else (m[c["axg"]], m[c["hxg"]])
        g.append(z)
    return g

def league(cur, c):
    n2 = 2 * len(cur["matches"]); g = sot = x = shots = 0
    for m in cur["matches"]:
        g += m[4] + m[5]
        if cur.get("shots"): sot += m[c["hst"]] + m[c["ast"]]; shots += m[c["hs"]] + m[c["as"]]
        if cur.get("xg"): x += m[c["hxg"]] + m[c["axg"]]
    return g / n2, sot / n2, x / n2, (g / sot * 100 if sot else 0), (sot / shots * 100 if shots else 0)

def ordinal(n):
    v = n % 100
    return f"{n}{'th' if 10 <= v <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

def rates(cur, c):
    """Per-game goals for/against and xG for/against, every club (plain left-to-right sums, as the page)."""
    out = {}
    for r in cur["table"]:
        g = club_rows(cur, c, r["team"]); P = len(g)
        t = dict(gf=0, ga=0, xg=0.0, xga=0.0)
        for z in g:
            for k in t: t[k] += z[k]
        out[r["team"]] = {k: v / P for k, v in t.items()}
    return out

def rank(R, team, k, high_best):
    v = R[team][k]; better = worse = 0; tie = False
    for t, d in R.items():
        if t == team: continue
        u = d[k]
        if u == v: tie = True
        elif (u > v) if high_best else (u < v): better += 1
        else: worse += 1
    return dict(n=better + 1, better=better, worse=worse, tie=tie, txt=("=" if tie else "") + ordinal(better + 1))

XD, FIN = 0.25, 0.10  # strong/poor chances at +/-0.25 xG difference per game; finishing in line within +/-0.10 a game

def story(cur, c, team, P, gf, xg, xga, R):
    xd = (xg - xga) / P
    lab = "strong" if xd >= XD else "poor" if xd <= -XD else "relatively balanced"
    rx, rxa, rga = rank(R, team, "xg", True), rank(R, team, "xga", False), rank(R, team, "ga", False)
    s1 = f"Chances are {lab}: {fx(xg/P,2)} xG for and {fx(xga/P,2)} against ({rx['txt']} and {rxa['txt']})."
    j = "Joint " if rga["tie"] else ""
    if rga["better"] == 0: s2 = j + ("fewest" if rga["tie"] else "Fewest") + " goals conceded in the league."
    elif rga["worse"] == 0: s2 = j + ("most" if rga["tie"] else "Most") + " goals conceded in the league."
    elif rga["n"] <= 6: s2 = "Defence is among the league\u2019s best."
    else: s2 = f"Goals conceded rank {rga['txt']}."
    f = (gf - xg) / P
    s3 = "Finishing is in line with xG." if abs(f) < FIN else "Scoring above the xG estimate." if f > 0 else "Scoring below the xG estimate."
    return f"{s1} {s2} {s3}"

def stats(cur, c, team):
    g = club_rows(cur, c, team); P = len(g)
    def S(k):  # plain left-to-right addition, as the page does (Python 3.12 sum() is compensated and can differ in the last digit)
        t = 0
        for z in g: t += z[k]
        return t
    pts = lambda z: 3 if z["gf"] > z["ga"] else 1 if z["gf"] == z["ga"] else 0
    gf, ga = S("gf"), S("ga")
    beh = [z for z in g if z["hf"] < z["ha"]]; ahd = [z for z in g if z["hf"] > z["ha"]]
    s1 = S("hf"); c1 = S("ha")
    lg, lsot, lxg, lconv, lacc = league(cur, c)
    R = rates(cur, c)
    pts_ = lambda n: f"{n} pt" + ("" if n == 1 else "s")
    cls = lambda x, bad_pos: "" if abs(x / P) < 0.10 else ("pos" if (x / P > 0) != bad_pos else "neg")
    gm, am = gf - S("xg"), ga - S("xga"); lgm = lg - lxg
    r = {"P": P,
         "gf": f"{gf} ({fx(gf/P,2)})", "gf-lg": fx(lg, 2),
         "fts": f"{sum(z['gf']==0 for z in g)} of {P}",
         "ga": f"{ga} ({fx(ga/P,2)})", "ga-lg": fx(lg, 2),
         "cs": f"{sum(z['ga']==0 for z in g)} of {P}",
         "beh": f"{pts_(sum(pts(z) for z in beh))} from {len(beh)} game{'s' if len(beh)!=1 else ''}" + ("\u2020" if len(beh) < 5 else ""),
         "ahd": f"{pts_(sum(3-pts(z) for z in ahd))} from {len(ahd)} game{'s' if len(ahd)!=1 else ''}" + ("\u2020" if len(ahd) < 5 else ""),
         "held": f"{sum(z['gf']>z['ga'] for z in ahd)} of {len(ahd)}" + ("\u2020" if len(ahd) < 5 else ""),
         "sc": f"{s1} / {gf-s1}", "co": f"{c1} / {ga-c1}"}
    if cur.get("shots"):
        r.update({"sot": fx(S("sot")/P, 2), "sot-lg": fx(lsot, 2), "acc": fx(S("sot")/S("shots")*100, 1) + "%", "acc-lg": fx(lacc, 1) + "%",
                  "conv": fx(gf/S("sot")*100, 1) + "%", "conv-lg": fx(lconv, 1) + "%",
                  "sota": fx(S("sota")/P, 2), "sota-lg": fx(lsot, 2)})
    if cur.get("xg"):
        r.update({"xg": fx(S("xg")/P, 2), "xg-lg": fx(lxg, 2), "xga": fx(S("xga")/P, 2), "xga-lg": fx(lxg, 2),
                  "story": story(cur, c, team, P, gf, S("xg"), S("xga"), R),
                  "rk-xg": rank(R, team, "xg", True)["txt"], "rk-xga": rank(R, team, "xga", False)["txt"],
                  "amx-c": cls(am, True),
                  "amx": f"{sg(am,1)} ({sg(am/P,2)})", "amx-lg": sg(lgm, 2)})
    r["rk-gf"] = rank(R, team, "gf", True)["txt"]; r["rk-ga"] = rank(R, team, "ga", False)["txt"]
    return r

if __name__ == "__main__":
    a = sys.argv[1:]; out = None
    if "--json" in a: i = a.index("--json"); out = a[i+1]; a = a[:i] + a[i+2:]
    cur, c = load()
    teams = a or [r["team"] for r in cur["table"]]
    res = {t: stats(cur, c, t) for t in teams}
    if out: json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for t in (a or ["Manchester United", "Arsenal", "Crystal Palace"]):
        print(t); [print("  ", k, v) for k, v in stats(cur, c, t).items()]
