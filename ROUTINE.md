# Routine: weekly updates and season rollover

Plain steps for the days the weekly Action cannot do the job. Run every command from the repo root in Git Bash.

## Weekly (automatic)

The Action `Update data` runs every Monday and Thursday (03:00 UTC, 06:00 EAT). It downloads the current season from football-data.co.uk (match fields and cards), rebuilds `data/\*.json`, runs the checks and commits only `data/\*.json`, and only if results changed. It never commits `data/raw/`.

To run it by hand: GitHub, Actions tab, Update data, Run workflow.

What to look at afterwards (Actions tab, open the latest run):

1. Green tick: done. A yellow warning line means read the log.
2. "football-data.co.uk download failed ... openfootball": the site still updated, but from openfootball, which can lag by days and has no card columns, so the cards disappear from the table until the next good run. Run it again later.
3. Red cross in "Check numbers": nothing was committed. Read which check failed. A pinned number changing means the data or config is wrong; do not override it.
4. "Nothing to commit": no new results since the last run. Normal.

## If you must do it by hand

&#x20;   git pull
    python analysis/build\_data.py
    python analysis/build\_targets.py
    python analysis/check\_stage3.py
    git status
    git add data/\*.json
    git commit -m "Data update"
    git push origin main


In the build log, `Current season source: football-data.co.uk` should show and there should be no PROBLEMS or WARNING. `git status` must never list `data/raw/`.

## A new club spelling (the log says "team names, expected 20")

1. Find the spelling the source uses in the log or in `data/raw/current/E0.csv` (kept on your computer only).
2. Add it to `aliases` in `config/leagues.json`, for example `"Nott'm Forest": "Nottingham Forest"`.
3. Run the build steps above.

## A rule change (teams, games or relegation places)

Add the season to `season\_overrides` in `config/leagues.json` with `teams`, `games` and `rel\_spots`. The build stops with PROBLEMS if the data and the config disagree, so fix the config, not the data.

## A points deduction or restoration

Add a dated event to `point\_events` for that season in `config/leagues.json`:

&#x20;   {"team": "Manchester City", "date": "YYYY-MM-DD", "delta": -9, "note": "short reason"}


`delta` is negative for a deduction and positive for a restoration on appeal. The event counts from the first game after its date. Verify the date and amount against the club or league statement first. Rebuild and check.

## New season (after the last match of the finished season)

1. In `config/leagues.json`: set `current\_season` to the new season, and move the openfootball `seasons` range end to the new season.
2. Delete the cached openfootball file for the finished season on your computer: `data/raw/of/<finished season>.txt`.
3. Add `season\_overrides` or `point\_events` if the rules changed, and `aliases` for newly promoted clubs.
4. Run `build\_data.py`, `build\_targets.py` and `check\_stage3.py`.
5. The pinned numbers must still pass. The snapshot group will print INFO lines because the season count changed: read them, then in `analysis/check\_stage3.py` set `SNAP\_SEASON` to the new last finished season and update the snapshot values.
6. Commit `config/leagues.json`, `analysis/check\_stage3.py` and `data/\*.json`.

The page text (season range, season count, default past season, built date) comes from `data/meta.json`, so `index.html` needs no edit.

## Never

* Never commit `data/raw/` or upload raw files anywhere. The football-data.co.uk originals include odds columns.
* Never read the odds columns.
* Never override a failing pinned check to make a run go green.

