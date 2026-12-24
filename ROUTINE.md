# Routine: weekly updates, digest, and season rollover

Plain steps for running and maintaining Football Lab. Run every command from the repo root in Git Bash.

## Weekly / Scheduled (automatic)

The workflow `Update data` (`.github/workflows/update.yml`) runs via `workflow_dispatch` only: `cron-job.org` calls it through the GitHub API every **Monday, Tuesday and Thursday at 04:15 UTC (07:15 EAT)** in-season, and monthly in the off-season. There is deliberately no `schedule:` in the file (see the comment at the top of `update.yml`); do not add one while the cron-job.org job exists, or the digest is sent twice.

The digest is emailed and posted to Telegram on **Tuesday** runs only, and only then is `data/digest_state.json` saved, so it covers the whole week. Telegram needs the secrets `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`; without them the step is skipped. A failed send shows as a warning and is not retried. To test, use Run workflow and tick **telegram_test**.

Each run:
1. Downloads the current season from `football-data.co.uk` (with `openfootball` fallback) and rebuilds `data/*.json`.
2. Builds target lines (`data/epl_targets.json`) and runs `analysis/check_stage3.py`.
3. Runs `analysis/matchweek_digest.py --out-dir outputs`. It compares the current table with `data/digest_state.json` (the last saved state, committed with the data) and writes the digest; the first run of a season only saves a starting point.
4. Commits only `data/*.json` (never `outputs/` or `data/raw/`) and asks GitHub Pages to rebuild if results or the digest state changed.
5. On Tuesdays only: emails the digest (HTML with a plain-text copy, no attachment), even if an earlier step failed, then posts the same text to Telegram if there are new matches.

To run it by hand: GitHub, **Actions** tab, **Update data**, **Run workflow**.

What to look at afterwards (Actions tab, open the latest run):
1. Green tick: done. A yellow warning line means read the log.
2. `"football-data.co.uk download failed ... openfootball"`: the site still updated, but from `openfootball`, which can lag by days and has no card columns, so the cards disappear from the table until the next good run. Run it again later.
3. Red cross in "Check numbers": nothing was committed. Read which check failed. A pinned number changing means the data or config is wrong; do not override it.
4. `"No new results. Nothing to commit."`: no new results since the last run. Normal.

## If you must do it by hand

    git pull
    python analysis/validate_config.py
    python analysis/build_data.py
    python analysis/build_targets.py
    python analysis/check_stage3.py
    python analysis/check_discipline.py
    python analysis/check_teamstats.py
    python analysis/check_tablemove.py
    python analysis/check_seasonstory.py
    python analysis/check_overview.py
    python analysis/matchweek_digest.py --out-dir outputs --dry-run   # keeps the week's changes for Tuesday
    git status
    git add data/*.json
    git commit -m "Data update"
    git push origin main

In the build log, `Current season source: football-data.co.uk` should show and there should be no `PROBLEMS` or `WARNING`. `git status` must never list `data/raw/` or `outputs/`.

## A new club spelling (the log says "STOPPED: unknown club name")

The message gives the spelling and the file it came from. Nothing is committed until it is fixed.

1. Open `config/club_aliases.json`.
2. Add the spelling to that club's list, for example `"Nottingham Forest": ["Nott'm Forest", "Nottm Forest"]`. A club that is new to the project gets its own line: `"Display name": []`.
3. Run `python analysis/validate_config.py`, then the build steps above.

## A rule change (teams, games or relegation places)

Add the season to `season_overrides` in `config/leagues.json` with `teams`, `games` and `rel_spots`. The build stops with `PROBLEMS` if the data and the config disagree, so fix the config, not the data.

## A points deduction or restoration

Add a dated event to `point_events` for that season in `config/leagues.json`:

    {"team": "Manchester City", "date": "YYYY-MM-DD", "delta": -9, "note": "short reason"}

`delta` is negative for a deduction and positive for a restoration on appeal. The event counts from the first game after its date. Verify the date and amount against the club or league statement first. Rebuild and check.

## Off-season & new season rollover (after the last match of the finished season)

1. In `cron-job.org`, switch the schedule to **monthly (for example the last Tuesday at 04:15 UTC)** until the new season is configured.
2. When the new season is ready in `config/leagues.json`: set `current_season` to the new season, and move the `openfootball` `seasons` range end to the new season.
3. Delete the cached `openfootball` file for the finished season on your computer if still present: `data/raw/of/<finished season>.txt`.
4. Add `season_overrides` or `point_events` if the rules changed, and newly promoted clubs or spellings to `config/club_aliases.json`.
5. Run `build_data.py`, `build_targets.py`, and `check_stage3.py`.
6. The pinned numbers must still pass. The snapshot group will print `INFO` lines because the season count changed: read them, then in `analysis/check_stage3.py` set `SNAP_SEASON` to the new last finished season and update the snapshot values.
7. Commit `config/leagues.json`, `analysis/check_stage3.py`, and `data/*.json`, then switch `cron-job.org` back to **Monday, Tuesday and Thursday at 04:15 UTC**.

The page text (season range, season count, default past season, built date) comes from `data/meta.json`, so `index.html` needs no edit.

## Never

* Never commit `data/raw/` or `outputs/` or upload raw files anywhere. The `football-data.co.uk` originals include odds columns.
* Never read the odds columns.
* Never override a failing pinned check to make a run go green.

## Next match card
After changing the card or `data/epl_h2h.json`, run `python analysis/check_next.py` (recounts venue records and past meetings).
