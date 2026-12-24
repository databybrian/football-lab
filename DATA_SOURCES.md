# Data sources and verification

| Seasons | Source | Licence |
| --- | --- | --- |
| 1992-93 to 2020-21 | github.com/footballcsv/england (`eng.1.csv` per season) | CC0 1.0 |
| 2021-22 to the last finished season | github.com/openfootball/england (`1-premierleague.txt`) | CC0 1.0 |
| Current season, twice weekly | football-data.co.uk `E0.csv` (match fields and cards, never odds). openfootball is the fallback | See below |
| Current season fixtures (matchday, opponent, home or away, date window) | github.com/openfootball/england, schedule file for the current season | CC0 / public domain |

Everything is fetched by `analysis/build_data.py` into `data/raw/`, which is never committed. The site reads only derived files: `data/*.json`.

## football-data.co.uk: what the site says, checked 14 December 2026

Pages read: https://football-data.co.uk/englandm.php, https://football-data.co.uk/notes.txt and https://football-data.co.uk/disclaimer.php.

- The England data page says "My data is free" (and promotes a paid API from a partner). It describes the CSV files as meant for quantitative testing of betting systems in spreadsheet applications.
- `notes.txt` is a column key and a list of the sources the files were compiled from. It contains no licence wording.
- The disclaimer page is a liability and gambling disclaimer. It contains no licence wording.
- None of the three pages grants or forbids reuse or republication of results, and the data is not under an open licence. Do not describe it as CC0 or openly licensed.

**Owner's position:** using match results and cards only, for analysis, with attribution in every output and without publishing their original files, is acceptable. This is the owner's reading; football-data.co.uk has not confirmed it in writing. If certainty is wanted, ask through https://football-data.co.uk/contact.php and file the reply here.

**What the project does to stay inside that position:**

- Only these columns are read: Date, Time, HomeTeam, AwayTeam, FTHG, FTAG, FTR, HTHG, HTAG, HY, AY, HR, AR, and since Stage 3i HS, AS, HST, AST, HxG, AxG (shots, shots on target and expected goals, used only by the Team stats card; the notes file names BBC, Flashscore, ESPN Soccer, Bundesliga.de, Gazzetta.it and Football.fr as match-statistics sources but does not say which supplies which statistic, including xG) (since Stage 3c; half-time scores are shown on the page and in the team card only; cards are shown in the Discipline card as plain counts and card points and feed no line of the title, top-four or relegation analysis). No odds column is ever read, and `check_stage3.py` fails if one is ever stored.
- If the football-data.co.uk download fails, the build uses openfootball: the same results and goals, without the card columns, and the site simply leaves the cards out.
- Raw CSV files are never committed or uploaded: `data/raw/` is in `.gitignore`, and the Action stages only `data/*.json` and refuses to commit anything else.
- The published JSON holds cumulative points and goal difference per club per game, a compact list of the match fields above and the card totals, not their files.
- football-data.co.uk is credited in the page, the share cards, the Discipline card, the Team stats card and the README.
- Cards (Stage 3h): HY, AY, HR and AR are counts per club per match. A second-yellow dismissal is recorded as one red card and the player's first yellow is not counted; this was checked against the match report of Everton 1-0 Ipswich (19 September 2026): Ipswich show 1 yellow and 1 red, and the report has Fatawu's two yellows plus Flemming's yellow. Cards are as shown in the match: a later appeal (for example the overturned red in Liverpool 4-0 Manchester United, 22 November 2026) does not change the counts. The data hold no player, minute or reason, so none is shown.

**Cleanup done on 14 December 2026:** an earlier commit had tracked `data/raw/current/E0.csv`, an original file that includes odds columns. It was removed from tracking; see GIT-STEPS.md for the optional history purge.

## Fixtures (Stage 3d, with played matchdays in Stage 3e)

Fixtures: openfootball/england schedule (public domain, read 19 Dec 2026). Its README says: "The football.db schema, data and scripts are dedicated to the public domain. Use as you please with no restrictions whatsoever."

- Built by `analysis/build_fixtures.py` into `data/epl_fixtures.json` from `data/epl_current.json` and `config/leagues.json`.
- Used only for matchday, opponent, home or away, and a date window. Dates are provisional until the league confirms them: the schedule holds placeholder days and times (on 19 Dec 2026, 19 of the 23 remaining matchdays had all 10 games on one date). No kick-off times are written and the site says "around".
- `played_gw` holds, per club, the schedule round of each game already played, so a played game can show its matchday and date. A club is included only when its played games in the schedule match `epl_current.json` one for one; otherwise the site shows "Game N".
- The site shows fixtures only when the file is valid: it loads within 4 seconds, the season is the current season, `complete` is true, the columns are n, gw, opp, ha, the build date is within 14 days of `meta.generated`, and each club's next game number and games left match the results. A club that fails the check loses its fixtures and other clubs keep theirs. Anything else hides fixtures silently.
- If the download fails the previous file is kept. The build stops only when there is no previous file or the schedule is bad (unknown club, weekday mismatch).

## Checks run when the data was first built

1. Every completed season has the right number of teams and games per team (38; 42 in 1992-95), no duplicate fixtures, no impossible scores. `build_data.py` enforces this on every run.
2. Relegated teams computed from the results matched an independent published list (NBC Sports, 34 of 34 seasons, including four relegated in 1994-95 and the 2025-26 relegations).
3. 2000-01 to 2020-21: footballcsv and openfootball agreed on all 7,980 results (0 differences).
4. Hand-check, 1996-97 (single-source season): complete final table (P, W, D, L, GF, GA, Pts) for all 20 teams equals RSSSF's, including Middlesbrough's 3-point deduction.
5. Spot facts from published sources: Derby 11 pts (2007-08), West Ham 39 pts / GD -19 (2025-26), Everton 40, Forest 32, Luton 26 (2023-24), Portsmouth 19 (2009-10): all match.

Not independently checked: individual results for 1992-93 to 1999-00 and 2021-22 to 2025-26 (single source each; counts, relegation outcomes and the 1996-97 table verified, other seasons' tables not). Points deductions are entered by hand in `config/leagues.json`, with a date and a note.

## Pinned numbers

`analysis/check_stage3.py` pins numbers that must not change when the data is rebuilt, and separates them from numbers that grow with each season. See ROUTINE.md.

## football-data.org (coming matches)
`data/epl_kickoffs.json` holds match id, `utcDate` (unchanged), status, matchday, venue (when supplied), clubs and `lastUpdated`. The page converts `utcDate` to the viewer's local time. The API key is the `FOOTBALL_DATA_TOKEN` secret and is never committed. Attribution on the card: "Data provided by football-data.org".
