"""Past Premier League meetings between this season's clubs, by venue -> data/epl_h2h.json.
Sources: footballcsv and openfootball (CC0). Run once a season, after build_data.py."""
import json
import build_data as b
from clubs import load_clubs

lg = b.CFG["leagues"]["epl"]
cur = json.loads((b.OUT / "epl_current.json").read_text(encoding="utf-8"))
now = {r["team"] for r in cur["table"]}
clubs, seasons = load_clubs(), {}
for s in b.season_list(*lg["sources"]["footballcsv"]["seasons"]):
    p = b.RAW / "fc" / f"{s}.csv"
    b.fetch(lg["sources"]["footballcsv"]["url"].format(decade=f"{int(s[:4]) // 10 * 10}s", season=s), p)
    seasons[s] = b.parse_fc(p, clubs)
src = lg["sources"]["openfootball"]
for s in b.season_list(*src["seasons"]):
    if s == lg["current_season"]:
        continue
    p = b.RAW / "of" / f"{s}.txt"
    b.fetch(src["url"].format(season=s), p)
    seasons[s] = b.parse_of(p, clubs, s)
pairs = {}
for s in sorted(seasons):
    for m in sorted(seasons[s], key=lambda m: m[:2]):
        if m[2] in now and m[3] in now:
            pairs.setdefault(f"{m[2]}|{m[3]}", []).append([s, m[4], m[5]])
out = {"season": cur["season"], "pairs": {k: v[-5:][::-1] for k, v in sorted(pairs.items())}}
(b.OUT / "epl_h2h.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
print(f"{len(out['pairs'])} pairs from {len(seasons)} seasons")
