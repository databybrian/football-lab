"""Coming matches from football-data.org -> data/epl_kickoffs.json (optional).
The token comes from FOOTBALL_DATA_TOKEN and is never stored. utcDate is kept exactly as sent;
the page converts it for display. Postponed, suspended and cancelled matches are kept so the page
never shows them as normal fixtures. On any failure the previous file is left as it is."""
import json, os, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from clubs import load_clubs

URL = "https://api.football-data.org/v4/competitions/PL/matches"
OUT = Path(__file__).resolve().parent.parent / "data/epl_kickoffs.json"
PLAY, OFF = ("SCHEDULED", "TIMED"), ("POSTPONED", "SUSPENDED", "CANCELLED")


def main():
    if len(sys.argv) > 1:  # a saved response, for testing
        raw = Path(sys.argv[1]).read_bytes()
    else:
        token = os.environ.get("FOOTBALL_DATA_TOKEN")
        if not token:
            print("FOOTBALL_DATA_TOKEN is not set; kick-off times skipped")
            return
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"X-Auth-Token": token}), timeout=60) as r:
            raw = r.read()
    clubs, today = load_clubs(), datetime.now(timezone.utc).date().isoformat()
    coming, off, venues = [], [], 0
    for m in json.loads(raw)["matches"]:
        status = m["status"]
        if status not in PLAY + OFF or (status in PLAY and m["utcDate"][:10] < today):
            continue
        venues += bool(m.get("venue"))
        (off if status in OFF else coming).append({
            "id": m.get("id"), "utcDate": m["utcDate"], "status": status,
            "matchday": m.get("matchday"), "venue": m.get("venue"),
            "home": clubs.name(m["homeTeam"]["name"], URL), "away": clubs.name(m["awayTeam"]["name"], URL),
            "lastUpdated": m.get("lastUpdated")})
    order = lambda m: (m["utcDate"], m["home"])
    # about three rounds of coming matches is all the card needs; called-off matches are all kept
    matches = sorted(sorted(coming, key=order)[:30] + off, key=order)
    old = json.loads(OUT.read_text(encoding="utf-8"))["matches"] if OUT.exists() else None
    if matches != old:
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps({"source": "football-data.org", "matches": matches},
                                  ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(OUT)
    print(f"{len(matches)} matches written: {sum(m['status'] == 'TIMED' for m in matches)} with a confirmed time, "
          f"{len(off)} called off; venue supplied for {venues} of {len(coming) + len(off)}")


main()
