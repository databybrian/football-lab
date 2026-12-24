"""Dates and UK kick-off times of coming matches -> data/epl_kickoffs.json (optional).
Data provided by football-data.org. The token comes from FOOTBALL_DATA_TOKEN and is never stored.
TIMED matches have a confirmed time; SCHEDULED ones are written with a date only.
On any failure the previous file is left as it is."""
import json, os, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from clubs import load_clubs

URL = "https://api.football-data.org/v4/competitions/PL/matches"
OUT = Path(__file__).resolve().parent.parent / "data/epl_kickoffs.json"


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
    clubs, now, matches = load_clubs(), datetime.now(timezone.utc), []
    for m in json.loads(raw)["matches"]:
        when = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
        if m["status"] not in ("SCHEDULED", "TIMED") or when < now:
            continue
        uk = when.astimezone(ZoneInfo("Europe/London"))
        time = uk.strftime("%H:%M") if m["status"] == "TIMED" else ""
        matches.append([uk.date().isoformat(), time, clubs.name(m["homeTeam"]["name"], URL),
                        clubs.name(m["awayTeam"]["name"], URL)])
    matches = sorted(matches)[:30]  # about three rounds is all the card needs
    old = json.loads(OUT.read_text(encoding="utf-8"))["matches"] if OUT.exists() else None
    if matches != old:
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps({"source": "football-data.org", "matches": matches},
                                  ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(OUT)
    print(f"{len(matches)} coming matches, {sum(bool(m[1]) for m in matches)} with a confirmed time")


main()
