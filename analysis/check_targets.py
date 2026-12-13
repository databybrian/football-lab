#!/usr/bin/env python3
"""Check the built JSON against the numbers we already know. Run after build_data.py."""
import json, sys
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "data"
lines = json.loads((D / "epl_lines.json").read_text(encoding="utf-8"))["lines"]
ok = True
# Game 13 was 5 when Everton's final -8 was applied from game 1. With dated events the -10 was in force
# at game 13, so Everton had 4 points and the line is 3. Games 16 and 24 are unchanged.
for n, want in ((13, 3), (16, 8), (24, 15)):
    got = lines[n - 1]["no_return"]
    print(f"no-return line at game {n}: got {got}, expected {want}", "OK" if got == want else "DIFFERENT")
    ok &= got == want
cur = json.loads((D / "epl_current.json").read_text(encoding="utf-8"))
print(f"\nCurrent season {cur['season']}: {cur['matches_played']} matches in the file")
for r in cur["table"]:
    if r["team"] in ("Manchester United", "Crystal Palace", "Sunderland"):
        print(f"  {r['team']}: {r['pts']} pts after {r['played']} games")
mu = next((r for r in cur["table"] if r["team"] == "Manchester United"), None)
if mu and mu["played"] >= 13:
    got = mu["cum"][12]
    print(f"Man Utd after 13 games: got {got}, expected 8", "OK" if got == 8 else "DIFFERENT")
    ok &= got == 8
else:
    print("Man Utd has fewer than 13 games in this file - cannot check the 8-points target yet.")
sys.exit(0 if ok else 1)
