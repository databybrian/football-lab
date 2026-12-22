# Football Lab

A static web app that answers football-history questions with plain arithmetic on real results. The first module, the Reality Check, asks: a team is on P points after N games, is it really in a relegation fight, chasing the top four or challenging for the title? No model, no betting, no predictions. No server, no accounts, no tracking. Nothing you type leaves your browser.

Live demo: https://databybrian.github.io/football-lab/

![Sample share card made with Football Lab](examples/sample-card.png)

*A sample share card: Sunderland, 2013-14, after 13 games. The same numbers appear in the readout on the site.*

## Features

- **Exact current table**: places use points, then goal difference, then goals scored. Every club gets a threshold-position chip against the lines at its own game number
- **The right lens for each club**: title, top four or relegation lines, chosen from how past teams in the same spot finished. A club with no real race on either side is marked mid-table. Switch lens by hand at any time
- **A story per club**: two plain sentences, in the present tense for this season and the past tense for past seasons, saying where the club stands and what it means
- **Two-line chart**: the lowest total that has worked and the 60% line, game by game, with the team's own points, a dashed line at its season-long pace and a dashed line for the pace it needs. Drag the chart or use the slider to move through the season. Hover or press for a tooltip with the matchday, opponent and score for played games and the fixture for future games
- **In similar past cases**: how many past teams on a similar total after the same number of games were relegated, reached the top four or won the title, always shown as *k of n* with a 95% interval and a warning when the sample is small
- **Recent form and milestones**: a separate note on the last five games, and (this season only) the game from which a club's season-long pace stays on one side of a line, with the scheduled matchday
- **Upcoming fixtures**: the next three games on the team card, with provisional dates
- **Team stats card** (this season, own savable card, built to be read in five seconds): a short headline and sentence about the club, three headline numbers (goals scored, goals conceded, goal difference), Attack and Defence panels (expected goals per game and against, with league rank and league average), and three match patterns (failed to score, clean sheets, half-time leads held). Colour follows the club's rank among all clubs: teal for the top six, red for the bottom six, white between. The detailed figures (shots on target, shot accuracy, SOT conversion, conceded minus xGA, goals by half, half-time points record) sit in a collapsible "Advanced statistics" panel on the page and are never part of a saved image. Without xG columns (for example when openfootball is the fallback) the headline, panels and shot rows are left out and the numbers and patterns remain. Hidden in Past seasons.
- **Discipline card** (this season, own savable card): the selected club's yellow and red cards as card shapes, card points per game, its rank by fewest card points, cards shown to the club and to its opponents, and its last five games. The chart shows the club's cumulative card points per game against the league average and the fewest and most of any club at the same game number. Hidden when there are no card data
- **What if**: pick how many points a club takes from its remaining games, or use its recent or needed pace, and see the total against the lines. Arithmetic on a number you choose, not a forecast
- **Five ways to match**: *Exactly*, *±1*, *±2*, *or fewer* (or *or more* for the title and top four) and *table position*, side by side under a one-line explanation, so you can see how much the answer depends on the choice
- **Every case on show**: open the list of past teams behind any number
- **Deductions handled properly**: deductions are dated events, so appeals and restorations work. Affected clubs get a † and a footnote
- **Past seasons**: pick any season from 1992-93 and any club
- **Exports**:
  - PNG of the chart, the what-if, the readout, the finishing positions, the team summary, discipline, team stats or reality check card (team summary, discipline and team stats are this season only)
  - A zip of all of them: 6 images in This season (5 if the card data is missing), 4 in Past seasons
  - Four sizes: Wide 16:9, Square 1:1, Instagram 4:5, Story 9:16
  - Three qualities: *Standard* (2×), *Sharp* (3×, the default) and *Extra sharp* (4×). Sharp saves Wide at 1920×1080, Square at 1080×1080, 4:5 at 1080×1350 and Story at 1080×1920. Extra sharp saves 2560×1440, 1440×1440, 1440×1800 and 1440×2560. The page shows the exact size before you save and again in the message after. If a device cannot make the chosen size, the page tries the next size down and says so
