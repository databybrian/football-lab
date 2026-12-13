# Football Lab

A static web app that answers football-history questions with plain arithmetic on real results. The first module, the Relegation Reality Check, asks: a team is on P points after N games, is it really in a relegation fight? No model, no betting, no predictions. No server, no accounts, no tracking. Nothing you type leaves your browser.

Live demo: https://databybrian.github.io/football-lab/

![Sample share card made with Football Lab](examples/sample-card.png)

*A sample share card: Sunderland, 2013-14, after 13 games. The same numbers appear in the readout on the site.*

## Features

- **Current table with a verdict per club**: every team is compared with the lines at its own game number and marked *no-return*, *60% zone* or *above both*
- **Two-line chart**: the point of no return and the 60% line, game by game, with the team's own points on top. Drag the chart or use the slider to move through the season
- **In similar past cases**: how many past teams on a similar total after the same number of games were relegated, always shown as *k of n* with a 95% interval and a warning when the sample is small
- **Four ways to match**: *Exactly*, *±1*, *±2* or *or fewer*, all shown side by side so you can see how much the answer depends on the choice
- **Every case on show**: open the list of past teams behind any number
- **Deductions handled properly**: deductions are dated events, so appeals and restorations work. Affected clubs get a † and a footnote
- **Past seasons**: pick any season from 1992-93 and any club
- **Exports**:
  - PNG of the share card, the chart or the readout
  - A zip of all three
  - Four sizes: Wide 16:9, Square 1:1, Instagram 4:5, Story 9:16 (Wide exports exactly 1920×1080)
- **Your own table**: paste or type a newer table and the same lines are applied
- **Copy / Share**: clipboard or your device's share sheet, with a fallback to download
- **Offline**: all libraries are bundled in `lib/`, no CDN

![Chart example](examples/sample-chart.png)

![Readout example](examples/sample-readout.png)

*The chart and the readout for the same case, exactly as the Save buttons produce them.*

## Try it in one minute

1. Open the [live demo](https://databybrian.github.io/football-lab/).
2. Tap a club in the current table to see its chart and numbers.
3. Switch between *Exactly*, *±1 pt*, *±2 pts* and *Or fewer*, and open *Show the past cases*.
4. Pick an image size, then save a PNG or **Save all (zip)**.

<img src="examples/sample-this-season.png" alt="Football Lab on a phone, showing the current table" width="320">

*The current table on a phone, 13 Dec 2026.*

## How to read the numbers

**Point of no return.** After n games: the lowest points total ever reached at that point by a team that stayed up, minus 1. At or below this line, no past team has survived.

**60% line.** After n games: the highest total at or below which at least 60% of past teams were relegated. The line never falls as n rises.

**In similar past cases.** Past team-seasons with a similar total after the same number of games. It describes what happened. It does not say what will happen.

**The interval.** Every share comes with a 95% Wilson score interval (E. B. Wilson, 1927), which stays sensible for small samples.

**Small samples.** Fewer than 30 matching teams gets a warning, fewer than 10 a stronger one. Games 39 to 42 exist only in 1992-93 to 1994-95, so figures there rest on 3 seasons and say so.

**Changing rules.** 1992-93 to 1994-95 had 22 teams and 42 games (1994-95 had four relegation places). Lines count game numbers, not share of the season, so the same game number is earlier in those years. Rules per season live in `config/leagues.json`, not in the code.

**Deductions.** A deduction counts from the first game after its date, so a club can be on few points while a deduction is in force and still stay up. That is why the game-13 no-return line is 3 and not 5: Everton 2023-24 had 4 points at that stage with a deduction in force, and finished 15th.

**A worked example.** Sunderland 2013-14 had 8 points after 13 games, inside the 60% zone. In 53 similar past cases (7 to 9 points after game 13, leaving Sunderland out), 28 teams went down: 53%, interval 40% to 66%. Sunderland stayed up.

## Checked against the original analysis

The lines were rebuilt from the match results and checked against the original notebook.

- The no-return line is 3, 8 and 15 at games 13, 16 and 24.
- Man Utd on 8 points after 13 games matches, and so does 10 of 18 teams on exactly 8 points then being relegated.
- The 60% line matches the notebook's summary at games 14, 16, 20, 24 and 30 (11, 13, 17, 23, 30). The notebook itself no longer exists, so those five points are the independent check.
- The one difference is deductions: the notebook applied them to final tables only, this site counts them from the date they took effect.

## Current table format

Plain text, one team per line. Open *Use a different or newer table* on the page and paste:

```
Team, Played, Points
Arsenal, 14, 31
Man Utd, 14, 11
Crystal Palace, 14, 8
```

| Part | What it does |
| --- | --- |
| `Team, Played, Points` | One club per line. A header line is ignored |
| Extra columns | The first number is read as played and the last as points |
| Rank at the start | Ignored |
| Club names | `Man Utd`, `Spurs` and similar are matched to full names (aliases are in `config/leagues.json`) |
| Bad lines | Skipped, with a message saying why |

The lines are Premier League only, so a table from another league is compared with Premier League history.

## Format any table with a chatbot

[`PROMPT.md`](PROMPT.md) is a ready-made prompt. Paste it into any chatbot with a league table (text or screenshot) and paste the answer into the box. Use the code block's Copy button.

## What's in the repo

| File | Purpose |
| --- | --- |
| `index.html` | The whole app |
| `lib/` | html2canvas and JSZip, bundled |
| `data/` | The small JSON files the app reads |
| `analysis/` | `build_data.py` builds `data/`, `check_targets.py` checks the numbers |
| `config/leagues.json` | Rules per season, aliases and dated point events |
| `PROMPT.md` | The chatbot prompt for formatting a table |
| `examples/` | A sample table, and the sample images used in this README |
| `og-image.png` | The link-preview image |
| `DATA_SOURCES.md` | Where the data comes from and how it was checked |
| `TRACKER.md` | The weekly update and charts |
| `LICENSE` | MIT |

## Data and credit

- Results to 2025-26: [footballcsv/england](https://github.com/footballcsv/england) and [openfootball/england](https://github.com/openfootball/england), both CC0.
- Current season: scores from [football-data.co.uk](https://www.football-data.co.uk), with openfootball as the fallback. Only scores are used, the odds columns are never read and the raw files are not committed.
- Interval method: E. B. Wilson (1927), *Probable inference, the law of succession, and statistical inference*.
- Libraries: html2canvas (MIT) and JSZip (MIT or GPLv3).

More in [`DATA_SOURCES.md`](DATA_SOURCES.md).

## Run it locally

No build step, but the page loads its data with `fetch`, so serve the folder instead of double-clicking the file:

```
python -m http.server 8000
```

Then visit http://localhost:8000. To rebuild the data and re-check the numbers:

```
python analysis/build_data.py
python analysis/check_targets.py
```

## Notes

- Saving, copying and the share sheet depend on the browser and device. If one fails, the page says so and saves a PNG instead.
- A saved zip opens in any file manager, but some phones list downloads differently.
- The game number is fixed when you paste a table that differs from the loaded one, because only the table is known, not each game.
- Everything runs in your browser. Nothing is uploaded.

## What's next

Safety bands, a what-if tool for points needed from the remaining games, and a final-position fan chart. Then other leagues, one at a time.

## Licence

MIT. See `LICENSE`.
