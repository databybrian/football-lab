# Football Lab

**A team is on P points after N games. Is it really in a relegation fight?**

Football Lab answers football-history questions with plain arithmetic on real results: no model, no betting, no predictions.
The first module is the Relegation Reality Check, built on every Premier League season from 1992-93.

## What it shows
- **Point of no return:** after n games, the highest points total at or below which no team has ever stayed up.
- **60% line:** the highest total at or below which at least 60% of teams were relegated.
- **In similar past cases:** how many comparable teams went down, always shown as "k of n" so small samples are visible.

It describes what happened in similar past cases. It never predicts.

## Run it
See `TRACKER.md` (weekly update, charts) and `DATA_SOURCES.md` (where the data comes from and how it was checked).

## Data and credit
Results: footballcsv/england and openfootball/england (both CC0), plus football-data.co.uk for the current season.
Code: MIT licence.

Status: early work. The site (Stage 2) is not built yet.
