# Data sources and verification

|Seasons|Source|Licence|
|-|-|-|
|1992-93 to 2020-21|github.com/footballcsv/england (`eng.1.csv` per season)|CC0 1.0 (LICENSE.md in the repo)|
|2021-22 to 2025-26|github.com/openfootball/england (`1-premierleague.txt`, parsed by `update\_data.py`)|CC0 1.0 (LICENSE.md in the repo)|
|Current season, weekly|football-data.co.uk `E0.csv` (default in `update\_data.py`)|Current-season results (scores only) come from football-data.co.uk (© Football-Data, all rights reserved; used for personal research, raw files not redistributed). Past seasons come from footballcsv/england and openfootball/england (CC0). Bookmaker odds are not used.|

Checks run (`python verification/verify\_sources.py`):

1. Every completed season has the right number of teams and games per team (38; 42 in 1992-95), no duplicate fixtures, no impossible scores.
2. Relegated teams computed from the results match an independent published list (NBC Sports, 34 of 34 seasons, including four relegated in 1994-95 and the 2025-26 relegations).
3. 2000-01 to 2020-21: footballcsv and openfootball agree on all 7,980 results (0 differences).
4. Hand-check, 1996-97 (single-source season): complete final table (P, W, D, L, GF, GA, Pts) for all 20 teams equals RSSSF's, including Middlesbrough's 3-point deduction.
5. Spot facts from published sources: Derby 11 pts (2007-08), West Ham 39 pts / GD -19 (2025-26), Everton 40, Forest 32, Luton 26 (2023-24), Portsmouth 19 (2009-10): all match.
This check found one error, now fixed: Everton's 2023-24 deduction was entered as 10 and is 8 (6 + 2). It did not change relegation outcomes or the historical lines.

Not independently checked: individual results for 1992-93 to 1999-00 and 2021-22 to 2025-26 (single source each; counts, relegation outcomes and the 1996-97 table verified, other seasons' tables not);
points deductions (see config.py) were entered by hand.

