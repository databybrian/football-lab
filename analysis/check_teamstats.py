#!/usr/bin/env python3
"""Football Lab - independent recount of the Team stats card (this season).
Reads data/epl_current.json only (match list and the table of clubs). Recounts every figure per club from the matches
and prints the strings the card shows; --json writes them to a file the browser test compares with the page.
Rounding: exact binary value, halves away from zero (what JavaScript toFixed does). Sums are plain left-to-right
additions, as on the page (Python 3.12 sum() is compensated and can differ in the last digit).
Run from the repo root:  python analysis/check_teamstats.py [--json out.json] [CLUB ...]"""
import json, sys
from decimal import Decimal, ROUND_HALF_UP

BAND = 6      # top six / bottom six of the table are coloured; the headline uses the same bands
FIN = 0.10    # finishing and defence "in line" band, goals per game

def fx(x, d):
    return str(Decimal(x).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))

def sg(x, d):
    t = fx(abs(x), d)
    return t if float(t) == 0 else ("+" if x > 0 else "\u2212") + t

def ordinal(n):
    v = n % 100
    return f"{n}{'th' if 10 <= v <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

def load(path="data/epl_current.json"):
    cur = json.load(open(path, encoding="utf-8"))
    return cur, {n: i for i, n in enumerate(cur["match_columns"])}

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

def total(g, k):
    t = 0
    for z in g: t += z[k]
    return t

def league(cur, c):
    n2 = 2 * len(cur["matches"]); g = sot = x = shots = 0
    for m in cur["matches"]:
        g += m[4] + m[5]
        if cur.get("shots"): sot += m[c["hst"]] + m[c["ast"]]; shots += m[c["hs"]] + m[c["as"]]
        if cur.get("xg"): x += m[c["hxg"]] + m[c["axg"]]
    return g / n2, sot / n2, x / n2, (g / sot * 100 if sot else 0), (sot / shots * 100 if shots else 0)

def rates(cur, c):
    out = {}
    for r in cur["table"]:
        g = club_rows(cur, c, r["team"]); P = len(g)
        gf, ga = total(g, "gf"), total(g, "ga")
        fts = sum(z["gf"] == 0 for z in g); cs = sum(z["ga"] == 0 for z in g)
        out[r["team"]] = dict(gf=gf / P, ga=ga / P, xg=total(g, "xg") / P, xga=total(g, "xga") / P,
                              gd=(gf - ga) / P, fts=fts / P, cs=cs / P, ftsN=fts, csN=cs)
    return out

def rank(R, team, k, high_best):
    v = R[team][k]; better = worse = 0; tie = False
    for t, d in R.items():
        if t == team: continue
        u = d[k]
        if u == v: tie = True
        elif (u > v) if high_best else (u < v): better += 1
        else: worse += 1
    return dict(n=better + 1, txt=("=" if tie else "") + ordinal(better + 1))

def colour(r, of):
    return "pos" if r["n"] <= BAND else "neg" if r["n"] > of - BAND else ""

def band(r, of):
    return "strong" if r["n"] <= BAND else "weak" if r["n"] > of - BAND else "avg"

HL = {("strong", "strong"): "Strong at both ends", ("strong", "avg"): "Strong attack, steady defence",
      ("strong", "weak"): "Strong attack, weak defence", ("avg", "strong"): "Steady attack, strong defence",
      ("avg", "avg"): "Middle of the pack", ("avg", "weak"): "Steady attack, weak defence",
      ("weak", "strong"): "Weak attack, strong defence", ("weak", "avg"): "Weak attack, steady defence",
      ("weak", "weak"): "Struggling at both ends"}

def story(P, gf, ga, xg, xga, rx, rxa, of):
    ba, bd = band(rx, of), band(rxa, of)
    ch = {"strong": "Creating plenty of chances", "weak": "Creating few chances"}.get(ba, "Creating an average number of chances")
    f, d = (gf - xg) / P, (ga - xga) / P
    df = "conceding about what is expected" if abs(d) < FIN else "conceding more than expected" if d > 0 else "conceding fewer than expected"
    if abs(f) < FIN: sl = f"{ch} and {df}."
    else:
        below = f < 0; but = (ba == "strong" and below) or (ba == "weak" and not below)
        sl = ch + (" but " if but else " and ") + ("scoring below the xG estimate" if below else "scoring above the xG estimate") + f", and {df}."
    return HL[(ba, bd)], sl

