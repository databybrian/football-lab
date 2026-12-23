#!/usr/bin/env python3
"""Football Lab - build the JSON files the site reads.

Run from the repo root:   python analysis/build_data.py
Only the Python standard library is used. Downloads (once) into data/raw/.
"""
import csv, json, re, sys, urllib.request
from datetime import datetime, date, timezone
from pathlib import Path

from clubs import ConfigError, UnknownClub, load_clubs

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config" / "leagues.json").read_text(encoding="utf-8"))
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data"
MONTHS = {m: i for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def season_list(a, b):
    y0, y1 = int(a[:4]), int(b[:4])
    return [f"{y}-{(y + 1) % 100:02d}" for y in range(y0, y1 + 1)]


def fetch(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("downloading", url)
    with urllib.request.urlopen(url, timeout=60) as r:
        dest.write_bytes(r.read())


def parse_fc(path, clubs):
    """footballcsv: Round,Date,Team 1,FT,Team 2 ; returns [(date, i, home, away, hg, ag, extra)]"""
    out = []
    for i, r in enumerate(csv.DictReader(open(path, encoding="utf-8"))):
        ft = (r.get("FT") or "").replace("\u2013", "-").strip()
        m = re.match(r"^(\d+)-(\d+)$", ft)
        if not m:
            continue
        d = datetime.strptime(re.sub(r"\s*\(.*?\)", "", r["Date"]).strip(), "%a %b %d %Y").date()
        out.append((d, i, clubs.name(r["Team 1"], path), clubs.name(r["Team 2"], path),
                    int(m.group(1)), int(m.group(2)), {}))
    return out


def parse_of(path, clubs, season):
    """openfootball text. Handles 'Home  2-0 (1-0)  Away' and 'Home v Away  2-0 (1-0)'."""
    out, cur, year, last_month = [], None, int(season[:4]), 0
    for i, line in enumerate(open(path, encoding="utf-8")):
        line = line.rstrip("\r\n")
        dm = re.match(r"^\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Z][a-z]{2})\s+(\d{1,2})(?:\s+(\d{4}))?\s*$", line)
        if dm:
            mon, day = MONTHS[dm.group(1)], int(dm.group(2))
            if dm.group(3):
                year = int(dm.group(3))
            elif mon < last_month:
                year += 1
            last_month = mon
            cur = date(year, mon, day)
            continue
        tm = re.match(r"^\s*(\d\d:\d\d)\s+", line)
        body = re.sub(r"^\s*\d\d:\d\d\s+", "", line).strip()
        m = re.match(r"^(.+?)\s+v\s+(.+?)\s+(\d+)-(\d+)(?:\s*\((\d+)-(\d+)\))?(?=\s*\(|\s*$)", body)
        if m:
            h, a, hg, ag, ht1, ht2 = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        else:
            m = re.match(r"^(.+?)\s+(\d+)-(\d+)(?:\s*\((?:(\d+)-(\d+))?[^)]*\))?\s+(.+?)$", body)
            if not m:
                continue
            h, hg, ag, ht1, ht2, a = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        if cur is None:
            continue
        out.append((cur, i, clubs.name(h, path), clubs.name(a, path), int(hg), int(ag),
                    {"time": tm.group(1) if tm else None,
                     "hthg": int(ht1) if ht1 else None, "htag": int(ht2) if ht2 else None}))
    return out


def _flt(v):
    try:
        return float((v or "").strip())
    except ValueError:
        return None


def _int(v):
    v = (v or "").strip()
    return int(v) if v.lstrip("-").isdigit() else None


def parse_fduk(path, clubs):
    """football-data.co.uk E0.csv. Reads ONLY: Date, Time, HomeTeam, AwayTeam, FTHG, FTAG, FTR, HTHG, HTAG, HY, AY, HR, AR, HS, AS, HST, AST, HxG, AxG.
    No odds column is ever read. Returns [(date, i, home, away, hg, ag, extra)] where extra holds time, result and cards."""
    out = []
    for i, r in enumerate(csv.DictReader(open(path, encoding="utf-8-sig"))):
        if not r.get("FTHG", "").strip() or not r.get("Date", "").strip():
            continue
        ds = r["Date"].strip()
        ds = ds.replace("-", "/")  # the sample file uses dd-mm-yy, the live download dd/mm/yyyy
        d = datetime.strptime(ds, "%d/%m/%Y" if len(ds) == 10 else "%d/%m/%y").date()
        extra = {"time": (r.get("Time") or "").strip() or None, "ftr": (r.get("FTR") or "").strip() or None,
                 "hthg": _int(r.get("HTHG")), "htag": _int(r.get("HTAG")),
                 "hy": _int(r.get("HY")), "ay": _int(r.get("AY")), "hr": _int(r.get("HR")), "ar": _int(r.get("AR")),
                 "hs": _int(r.get("HS")), "as": _int(r.get("AS")), "hst": _int(r.get("HST")), "ast": _int(r.get("AST")), "hxg": _flt(r.get("HxG")), "axg": _flt(r.get("AxG"))}
        out.append((d, i, clubs.name(r["HomeTeam"], path), clubs.name(r["AwayTeam"], path),
                    int(r["FTHG"]), int(r["FTAG"]), extra))
    return out


def rules_for(lg, season):
    r = dict(lg["default_rules"])
    r.update(lg.get("season_overrides", {}).get(season, {}))
    return r


def build_season(matches, season, rules, events):
    """events: list of {team, date (YYYY-MM-DD), delta, note}. An event applies before a team's
    first game played after its date."""
    matches = sorted(matches, key=lambda m: (m[0], m[1]))
    ev = {}
    for e in events:
        ev.setdefault(e["team"], []).append([date.fromisoformat(e["date"]), e["delta"], False])
    pts, gf, ga, rows = {}, {}, {}, {}
    for d, _, h, a, hg, ag, _x in matches:
        for t in (h, a):
            rows.setdefault(t, []); pts.setdefault(t, 0); gf.setdefault(t, 0); ga.setdefault(t, 0)
            for e in ev.get(t, []):
                if not e[2] and e[0] < d:
                    pts[t] += e[1]; e[2] = True
        hp, ap = (3, 0) if hg > ag else (1, 1) if hg == ag else (0, 3)
        for t, p, f, g in ((h, hp, hg, ag), (a, ap, ag, hg)):
            pts[t] += p; gf[t] += f; ga[t] += g
            rows[t].append(pts[t])
    for t, lst in ev.items():
        for e in lst:
            if not e[2]:
                raise SystemExit(f"{season}: event for {t} dated {e[0]} falls after their last game - check the date")
    return rows, pts, gf, ga


def _has(matches, *keys):
    """True when every match has a value for every key (no partial columns are ever published)."""
    return bool(matches) and all(m[6].get(k) is not None for m in matches for k in keys)


def current_extras(matches, teams):
    """Exact-table inputs for the in-progress season: per-team cumulative goal difference and goals for after each
    game (same game order as the points path), card totals when the source has them, and a compact match list."""
    matches = sorted(matches, key=lambda m: (m[0], m[1]))
    gdc = {t: [] for t in teams}; gfc = {t: [] for t in teams}
    yc = {t: 0 for t in teams}; rc = {t: 0 for t in teams}
    cards = bool(matches) and all(m[6].get("hy") is not None and m[6].get("ay") is not None
                                  and m[6].get("hr") is not None and m[6].get("ar") is not None for m in matches)
    shots = _has(matches, "hs", "as", "hst", "ast"); xg = _has(matches, "hxg", "axg")
    ml = []
    for d, _, h, a, hg, ag, x in matches:
        for t, f, g, y, r in ((h, hg, ag, x.get("hy"), x.get("hr")), (a, ag, hg, x.get("ay"), x.get("ar"))):
            gdc[t].append((gdc[t][-1] if gdc[t] else 0) + f - g)
            gfc[t].append((gfc[t][-1] if gfc[t] else 0) + f)
            if cards:
                yc[t] += y; rc[t] += r
        ftr = x.get("ftr") or ("H" if hg > ag else "D" if hg == ag else "A")
        ml.append([d.isoformat(), x.get("time"), h, a, hg, ag, ftr, x.get("hthg"), x.get("htag")]
                  + ([x["hy"], x["ay"], x["hr"], x["ar"]] if cards else [])
                  + ([x["hst"], x["ast"], x["hs"], x["as"]] if shots else []) + ([x["hxg"], x["axg"]] if xg else []))
    return gdc, gfc, yc, rc, cards, ml


def current_payload(lgid, cur_season, matches, current, current_source):
    cur_rows, cur_pts, cur_gf, cur_ga, cur_matches, cur_rules = current
    gdc, gfc, yc, rc, cards, ml = current_extras(matches, list(cur_rows))
    # Exact table: points, then goal difference, then goals scored (head-to-head is not modelled).
    cur_tab = sorted(cur_rows, key=lambda t: (-cur_pts[t], -(cur_gf[t] - cur_ga[t]), -cur_gf[t], t))
    if not cards:
        print("NOTE: card columns are not available from this source; the current table is built without them")
    shots = _has(matches, "hs", "as", "hst", "ast"); xg = _has(matches, "hxg", "axg")
    mcols = (["date", "time", "home", "away", "fthg", "ftag", "ftr", "hthg", "htag"] + (["hy", "ay", "hr", "ar"] if cards else [])
             + (["hst", "ast", "hs", "as"] if shots else []) + (["hxg", "axg"] if xg else []))
    return {"league": lgid, "season": cur_season, "complete": False,
            "matches_played": cur_matches, "source": current_source, "rules": cur_rules, "cards": cards, "shots": shots, "xg": xg,
            "match_columns": mcols, "matches": ml,
            "table": [dict({"team": t, "rank": i + 1, "played": len(cur_rows[t]), "pts": cur_pts[t],
                            "gf": cur_gf[t], "ga": cur_ga[t], "gd": cur_gf[t] - cur_ga[t],
                            "cum": cur_rows[t], "gd_cum": gdc[t], "gf_cum": gfc[t]},
                           **({"yc": yc[t], "rc": rc[t]} if cards else {})) for i, t in enumerate(cur_tab)]}


def main():
    lgid = "epl"
    lg = CFG["leagues"][lgid]
    cur_season = lg["current_season"]
    clubs = load_clubs()
    src_fc, src_of = lg["sources"]["footballcsv"], lg["sources"]["openfootball"]

    seasons_data = {}
    current_source = "openfootball"
    for s in season_list(*src_fc["seasons"]):
        dec = f"{int(s[:4]) // 10 * 10}s"
        p = RAW / "fc" / f"{s}.csv"
        fetch(src_fc["url"].format(decade=dec, season=s), p)
        seasons_data[s] = parse_fc(p, clubs)
    args = sys.argv
    use_fd = not ("--current-source" in args and args[args.index("--current-source") + 1] == "openfootball")
    for s in season_list(*src_of["seasons"]):
        if s == cur_season and use_fd:
            fd = lg["sources"]["footballdata"]
            p = RAW / "current" / "E0.csv"
            try:
                if p.exists():
                    p.unlink()
                fetch(fd["url"].format(code=s[2:4] + s[5:7]), p)
                seasons_data[s] = parse_fduk(p, clubs)  # match fields and cards only; no odds column is read
                current_source = "football-data.co.uk"
                continue
            except UnknownClub:
                raise  # never fall back to another source because of a club name
            except Exception as e:
                print(f"WARNING: football-data.co.uk failed ({e}); falling back to openfootball for {s}")
        p = RAW / "of" / f"{s}.txt"
        # the in-progress season is re-downloaded on every run
        if s == cur_season and p.exists():
            p.unlink()
        fetch(src_of["url"].format(season=s), p)
        seasons_data[s] = parse_of(p, clubs, s)

    teamgames, hist, problems = {}, [], []
    current = None
    for s, matches in seasons_data.items():
        rules = rules_for(lg, s)
        events = lg.get("point_events", {}).get(s, [])
        rows, pts, gf, ga = build_season(matches, s, rules, events)
        if s == cur_season:
            current = (rows, pts, gf, ga, len(matches), rules)
            continue
        nt = len(rows)
        exp_matches = rules["teams"] * (rules["teams"] - 1)
        if nt != rules["teams"] or len(matches) != exp_matches or any(len(v) != rules["games"] for v in rows.values()):
            problems.append(f"{s}: data has {nt} teams / {len(matches)} matches; config says {rules}")
            continue
        # final table: points, goal difference, goals for (tie-breaks are approximate for old seasons)
        order = sorted(rows, key=lambda t: (-pts[t], -(gf[t] - ga[t]), -gf[t], t))
        rank = {t: i + 1 for i, t in enumerate(order)}
        teamgames[s] = {}
        for t in order:
            rel = rank[t] > nt - rules["rel_spots"]
            teamgames[s][t] = {"cum": rows[t], "final_pts": pts[t], "final_rank": rank[t],
                               "relegated": rel, "net_adjustment": sum(e["delta"] for e in events if e["team"] == t),
                               "events": [{k: e[k] for k in ("date", "delta", "note")} for e in events if e["team"] == t]}
            for k, c in enumerate(rows[t], 1):
                hist.append((s, t, k, c, rel))
    if problems:
        print("PROBLEMS - fix config/leagues.json or the data before using the output:")
        print("\n".join(problems)); sys.exit(1)

    # --- lines per game number ---
    maxn = max(len(v["cum"]) for s in teamgames.values() for v in s.values())
    lines = []
    prev60 = None
    for n in range(1, maxn + 1):
        rowsn = [(c, rel) for (s, t, k, c, rel) in hist if k == n]
        surv = [c for c, rel in rowsn if not rel]
        no_ret = min(surv) - 1
        best = None
        for P in sorted({c for c, _ in rowsn}):
            sub = [rel for c, rel in rowsn if c <= P]
            if sum(sub) / len(sub) >= 0.6:
                best = P
        raw60 = best if best is not None else (prev60 if prev60 is not None else min(c for c, _ in rowsn) - 1)
        l60 = raw60 if prev60 is None else max(prev60, raw60)
        prev60 = l60
        lines.append({"n": n, "no_return": no_ret, "line60": l60, "line60_raw": raw60,
                      "cases": len(rowsn), "survivors": len(surv),
                      "seasons": len({s for s, t, k, c, r in hist if k == n})})

    def dump(name, obj):
        (OUT / name).write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    OUT.mkdir(exist_ok=True)
    dump(f"{lgid}_lines.json", {"league": lgid, "definitions": {
        "no_return": "After n games: the lowest points total ever reached at that point by a team that stayed up, minus 1. At or below this line, no past team has survived.",
        "line60": "After n games: the highest total at or below which at least 60% of past teams were relegated, never allowed to fall as n rises (line60_raw is before that rule)."},
        "lines": lines})
    dump(f"{lgid}_teamgames.json", {"league": lgid, "note": "cum = cumulative points after each game in the order played; dated point events (deductions/restorations) applied before the team's first game after the event date",
                                    "seasons": teamgames})
    cur_rows, cur_pts, cur_gf, cur_ga, cur_matches, cur_rules = current
    if len(cur_rows) != cur_rules["teams"]:
        print(f"WARNING: current season has {len(cur_rows)} team names, expected {cur_rules['teams']} - check config/club_aliases.json and the data")
    dump(f"{lgid}_current.json", current_payload(lgid, cur_season, seasons_data[cur_season], current,
                                                 current_source))
    done = list(teamgames)
    dp = lg.get("site", {}).get("default_past", {})
    if dp.get("season") not in teamgames or dp.get("team") not in teamgames.get(dp.get("season"), {}):
        print(f"WARNING: site.default_past {dp} is not in the data; the site will fall back to the latest season")
        dp = {}
    dump("meta.json", {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "leagues": {lgid: {"name": lg["name"], "seasons": done, "current_season": cur_season,
                           "first_season": done[0], "last_season": done[-1], "season_count": len(done),
                           "default_past": dp,
                           "rules": {s: rules_for(lg, s) for s in teamgames},
                           "sources": "footballcsv/england and openfootball/england (CC0)"}}})
    print(f"Current season source: {current_source}")
    print(f"OK: {len(teamgames)} seasons, {len(hist)} team-game rows, current season {cur_season}: {cur_matches} matches")


if __name__ == "__main__":
    try:
        main()
    except (ConfigError, UnknownClub) as e:
        sys.exit(f"STOPPED: {e}")
