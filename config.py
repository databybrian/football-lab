"""Settings for the weekly Premier League relegation tracker."""
import os
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"

# --- Season being tracked (edit once a year, in August) ---------------------
CURRENT_SEASON = os.environ.get("PL_SEASON", "2026-27")

# --- Live data source (current season only) ----------------------------------
# football-data.co.uk publishes one CSV per season, updated every few days in-season.
# Columns used: Date, HomeTeam, AwayTeam, FTHG, FTAG
def football_data_url(season: str) -> str:
    start = int(season[:4]); code = f"{start % 100:02d}{(start + 1) % 100:02d}"
    return f"https://www.football-data.co.uk/mmz4281/{code}/E0.csv"

# Fallback (community-maintained, can lag by weeks: verify before trusting)
def openfootball_url(season: str) -> str:
    return f"https://raw.githubusercontent.com/openfootball/england/master/{season}/1-premierleague.txt"

# --- Analysis settings --------------------------------------------------------
FIGHT_MARGIN = 3        # a team is "in the fight" if within this many pts of 17th place (or below it)
SHARE_THRESHOLD = 0.60  # the "60% line": share of historical teams at/below that went down
SAFETY_MARK = 40        # folklore safety total, shown for reference
FORM_WINDOW = 10       # games used for recent-form projection (last 5 is also reported)
RELEGATION_SPOTS = {"1992-93": 3, "1993-94": 3, "1994-95": 4}   # default 3
GAMES_IN_SEASON = {"1992-93": 42, "1993-94": 42, "1994-95": 42}  # default 38

# League points deductions (applied to final tables only, never to the per-game lines)
DEDUCTIONS = {
    ("1996-97", "Middlesbrough"): 3,
    ("2009-10", "Portsmouth"): 9,
    ("2023-24", "Everton"): 8,           # 6 (after appeal) + 2; finished on 40
    ("2023-24", "Nottingham Forest"): 4,
}

# --- Team-name clean-up: every spelling seen in any source -> one canonical name --
ALIASES = {
    "Man United": "Manchester United", "Man Utd": "Manchester United", "Manchester Utd": "Manchester United",
    "Man City": "Manchester City",
    "Newcastle": "Newcastle United", "Newcastle Utd": "Newcastle United",
    "Tottenham": "Tottenham Hotspur", "Spurs": "Tottenham Hotspur",
    "Wolves": "Wolverhampton Wanderers",
    "West Brom": "West Bromwich Albion", "West Ham": "West Ham United",
    "Sheffield Utd": "Sheffield United", "Sheffield Weds": "Sheffield Wednesday",
    "Nott'm Forest": "Nottingham Forest", "Nottm Forest": "Nottingham Forest",
    "Brighton": "Brighton & Hove Albion", "Leeds": "Leeds United", "Leicester": "Leicester City",
    "Norwich": "Norwich City", "Hull": "Hull City", "Hull City AFC": "Hull City",
    "Coventry": "Coventry City", "Ipswich": "Ipswich Town", "Stoke": "Stoke City",
    "Swansea": "Swansea City", "Cardiff": "Cardiff City", "Birmingham": "Birmingham City",
    "Charlton": "Charlton Athletic", "Derby": "Derby County", "Huddersfield": "Huddersfield Town",
    "Huddersfield Town AFC": "Huddersfield Town", "Bradford": "Bradford City",
    "Bradford City AFC": "Bradford City", "Oldham": "Oldham Athletic", "Oldham Athletic AFC": "Oldham Athletic",
    "Sunderland AFC": "Sunderland", "Luton": "Luton Town", "Bolton": "Bolton Wanderers",
    "Blackburn": "Blackburn Rovers", "Wigan": "Wigan Athletic", "QPR": "Queens Park Rangers",
    "AFC Bournemouth": "Bournemouth", "Swindon": "Swindon Town", "Burnley FC": "Burnley",
}
def clean_team(name: str) -> str:
    n = str(name).strip()
    n = n[:-3].strip() if n.endswith(" FC") else n
    return ALIASES.get(n, n)
