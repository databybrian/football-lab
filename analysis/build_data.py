#!/usr/bin/env python3
"""Football Lab - build the JSON files the site reads.

Run from the repo root:   python analysis/build_data.py
Only the Python standard library is used. Downloads (once) into data/raw/.
"""
import csv, json, re, sys, urllib.request
from datetime import datetime, date, timezone
from pathlib import Path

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


def canon(name, aliases):
    n = name.strip()
    n = re.sub(r"\s+(AFC|FC)$", "", n)
    n = aliases.get(n, n)
    return aliases.get(n, n)


def parse_fc(path, aliases):
    """footballcsv: Round,Date,Team 1,FT,Team 2 ; returns [(date, home, away, hg, ag)]"""
    out = []
    for i, r in enumerate(csv.DictReader(open(path, encoding="utf-8"))):
        ft = (r.get("FT") or "").replace("\u2013", "-").strip()
        m = re.match(r"^(\d+)-(\d+)$", ft)
        if not m:
            continue
        d = datetime.strptime(re.sub(r"\s*\(.*?\)", "", r["Date"]).strip(), "%a %b %d %Y").date()
        out.append((d, i, canon(r["Team 1"], aliases), canon(r["Team 2"], aliases),
                    int(m.group(1)), int(m.group(2))))
    return out


def parse_of(path, aliases, season):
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
        body = re.sub(r"^\s*\d\d:\d\d\s+", "", line).strip()
        m = re.match(r"^(.+?)\s+v\s+(.+?)\s+(\d+)-(\d+)(?:\s*\(|\s*$)", body)
        if m:
            h, a, hg, ag = m.group(1), m.group(2), m.group(3), m.group(4)
        else:
            m = re.match(r"^(.+?)\s+(\d+)-(\d+)(?:\s*\([^)]*\))?\s+(.+?)$", body)
            if not m:
                continue
            h, hg, ag, a = m.group(1), m.group(2), m.group(3), m.group(4)
        if cur is None:
            continue
        out.append((cur, i, canon(h, aliases), canon(a, aliases), int(hg), int(ag)))
    return out


def parse_fduk(path, aliases):
    """football-data.co.uk E0.csv: Date (dd/mm/yy or dd/mm/yyyy), HomeTeam, AwayTeam, FTHG, FTAG."""
    out = []
    for i, r in enumerate(csv.DictReader(open(path, encoding="utf-8-sig"))):
        if not r.get("FTHG", "").strip() or not r.get("Date", "").strip():
            continue
        ds = r["Date"].strip()
        d = datetime.strptime(ds, "%d/%m/%Y" if len(ds) == 10 else "%d/%m/%y").date()
        out.append((d, i, canon(r["HomeTeam"], aliases), canon(r["AwayTeam"], aliases),
                    int(r["FTHG"]), int(r["FTAG"])))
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
    for d, _, h, a, hg, ag in matches:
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


def main():
    lgid = "epl"
    lg = CFG["leagues"][lgid]
    cur_season = lg["current_season"]
    aliases = lg["aliases"]
    src_fc, src_of = lg["sources"]["footballcsv"], lg["sources"]["openfootball"]

    seasons_data = {}
    current_source = "openfootball"
    for s in season_list(*src_fc["seasons"]):
        dec = f"{int(s[:4]) // 10 * 10}s"
        p = RAW / "fc" / f"{s}.csv"
        fetch(src_fc["url"].format(decade=dec, season=s), p)
        seasons_data[s] = parse_fc(p, aliases)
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
                seasons_data[s] = parse_fduk(p, aliases)  # reads only date, teams, full-time goals
                current_source = "football-data.co.uk"
                continue
            except Exception as e:
                print(f"WARNING: football-data.co.uk failed ({e}); falling back to openfootball for {s}")
        p = RAW / "of" / f"{s}.txt"
        # the in-progress season is re-downloaded on every run
        if s == cur_season and p.exists():
            p.unlink()
        fetch(src_of["url"].format(season=s), p)
        seasons_data[s] = parse_of(p, aliases, s)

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
        print(f"WARNING: current season has {len(cur_rows)} team names, expected {cur_rules['teams']} - add a missing alias to config/leagues.json")
    cur_tab = sorted(cur_rows, key=lambda t: (-cur_pts[t], -(cur_gf[t] - cur_ga[t]), -cur_gf[t], t))
    dump(f"{lgid}_current.json", {"league": lgid, "season": cur_season, "complete": False,
        "matches_played": cur_matches, "source": current_source, "rules": cur_rules,
        "table": [{"team": t, "played": len(cur_rows[t]), "pts": cur_pts[t],
                   "cum": cur_rows[t]} for t in cur_tab]})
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
    main()