def stats(cur, c, team):
    g = club_rows(cur, c, team); P = len(g); of = len(cur["table"])
    gf, ga = total(g, "gf"), total(g, "ga")
    R = rates(cur, c)
    lg, lsot, lxg, lconv, lacc = league(cur, c)
    pts = lambda z: 3 if z["gf"] > z["ga"] else 1 if z["gf"] == z["ga"] else 0
    pts_ = lambda n: f"{n} pt" + ("" if n == 1 else "s")
    gms = lambda n: f"{n} game" + ("" if n == 1 else "s")
    beh = [z for z in g if z["hf"] < z["ha"]]; ahd = [z for z in g if z["hf"] > z["ha"]]
    held = sum(z["gf"] > z["ga"] for z in ahd); dag = "\u2020" if len(ahd) < 5 else ""
    out = {"P": P}
    for key, k, hi, val in (("gf", "gf", True, str(gf)), ("ga", "ga", False, str(ga)), ("gd", "gd", True, sg(gf - ga, 0))):
        r = rank(R, team, k, hi)
        out[f"{key}-n"] = val; out[f"{key}-n-c"] = colour(r, of); out[f"{key}-rk"] = r["txt"]
    nclub = len(R)
    lp_f = 0; lp_c = 0
    for t in R: lp_f += R[t]["ftsN"]; lp_c += R[t]["csN"]
    rf, rc = rank(R, team, "fts", False), rank(R, team, "cs", True)
    out["pat-fts"] = f"{R[team]['ftsN']}/{P}"; out["pat-fts-c"] = colour(rf, of); out["pat-fts-lg"] = fx(lp_f / nclub, 1)
    out["pat-cs"] = f"{R[team]['csN']}/{P}"; out["pat-cs-c"] = colour(rc, of); out["pat-cs-lg"] = fx(lp_c / nclub, 1)
    out["pat-held"] = f"{held}/{len(ahd)}{dag}"
    if cur.get("xg"):
        xg, xga = total(g, "xg"), total(g, "xga")
        rx, rxa = rank(R, team, "xg", True), rank(R, team, "xga", False)
        out["att-v"] = fx(xg / P, 2); out["att-v-c"] = colour(rx, of); out["att-rk"] = rx["txt"]; out["att-lg"] = fx(lxg, 2)
        out["def-v"] = fx(xga / P, 2); out["def-v-c"] = colour(rxa, of); out["def-rk"] = rxa["txt"]; out["def-lg"] = fx(lxg, 2)
        out["hl"], out["sl"] = story(P, gf, ga, xg, xga, rx, rxa, of)
        am = ga - xga; lgm = lg - lxg
        out["amx"] = f"{sg(am,1)} ({sg(am/P,2)})"; out["amx-lg"] = sg(lgm, 2)
        v = am / P; out["amx-c"] = "" if abs(v) < FIN else ("neg" if v > 0 else "pos")
    # advanced (page-only panel)
    if cur.get("shots"):
        sot, sota, shots = total(g, "sot"), total(g, "sota"), total(g, "shots")
        out.update({"sot": fx(sot / P, 2), "sot-lg": fx(lsot, 2), "acc": fx(sot / shots * 100, 1) + "%", "acc-lg": fx(lacc, 1) + "%",
                    "conv": fx(gf / sot * 100, 1) + "%", "conv-lg": fx(lconv, 1) + "%", "sota": fx(sota / P, 2), "sota-lg": fx(lsot, 2)})
    s1, c1 = total(g, "hf"), total(g, "ha")
    out["sc"] = f"{s1} / {gf - s1}"; out["co"] = f"{c1} / {ga - c1}"
    out["beh"] = f"{pts_(sum(pts(z) for z in beh))} from {gms(len(beh))}" + ("\u2020" if len(beh) < 5 else "")
    out["ahd"] = f"{pts_(sum(3 - pts(z) for z in ahd))} from {gms(len(ahd))}" + dag
    return out

def card(r, cur, c, team):
    """The strings as printed on the redesigned card."""
    g = club_rows(cur, c, team); P = len(g)
    x = a = gf = ga = 0
    for z in g: x += z["xg"]; a += z["xga"]; gf += z["gf"]; ga += z["ga"]
    of = lambda s: s.replace("/", " of ")
    o = dict(r, gf=fx(gf / P, 2), ga=fx(ga / P, 2), fts=of(r["pat-fts"]), cs=of(r["pat-cs"]), held=of(r["pat-held"]))
    if "amx" in r: o.update(amx=r["amx"][r["amx"].index("(") + 1:-1], bal=sg((x - a) / P, 2))
    return o

if __name__ == "__main__":
    a = sys.argv[1:]; outp = None
    if "--json" in a: i = a.index("--json"); outp = a[i + 1]; a = a[:i] + a[i + 2:]
    cur, c = load()
    teams = a or [r["team"] for r in cur["table"]]
    res = {t: card(stats(cur, c, t), cur, c, t) for t in teams}
    if outp: json.dump(res, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for t in (a or ["Coventry City", "Crystal Palace", "Arsenal", "Manchester United"]):
        print(t); [print("  ", k, v) for k, v in res[t].items()]
