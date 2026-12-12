"""Fetch the current season's results, clean them, merge into data/matches.csv and validate.

    python update_data.py                    # download from football-data.co.uk
    python update_data.py --local-file E0.csv   # use a CSV you downloaded by hand (football-data format)
    python update_data.py --source openfootball # fallback source (can lag: check the warnings)
"""
import argparse, io, re, sys, datetime as dt
import pandas as pd
import config as C

MATCH_COLS = ["season", "seq", "date", "home", "away", "home_goals", "away_goals", "source"]

# ------------------------------------------------------------------ fetchers
def _http_get(url: str) -> str:
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pl-relegation-tracker)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8-sig", errors="replace")

def parse_football_data(text: str, season: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text))
    need = {"Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"}
    if not need <= set(df.columns):
        raise ValueError(f"Unexpected columns in football-data file: {list(df.columns)[:12]}")
    df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])      # drop unplayed / blank rows
    d = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    out = pd.DataFrame({"season": season, "date": d.dt.strftime("%Y-%m-%d"),
                        "home": df.HomeTeam.map(C.clean_team), "away": df.AwayTeam.map(C.clean_team),
                        "home_goals": df.FTHG.astype(int), "away_goals": df.FTAG.astype(int),
                        "source": "football-data.co.uk"})
    return out

def parse_openfootball(text: str, season: str) -> pd.DataFrame:
    rows, cur_year, cur_date = [], None, None
    for line in text.splitlines():
        m = re.match(r"^\s+(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+)?([A-Z][a-z]{2})\s+(\d{1,2})(?:\s+(\d{4}))?\s*$", line)
        if m:
            cur_year = int(m[4]) if m[4] else cur_year
            mon = dt.datetime.strptime(m[2], "%b").month
            if cur_year is None: continue
            # a new calendar year starts after December
            if cur_date and mon < cur_date.month: cur_year += 1
            cur_date = dt.date(cur_year, mon, int(m[3])); continue
        g = re.match(r"^\s+(?:\d\d:\d\d\s+)?(.+?)\s+v\s+(.+?)\s+(\d+)-(\d+)\s*(?:\(|$)", line)
        if g and cur_date:
            rows.append((season, cur_date.isoformat(), C.clean_team(g[1]), C.clean_team(g[2]), int(g[3]), int(g[4]), "openfootball"))
    return pd.DataFrame(rows, columns=["season", "date", "home", "away", "home_goals", "away_goals", "source"])

def fetch_current(source: str, local_file: str | None) -> pd.DataFrame:
    s = C.CURRENT_SEASON
    if local_file:
        return parse_football_data(open(local_file, encoding="utf-8-sig").read(), s)
    if source == "football-data":
        return parse_football_data(_http_get(C.football_data_url(s)), s)
    return parse_openfootball(_http_get(C.openfootball_url(s)), s)

# ------------------------------------------------------------------ validation
def validate(m: pd.DataFrame, season: str) -> list[str]:
    """Return a list of problems (empty = clean). Historic seasons must be complete; the current one just consistent."""
    problems = []
    for s, g in m.groupby("season"):
        teams = pd.concat([g.home, g.away]).value_counts()
        full = C.GAMES_IN_SEASON.get(s, 38); n_teams = full // 2 + 1
        if (g[["home_goals", "away_goals"]] < 0).any().any(): problems.append(f"{s}: negative goals")
        if (g[["home_goals", "away_goals"]] > 15).any().any(): problems.append(f"{s}: implausible score >15 goals")
        if (g.home == g.away).any(): problems.append(f"{s}: team plays itself")
        if g.duplicated(["home", "away"]).any(): problems.append(f"{s}: duplicate fixture(s): " +
                       ", ".join(f"{a} v {b}" for a, b in g[g.duplicated(['home','away'], keep=False)][['home','away']].drop_duplicates().itertuples(index=False)))
        if s != season:
            if len(teams) != n_teams: problems.append(f"{s}: {len(teams)} teams, expected {n_teams}")
            if teams.min() != full or teams.max() != full: problems.append(f"{s}: games per team {teams.min()}-{teams.max()}, expected {full}")
        else:
            if len(teams) > 20: problems.append(f"{s}: {len(teams)} teams in current season (name mismatch?): " + ", ".join(sorted(teams.index)))
            if teams.max() - teams.min() > 3: problems.append(f"{s}: games played differ by {teams.max()-teams.min()} between teams (stale or partial data?)")
            last = pd.to_datetime(g.date, errors="coerce").max()
            if pd.notna(last) and (pd.Timestamp.today() - last).days > 14:
                problems.append(f"{s}: newest result is {last.date()} ({(pd.Timestamp.today()-last).days} days old): fine in an international break, otherwise stale")
    return problems

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["football-data", "openfootball"], default="football-data")
    ap.add_argument("--local-file")
    ap.add_argument("--dry-run", action="store_true", help="validate but do not overwrite data/matches.csv")
    a = ap.parse_args()

    path = C.DATA / "matches.csv"
    hist = pd.read_csv(path)
    hist = hist[hist.season != C.CURRENT_SEASON]

    try:
        cur = fetch_current(a.source, a.local_file)
    except Exception as e:                                    # network failure, 404 before season starts, changed format...
        print(f"!! Could not fetch {C.CURRENT_SEASON} data: {e}\n   Keeping the existing file. Try --local-file or --source openfootball.")
        sys.exit(1)
    cur = cur.sort_values("date", kind="stable").reset_index(drop=True)
    cur["seq"] = range(len(cur))
    new = pd.concat([hist, cur[MATCH_COLS]], ignore_index=True)

    problems = validate(new, C.CURRENT_SEASON)
    teams = pd.concat([cur.home, cur.away]).value_counts()
    print(f"{C.CURRENT_SEASON}: {len(cur)} matches, {len(teams)} teams, games per team {teams.min()}-{teams.max()}, "
          f"latest result {cur.date.max()} (source: {cur.source.iloc[0] if len(cur) else 'n/a'})")
    for p in problems: print("  CHECK:", p)
    hard = [p for p in problems if "newest result" not in p]
    if hard:
        print("Data failed validation; matches.csv NOT updated. Fix the issues above (usually a team-name alias in config.py)."); sys.exit(2)
    if not a.dry_run:
        new.to_csv(path, index=False); print(f"Wrote {path}")

if __name__ == "__main__":
    main()
