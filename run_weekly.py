"""Run once per game week:   python run_weekly.py [--no-fetch] [--local-file E0.csv]"""
import argparse, subprocess, sys
import pandas as pd
import config as C, analysis as A, charts as CH

ap = argparse.ArgumentParser(); ap.add_argument("--no-fetch", action="store_true"); ap.add_argument("--local-file")
ap.add_argument("--source", default="football-data"); args = ap.parse_args()

if not args.no_fetch:
    cmd = [sys.executable, "update_data.py", "--source", args.source] + (["--local-file", args.local_file] if args.local_file else [])
    if subprocess.run(cmd, cwd=C.ROOT).returncode != 0: sys.exit("Update step failed: nothing generated.")

m = pd.read_csv(C.DATA / "matches.csv")
ts = A.build_team_seasons(m)
hist = ts[ts.season != C.CURRENT_SEASON]; cur = ts[ts.season == C.CURRENT_SEASON]
if cur.empty: sys.exit(f"No {C.CURRENT_SEASON} results in data/matches.csv yet.")
th = A.thresholds(hist); ref = A.safety_reference(hist)
table = A.current_table(ts, C.CURRENT_SEASON)
a = A.assess(table, th, hist, season_games=C.GAMES_IN_SEASON.get(C.CURRENT_SEASON, 38))

gw = int(table.played.max()); asof = pd.to_datetime(cur.date, errors="coerce").max()
asof_s = asof.strftime("%d %b %Y") if pd.notna(asof) else pd.Timestamp.today().strftime("%d %b %Y")
folder = C.OUT / f"GW{gw:02d}_{(asof if pd.notna(asof) else pd.Timestamp.today()).strftime('%Y-%m-%d')}"; folder.mkdir(parents=True, exist_ok=True)
footer = (f"Premier League {C.CURRENT_SEASON}, after game week {gw} (data to {asof_s}). \n"
          f"Historical lines: all {th.team_seasons.iloc[0]} team-seasons, 1992-93 to {sorted(hist.season.unique())[-1]}. "
          f"Sources: football-data.co.uk, footballcsv, openfootball.")

C.DATA.mkdir(exist_ok=True)
table.to_csv(folder / "table.csv", index=False); a.to_csv(folder / "assessment.csv", index=False); th.to_csv(C.DATA / "thresholds.csv", index=False)
ts.to_csv(C.DATA / "team_season_points.csv", index=False)
log = a[["team", "played", "points", "status", "hist_share_relegated", "proj_final_season_pace"]].assign(season=C.CURRENT_SEASON, as_of=asof_s)
logp = C.DATA / "weekly_log.csv"
if logp.exists(): log = pd.concat([pd.read_csv(logp), log]).drop_duplicates(["season", "team", "played"], keep="last")
log.to_csv(logp, index=False)

CH.chart_lines(a, th, cur, footer, folder / "01_relegation_lines.png")
CH.chart_gap(a, footer, folder / "02_gap_to_safety.png")
CH.chart_history(a, footer, folder / "03_what_history_says.png")
CH.chart_projection(a, ref, footer, folder / "04_projected_finish.png")

f = CH.fight_set(a, 9).sort_values("points")
lines = [f"# Premier League relegation battle: game week {gw} ({asof_s})", "",
         "| Team | Pos | Pts (played) | Gap to 17th | Status | Went down historically* | Projected finish (season / last-10 pace) |", "|---|---|---|---|---|---|---|"]
for r in f.itertuples():
    sh = f"{r.hist_relegated_at_or_below}/{r.hist_teams_at_or_below} ({r.hist_share_relegated:.0%})" if r.hist_teams_at_or_below else "n/a"
    lines.append(f"| {r.team} | {r.pos} | {r.points} ({r.played}) | {'0' if r.gap_to_17th == 0 else format(r.gap_to_17th, '+d')} | {r.status} | {sh} | {r.proj_final_season_pace:.0f} / {r.proj_final_form:.0f} |")
lines += ["", "*Teams since 1992-93 on this many points or fewer after the same number of games.",
          f"Reference: lowest total ever to survive = {ref['lowest_survivor']}; typical 17th place = {ref['median_last_safe']:.0f}.",
          "Early-season lines (before about game 8) and any comparison with fewer than 12 historical teams are noisy.", ""]
(folder / "weekly_summary.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines)); print(f"\nSaved to {folder}")
