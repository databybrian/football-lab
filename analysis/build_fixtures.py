#!/usr/bin/env python3
"""Football Lab - remaining fixtures for the current season.

Run from the repo root (any time after build_data.py):
    python analysis/build_fixtures.py
    python analysis/build_fixtures.py --from-file path/to/1-premierleague.txt   # offline, for testing

Reads   data/epl_current.json, config/leagues.json   (nothing else is read, and no existing JSON is changed)
Fetches the season schedule from openfootball/england (CC0), the same source the build already lists as a fallback.
Writes  data/epl_fixtures.json

For every club: its played games' matchday numbers (played_gw) and its remaining league games in date order, each with the club's own game number (n), the matchday
(gw), the opponent and H or A. Each matchday carries the first and last date the schedule gives it. No kick-off times
are written: until the league confirms them, the schedule holds placeholder days and times, so only the matchday and the
date window are used, and the site should say "around". A game counts as remaining when it is not in epl_current.json
and has no score in the schedule file.

Safety rules
  * Club names are matched to the names in epl_current.json (config/club_aliases.json, see analysis/clubs.py).
    An unmatched club stops the build.
  * Every date is checked against its weekday in the file; a mismatch stops the build.
  * If the download fails, the previous data/epl_fixtures.json is kept (exit 0). With no previous file the build fails.
  * A club whose remaining count is not games minus played is reported, and the file is marked complete: false.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from clubs import ConfigError, UnknownClub, load_clubs

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DATE_LINE = re.compile(r"^\s+(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Z][a-z]{2})\s+(\d{1,2})(?:\s+(\d{4}))?\s*$")
MATCH_LINE = re.compile(
    r"^\s+(?:(\d{1,2}:\d{2})\s+)?(.+?)\s+v\s+(.+?)(?:\s+(\d+)-(\d+)(?:\s+\(\d+-\d+\))?)?\s*$")
HEADER_DATE = re.compile(r"^#\s*Dates?\s+\w{3}\s+\w{3}\s+\d{1,2}\s+(\d{4})")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def fetch(url: str, timeout: float = 30.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "football-lab-fixtures/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def make_namer(clubs, known: set, source: str):
    def name(raw: str) -> str:
        club = clubs.name(raw, source)  # UnknownClub if the spelling is not in config/club_aliases.json
        if club not in known:
            raise ValueError(f"{club} is in {source} but not in this season's table")
        return club
    return name


def parse_schedule(text: str, namer):
    """Returns a list of dicts: date (ISO), home, away, score (tuple) or None, round (matchday)."""
    year = None
    for line in text.splitlines()[:12]:
        m = HEADER_DATE.match(line)
        if m:
            year = int(m.group(1))
            break
    if year is None:
        raise ValueError("could not read the season's first year from the file header")
    out, cur_date, rnd, last_month = [], None, 0, 0
    skipped = []
    for ln, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("\u25aa") or s.startswith("»"):
            mm = re.search(r"(\d+)\s*$", s)
            rnd = int(mm.group(1)) if mm else rnd
            continue
        d = DATE_LINE.match(line)
        if d:
            wd, mon, day, yr = d.group(1), MONTHS[d.group(2)], int(d.group(3)), d.group(4)
            if yr:
                year = int(yr)
            elif mon < last_month:
                year += 1
            last_month = mon
            cur_date = date(year, mon, day)
            if WEEKDAYS[cur_date.weekday()] != wd:
                raise ValueError(f"line {ln}: the file says {wd} {d.group(2)} {day}, but that date is a {WEEKDAYS[cur_date.weekday()]} in {year}")
            continue
        if not s or s.startswith("#") or s.startswith("=") or s.startswith("("):
            continue
        m = MATCH_LINE.match(line)
        if m and cur_date:
            out.append({"date": cur_date.isoformat(), "home": namer(m.group(2)), "away": namer(m.group(3)),
                        "score": (int(m.group(4)), int(m.group(5))) if m.group(4) else None, "round": rnd})
        elif " v " in line:
            skipped.append(ln)
    if skipped:
        print(f"warning: {len(skipped)} line(s) with ' v ' were not read (first: line {skipped[0]})")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-file", help="read the schedule from a local file instead of downloading it")
    ap.add_argument("--out", default=str(DATA / "epl_fixtures.json"))
    args = ap.parse_args()
    out_path = Path(args.out)

    cur = load_json(DATA / "epl_current.json")
    cfg = load_json(ROOT / "config" / "leagues.json")["leagues"]["epl"]
    season, N = cur["season"], cur["rules"]["games"]
    table = {r["team"]: r for r in cur["table"]}
    cols = cur["match_columns"]
    ih, ia = cols.index("home"), cols.index("away")
    played_pairs = {(m[ih], m[ia]) for m in cur["matches"]}

    url = cfg["sources"]["openfootball"]["url"].format(season=season)
    try:
        text = Path(args.from_file).read_text(encoding="utf-8") if args.from_file else fetch(url)
    except Exception as e:
        if out_path.exists():
            print(f"fixtures: download failed ({type(e).__name__}); kept the previous {out_path.name}")
            return 0
        print(f"fixtures: download failed ({type(e).__name__}) and there is no previous file", file=sys.stderr)
        return 1

    try:
        games = parse_schedule(text, make_namer(load_clubs(), set(table), args.from_file or url))
    except (ConfigError, UnknownClub) as e:
        print(f"fixtures: STOPPED: {e}", file=sys.stderr)
        return 3  # the workflow fails on this code; other fixture errors never block it
    except ValueError as e:
        print(f"fixtures: {e}", file=sys.stderr)
        return 1

    seen = set()
    for g in games:
        if (g["home"], g["away"]) in seen:
            print(f"fixtures: {g['home']} v {g['away']} appears twice in the schedule", file=sys.stderr)
            return 1
        seen.add((g["home"], g["away"]))
    if len(games) != len(table) * (len(table) - 1):
        print(f"warning: the schedule has {len(games)} games; {len(table) * (len(table) - 1)} expected")

    ahead = [g for g in games if g["score"] and (g["home"], g["away"]) not in played_pairs]
    remaining = [g for g in games if not g["score"] and (g["home"], g["away"]) not in played_pairs]
    remaining.sort(key=lambda g: (g["date"], g["round"], g["home"]))
    windows = {}
    for g in games:
        if g in remaining:
            w = windows.setdefault(g["round"], [g["date"], g["date"]])
            w[0], w[1] = min(w[0], g["date"]), max(w[1], g["date"])

    teams, problems, overdue = {}, [], 0
    today = datetime.now(timezone.utc).date().isoformat()
    latest = max((m[0] for m in cur["matches"]), default="")
    for t, row in sorted(table.items()):
        mine = [g for g in remaining if t in (g["home"], g["away"])]
        rows = []
        for i, g in enumerate(mine, 1):
            home = g["home"] == t
            rows.append([row["played"] + i, g["round"], g["away"] if home else g["home"], "H" if home else "A"])
            if g["date"] < today:
                overdue += 1
        teams[t] = rows
        if len(rows) != N - row["played"]:
            problems.append(f"{t}: {len(rows)} remaining, expected {N - row['played']}")

    # Matchday of every game already played, from the same schedule. A club is included only when its played games in
    # the schedule match epl_current.json one for one (same opponents, same home or away, same order); otherwise it is
    # left out and the site shows "Game n" for it.
    it = cols.index("time") if "time" in cols else None
    played_gw, skipped = {}, []
    for t, row in sorted(table.items()):
        mine = sorted((g for g in games if t in (g["home"], g["away"]) and (g["score"] or (g["home"], g["away"]) in played_pairs)),
                      key=lambda g: (g["date"], g["round"], g["home"]))
        actual = sorted((m for m in cur["matches"] if t in (m[ih], m[ia])),
                        key=lambda m: (m[0], m[it] if it is not None and m[it] else ""))
        same = len(mine) >= len(actual) == row["played"] and all(
            (g["home"], g["away"]) == (m[ih], m[ia]) for g, m in zip(mine, actual))
        if same:
            played_gw[t] = [g["round"] for g in mine[:len(actual)]]
        else:
            skipped.append(t)

    payload = {
        "league": "epl", "season": season, "built": today, "games": N,
        "source": "openfootball/england (CC0), schedule as published on the build date",
        "dates_note": "Provisional: the league confirms the exact day and kick-off later. Use the matchday and say 'around'.",
        "columns": ["n", "gw", "opp", "ha"],
        "matchdays": {str(k): v for k, v in sorted(windows.items())},
        "complete": not problems, "teams": teams, "played_gw": played_gw,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".json.tmp")  # write, then rename: a failed run can never leave a half-written file
    tmp.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    tmp.replace(out_path)

    first = next(iter(teams.values()), [])
    total = sum(len(v) for v in teams.values())
    print(f"fixtures: {season}: {len(remaining)} games still to play, {total} club-fixtures, last result in epl_current {latest}")
    if ahead:
        print(f"note: the schedule file already has {len(ahead)} result(s) that epl_current.json does not; they are left out until it catches up")
    if overdue:
        print(f"note: {overdue} club-fixture(s) have a date before today and no result (postponed or waiting for the result)")
    for p in problems:
        print("warning:", p)
    if skipped:
        print(f"warning: matchdays of played games left out for {len(skipped)} club(s) (schedule and results do not line up): {', '.join(skipped)}")
    else:
        print(f"played matchdays: {len(played_gw)} clubs, all lined up with epl_current.json")
    mu = teams.get("Manchester United", [])
    if mu:
        def show(r):
            a, b = windows[r[1]]
            return f"game {r[0]} = matchday {r[1]}, {a if a == b else a + ' to ' + b}, {r[2]} ({r[3]})"
        print("worked values, Manchester United: next ->", " | ".join(show(r) for r in mu[:3]), "| last ->", show(mu[-1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