- **Downloads**: one at a time. On a phone a save window appears with Download and Share buttons. A browser setting such as "Ask where to save each file" is the browser's to control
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

**Title and top four lines.** The floor line is the lowest total ever reached after n games by a past team that went on to reach the target (top four means places 1 to 4), minus 1. The 60% line is the lowest total above it such that at least 60% of past teams on that total or more reached the target. It never falls as n rises and is empty where no such total exists.

**Which lens a club gets.** A race counts when at least 1 in 20 of the past teams within a point of the club's total at that game went on to end up there (the same match rule as the readout). The order is title (places 1 to 3 only), top four, relegation. If none counts the club is mid-table and the relegation lines are shown with neutral wording. With fewer than 10 comparable teams a place rule applies: 1 to 3 title, 4 to 8 top four, the rest relegation. Settings live in `config/leagues.json`.

**Season pace.** Points so far divided by games so far, deductions included. The projected finish is points plus the pace times the games left (rounded, at most 3 per game). Arithmetic on the season so far, not a forecast.

**Recent form.** The last five games' points per game minus the season's points per game. Within 0.10 either way it is "in line with" the season average, otherwise "above" or "below". It is shown only with more than five games played and games left, and not for a club-season with a points deduction or restoration. It is a separate observation and does not change the projection.

**Milestones.** From the fixtures: the game from which the whole-point season-pace total stays on one side of a line through the last game (at or below the no-return line and the 60% line for relegation; at or below the floor and at or above the 60% line for the title and top four). Skipped if already true from the next game on or never true at the last game. This season only, on the page only.

**Team stats card.** Everything is counted from the current season's match list. Ranks are per game, 1st is best (most scored, fewest conceded, most xG, least xG against, best goal difference, fewest failed to score, most clean sheets), and clubs level on a rate share a rank (=12th). Colour: top six teal, bottom six red. The headline comes from the xG rank (attack: it rates chances created, not goals) and the xG-against rank (defence), each top six, middle or bottom six: for example "Struggling at both ends" when both are in the bottom six. The sentence has up to three clauses: chances (plenty, an average number or few, from the same bands), finishing (only when goals minus xG is beyond 0.10 a game: scoring above or below the xG estimate) and defence (conceding more, fewer or about what is expected, from goals conceded minus xGA with the same 0.10 band). xG and xGA are the expected-goals figures supplied by football-data.co.uk; its notes do not say which model produces them. SOT conversion (Advanced panel) is goals divided by shots on target, a percentage that differs from the usual conversion rate, which uses all shots; shot accuracy is shots on target divided by all shots. Points earned when trailing and dropped when leading use the half-time and full-time scores (a lead that ends in a draw drops 2 points, in a defeat 3). It describes the season so far and predicts nothing. Counts resting on fewer than 5 games carry a dagger, and early in the season (under 10 games) the card says so.

**Discipline card.** Card points = yellow x 1 + red x 3, as recorded by football-data.co.uk; the weights are this project's own choice and the measure is not an official fair-play table. A second-yellow dismissal is recorded as one red and the first yellow is not counted (checked against a match report, Everton 1-0 Ipswich, 19 September 2026); cards are as shown in the match, so a red later overturned on appeal still counts. Rank 1 is the fewest card points, and clubs level share the rank ("=12th"). The chart value at game n is a club's card points over its first n games divided by n; the league average, fewest and most are taken over all clubs at the same n. The axis stops at 4.0, so the first games, when one card moves a per-game figure a lot, can be cut off at the top. "Difference" is cards shown to the club minus cards shown to its opponents in the club's games. It describes what happened; it does not say anything about referees or about what will happen. `python analysis/check_discipline.py` recounts everything from the match list and checks that it adds up.

**In similar past cases.** Past team-seasons with a similar total after the same number of games. It describes what happened. It does not say what will happen.

**The interval.** Every share comes with a 95% Wilson score interval (E. B. Wilson, 1927), which stays sensible for small samples.

**Small samples.** Fewer than 30 matching teams gets a warning, fewer than 10 a stronger one. Games 39 to 42 exist only in 1992-93 to 1994-95, so figures there rest on 3 seasons and say so.

