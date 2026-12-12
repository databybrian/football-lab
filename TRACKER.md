# Premier League relegation-battle tracker

Run once per game week:

    pip install -r requirements.txt
    python run_weekly.py

It (1) downloads the current season's results, (2) cleans team names and validates the data,
(3) rebuilds the historical "point of no return" and 60% lines from every season since 1992-93,
(4) works out who is in the fight, and (5) writes four share-ready charts plus a summary table to
`outputs/GW<nn>_<date>/`.

Each week:
1. `python run_weekly.py`  (use `--local-file E0.csv` if you downloaded the file by hand, `--source openfootball` as a fallback)
2. Read any `CHECK:` lines it prints. Unknown team name -> add it to `ALIASES` in config.py.
3. Share the PNGs; `weekly_summary.md` is a ready-made table.

In August: change `CURRENT_SEASON` in config.py. Add new points deductions to `DEDUCTIONS`.
When a season finishes, it becomes part of the history automatically (the lines are rebuilt from every completed season).

Files: config.py (settings, aliases) · update_data.py (fetch/clean/validate) · analysis.py (tables, lines, status) ·
charts.py (4 charts) · run_weekly.py (the weekly entry point) · data/ (matches.csv, thresholds.csv, team_season_points.csv, weekly_log.csv) .

Definitions: "Point of no return" at game n = no team on that many points or fewer after n games has ever avoided relegation.
"60% line" = highest total at which >=60% of teams at/below it went down (never allowed to fall as games pass).
"In the fight" = within FIGHT_MARGIN (3) points of 17th place, or below it, or inside either line.
Lines before about game 8 are meaningless (small totals); comparisons with fewer than 12 historical teams are hatched in the charts.
