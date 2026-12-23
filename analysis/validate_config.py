#!/usr/bin/env python3
"""Check config/leagues.json and config/club_aliases.json before a build.

    python analysis/validate_config.py                  check the config files
    python analysis/validate_config.py E1.csv E2.csv    also check the club names in downloaded CSVs
"""
import csv
import json
import sys
from datetime import date
from pathlib import Path

from clubs import CONFIG, ConfigError, UnknownClub, club_problems, load_clubs, read_json


def seasons(first, last):
    return [f"{y}-{(y + 1) % 100:02d}" for y in range(int(first[:4]), int(last[:4]) + 1)]


def league_problems(lid, lg, known, data_dir):
    at, out = f"leagues.json, {lid}", []
    if "aliases" in lg:
        out.append(f'{at}: move the "aliases" block into club_aliases.json. It is not read here.')
    out += [f'{at}: "{k}" is missing.' for k in ("name", "first_season", "current_season", "sources", "default_rules") if k not in lg]
    used = [y for src in lg.get("sources", {}).values() if "seasons" in src for y in seasons(*src["seasons"])]
    current = lg.get("current_season")
    if current and used and current not in used:
        out.append(f"{at}: current_season {current} is outside every source's season range. Extend the range.")
    for k in ("teams", "games", "rel_spots"):
        v = lg.get("default_rules", {}).get(k)
        if not isinstance(v, int) or v <= 0:
            out.append(f"{at} default_rules: {k} must be a whole number above 0.")
    for season, events in lg.get("point_events", {}).items():
        for e in events:
            missing = [k for k in ("team", "date", "delta", "note") if k not in e]
            if missing:
                out.append(f"{at} point_events {season}: an event is missing {', '.join(missing)}.")
                continue
            if e["team"] not in known:
                out.append(f'{at} point_events {season}: "{e["team"]}" is not a club name in club_aliases.json. '
                           "Use the club's display name.")
            try:
                date.fromisoformat(e["date"])
            except ValueError:
                out.append(f'{at} point_events {season}: bad date "{e["date"]}". Use YYYY-MM-DD.')
    past, built = lg.get("site", {}).get("default_past"), data_dir / f"{lid}_teamgames.json"
    if past and built.exists():
        teams = json.loads(built.read_text(encoding="utf-8"))["seasons"].get(past.get("season"), {})
        if past.get("team") not in teams:
            out.append(f"{at} site.default_past: {past.get('team')} in {past.get('season')} is not in {built.name}.")
    route = lg.get("lens_routing", {})
    if route.get("title_max_position", 0) > route.get("top4_max_position", 99):
        out.append(f"{at} lens_routing: title_max_position is greater than top4_max_position.")
    if not 0 <= route.get("min_share", 0) <= 1:
        out.append(f"{at} lens_routing: min_share must be between 0 and 1.")
    return out


def name_problems(files):
    """Optional: check the club names in downloaded football-data.co.uk CSVs. Reads only HomeTeam and AwayTeam."""
    clubs, out = load_clubs(), []
    for f in files:
        with open(f, encoding="utf-8-sig") as fh:
            for name in sorted({r[k].strip() for r in csv.DictReader(fh) for k in ("HomeTeam", "AwayTeam") if r[k].strip()}):
                try:
                    clubs.name(name, f.name)
                except UnknownClub as e:
                    out.append(str(e))
    return out


def problems_in(folder):
    problems, data = [], {}
    for name in ("club_aliases.json", "leagues.json"):
        try:
            data[name] = read_json(folder / name)
        except ConfigError as e:
            problems.append(str(e))
    if problems:
        return problems
    problems = club_problems(data["club_aliases.json"])
    known = data["club_aliases.json"].get("clubs", {})
    leagues = data["leagues.json"].get("leagues") or {}
    if not leagues:
        problems.append("leagues.json: no leagues found.")
    for lid, lg in leagues.items():
        problems += league_problems(lid, lg, known, folder.parent / "data")
    return problems


if __name__ == "__main__":
    args = [Path(a) for a in sys.argv[1:]]
    folder = next((a for a in args if a.is_dir()), CONFIG)
    files = [a for a in args if not a.is_dir()]
    found = problems_in(folder)
    if not found and files:
        found = name_problems(files)
    if found:
        sys.exit("CONFIG PROBLEMS:\n  " + "\n  ".join(found))
    print("Config OK" + (f"; every club name in {len(files)} CSV file(s) is known" if files else ""))