**Changing rules.** 1992-93 to 1994-95 had 22 teams and 42 games (1994-95 had four relegation places). Lines count game numbers, not share of the season, so the same game number is earlier in those years. Rules per season live in `config/leagues.json`, not in the code.

**Deductions.** A deduction counts from the first game after its date, so a club can be on few points while a deduction is in force and still stay up. That is why the game-13 no-return line is 3 and not 5: Everton 2023-24 had 4 points at that stage with a deduction in force, and finished 15th.

**A worked example.** Sunderland 2013-14 had 8 points after 13 games, inside the 60% zone. In 53 similar past cases (7 to 9 points after game 13, leaving Sunderland out), 28 teams went down: 53%, interval 40% to 66%. Sunderland stayed up.

## Pinned checks

`analysis/check_stage3.py` pins numbers that must not change when the data is rebuilt. Numbers that grow with each season (case counts, Top four and Title lines) are kept in a separate group that does not fail a normal season rollover:

- The no-return line is 3, 8 and 15 at games 13, 16 and 24.
- The 60% line is 11, 13, 17, 23 and 30 at games 14, 16, 20, 24 and 30.
- Man Utd on 8 points after 13 games, and 10 of 18 teams on exactly 8 points then being relegated (26 of 40 on 8 or fewer).
- The lowest 38-game champion total is 75 (Man Utd, 1996-97).
- Top four floor and 60% line are 17 and 24 at game 14; title 20 and 34.

Deductions count from the first game after their date, which is why the game-13 no-return line is 3.

## What's in the repo

| File | Purpose |
| --- | --- |
| `index.html` | The whole app |
| `lib/` | html2canvas and JSZip, bundled |
| `data/` | The small JSON files the app reads |
| `analysis/` | `build_data.py`, `build_targets.py` and `build_fixtures.py` build `data/`, `check_stage3.py` checks the numbers, `matchweek_digest.py` writes the digest email |
| `.github/workflows/update.yml` | The data update, Monday and Thursday |
| `ROUTINE.md` | Weekly and new-season steps in plain words |
| `config/leagues.json` | Rules per season, aliases, dated point events and lens routing |
| `config/site.json` | Site settings (the coffee link) |
| `assets/images/` | The favicon |
| `examples/` | The sample images used in this README |
| `og-image.png` | The link-preview image |
| `DATA_SOURCES.md` | Where the data comes from and how it was checked |
| `LICENSE` | MIT |

## Data and credit

- Results to 2025-26: [footballcsv/england](https://github.com/footballcsv/england) and [openfootball/england](https://github.com/openfootball/england), both CC0.
- Current season: date, time, teams, full-time and half-time scores, result and yellow and red cards from [football-data.co.uk](https://www.football-data.co.uk), with openfootball as the fallback (no cards then). The odds columns are never read and the raw files are not committed.
- Fixtures: [openfootball/england](https://github.com/openfootball/england) schedule (public domain). Used only for matchday, opponent, home or away and a date window; dates are provisional until the league confirms them.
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
python analysis/build_targets.py
python analysis/check_stage3.py
python analysis/build_fixtures.py
```

## Known issues

- **Chrome on Android saves only the first image.** Tested on a phone: Chrome downloads the first image and silently drops later ones from the same page, while Opera Mini saves every image. This looks like Chrome's protection against pages that start several downloads. A web page cannot switch it off. What works: use **Share** in the save window (it does not use the download path), use **Save all (zip)** to get everything in one download, reload the page between saves, or in Chrome open the site's settings (the icon next to the address bar) and set *Automatic downloads* to *Allow*.
- Not tested on real phones: the share sheet, very old devices at *Extra sharp* (the page falls back to a smaller size if it runs out of memory), and real PowerPoint-style apps that open the PNGs.

## Notes

- Saving, copying and the share sheet depend on the browser and device. If one fails, the page says so and saves a PNG instead.
- A saved zip opens in any file manager, but some phones list downloads differently.
- Everything runs in your browser. Nothing is uploaded.

## What's next

Other leagues, one at a time, then more questions on the same data.

## Licence

MIT. See `LICENSE`.
