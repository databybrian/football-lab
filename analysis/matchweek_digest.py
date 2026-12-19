#!/usr/bin/env python3
"""Football Lab - weekly matchweek digest.

Run from the repo root after build_data.py, build_targets.py and check_stage3.py:
    python analysis/matchweek_digest.py --out-dir outputs

Reads  data/epl_current.json, epl_lines.json, epl_targets.json, epl_teamgames.json, config/leagues.json
Writes <out-dir>/digest.md, digest.html, digest.json   (never committed: outputs/ is ignored)
       data/digest_state.json                          (small; committed with the weekly data update)

What it reports (each compared with the last saved state, so only CHANGES make a story):
  * a club crossing a line for its own lens (relegation, top four or title lens, chosen by where similar past teams ended up; see lens_for)
  * a club entering or leaving the bottom places or the top four, or a new leader
  * a club's recent-pace total at the last game moving across the 60% line
  * the "k of n" share of similar past teams moving by 10 points or more
  * a winning, losing, unbeaten or winless run reaching a length worth a mention
The first run (or a new season) only saves a baseline, so it never floods the email.
Plain counting on past cases; arithmetic on the recent pace is not a forecast. Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path


def half_up(x: float) -> int:
    """Round halves up, the same rule as Math.round on the site (Python's round() sends halves to even)."""
    return int(math.floor(x + 0.5))

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LENSES = ("rel", "top4", "title")
GOAL = {"rel": "were relegated", "top4": "finished in the top four", "title": "won the title"}
HIT = {"rel": "went down", "top4": "made the top four", "title": "won the title"}
OTHER = {"rel": "stayed up", "top4": "missed the top four", "title": "did not win the title"}
STATUS_TEXT = {
    "rel": {"nr": "at or below the no-return line", "z60": "inside the 60% relegation zone", "ok": "above both relegation lines"},
    "top4": {"nr": "at or below the floor line", "mid": "between the floor line and the 60% line", "good": "at or above the 60% top-four line"},
    "title": {"nr": "at or below the floor line", "mid": "between the floor line and the 60% line", "good": "at or above the 60% title line"},
}
RUN_RULES = {  # kind: (threshold, wording)
    "win_run": (4, "won {n} league games in a row"),
    "lose_run": (4, "lost {n} league games in a row"),
    "unbeaten": (5, "gone {n} league games unbeaten"),
    "winless": (5, "gone {n} league games without a win"),
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def wilson(k, n):
    if n <= 0:
        return None
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def pct(x):
    return f"{half_up(x * 100)}%"


def ordinal(n):
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def pts_w(n):
    return f"{n} point" + ("" if abs(n) == 1 else "s")


def margin(x):
    return "level with" if x == 0 else f"{pts_w(abs(x))} {'above' if x > 0 else 'below'}"


def lens_for(rank, route, seasons=None, n=None, pts=None):
    """Same rule as the site: a race counts when at least min_share of past teams within a point of this total ended up
    there (title only for places 1 to title_max_position; then top four; then relegation). If none counts the club is
    mid-table and the relegation lines are used. With fewer than 10 comparable teams the old place rule applies.
    Returns (lens, mid)."""
    old = "title" if rank <= route["title_max_position"] else "top4" if rank <= route["top4_max_position"] else "rel"
    if seasons is None:
        return old, False
    rows = [v for teams in seasons.values() for v in teams.values() if len(v["cum"]) >= n and abs(v["cum"][n - 1] - pts) <= 1]
    if len(rows) < 10:
        return old, False
    f = lambda hit: sum(1 for v in rows if hit(v)) / len(rows)
    lo = route.get("min_share", 0.05)
    if rank <= route["title_max_position"] and f(lambda v: v["final_rank"] == 1) >= lo:
        return "title", False
    if f(lambda v: v["final_rank"] <= 4) >= lo:
        return "top4", False
    if f(lambda v: v["relegated"]) >= lo:
        return "rel", False
    return "rel", True


def status_for(lens, pts, floor, z):
    if floor is not None and pts <= floor:
        return "nr"
    if lens == "rel":
        return "z60" if z is not None and pts <= z else "ok"
    return "good" if z is not None and pts >= z else "mid"


class Lines:
    """floor and 60% line per lens and game number, from the real file shapes."""

    def __init__(self):
        rel = {l["n"]: l for l in load_json(DATA / "epl_lines.json")["lines"]}
        tg = load_json(DATA / "epl_targets.json")["targets"]
        self.t = {"rel": {n: (l["no_return"], l["line60"]) for n, l in rel.items()}}
        for k in ("top4", "title"):
            self.t[k] = {l["n"]: (l["floor"], l["line60"]) for l in tg[k]["lines"]}

    def get(self, lens, n):
        f, z = self.t[lens].get(n, (None, None))
        return (f if f is not None and f >= 0 else None), (z if z is not None and z >= 0 else None)


def recent_pace(cum, n):
    k = min(5, n)
    base = cum[n - k - 1] if n > k else 0
    return max(0.0, (cum[n - 1] - base) / k), k


def cohort(seasons, n, pts, lens):
    out = []
    for s, teams in seasons.items():
        for team, v in teams.items():
            if len(v["cum"]) >= n and abs(v["cum"][n - 1] - pts) <= 1:
                hit = v["relegated"] if lens == "rel" else v["final_rank"] <= (4 if lens == "top4" else 1)
                out.append({"season": s, "team": team, "d": abs(v["cum"][n - 1] - pts), "rank": v["final_rank"], "hit": bool(hit)})
    return out


def examples(rows, hit, limit=2):
    pick = sorted((r for r in rows if r["hit"] == hit), key=lambda r: r["season"], reverse=True)
    pick.sort(key=lambda r: r["d"])
    return [f"{r['team']} ({r['season']}, {ordinal(r['rank'])})" for r in pick[:limit]]


def team_runs(matches, cols):
    ih, ia, ig, ig2 = (cols.index(c) for c in ("home", "away", "fthg", "ftag"))
    res = {}
    for m in matches:
        for team, f, a in ((m[ih], m[ig], m[ig2]), (m[ia], m[ig2], m[ig])):
            res.setdefault(team, []).append("W" if f > a else "D" if f == a else "L")
    out = {}
    for team, r in res.items():
        def run(ok):
            n = 0
            for x in reversed(r):
                if not ok(x):
                    break
                n += 1
            return n
        out[team] = {"win_run": run(lambda x: x == "W"), "lose_run": run(lambda x: x == "L"),
                     "unbeaten": run(lambda x: x != "L"), "winless": run(lambda x: x != "W")}
    return out


def support_url():
    """Ko-fi link from config/site.json; empty (so nothing is shown) until it is set."""
    try:
        u = load_json(ROOT / "config" / "site.json").get("kofi_url", "")
    except Exception:
        return ""
    return u if u.startswith("https://ko-fi.com/") else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="outputs")
    ap.add_argument("--state", default=str(DATA / "digest_state.json"))
    ap.add_argument("--max-stories", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true", help="do not write the state file")
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    state_path = Path(args.state)

    cur = load_json(DATA / "epl_current.json")
    cfg = load_json(ROOT / "config" / "leagues.json")["leagues"]["epl"]
    seasons = load_json(DATA / "epl_teamgames.json")["seasons"]
    if not cur["table"] or "rank" not in cur["table"][0]:
        raise SystemExit("epl_current.json is in the old format: run analysis/build_data.py first")
    L = Lines()
    route = {"title_max_position": cfg["lens_routing"]["title_max_position"], "top4_max_position": cfg["lens_routing"]["top4_max_position"], "min_share": cfg["lens_routing"].get("min_share", 0.05)}
    season, N, spots = cur["season"], cur["rules"]["games"], cur["rules"]["rel_spots"]
    table = cur["table"]
    T = len(table)
    runs = team_runs(cur["matches"], cur["match_columns"])

    prev = load_json(state_path) if state_path.exists() else {}
    baseline = prev.get("season") != season or not prev.get("teams")
    pt = prev.get("teams", {})

    new_state, stories = {}, []
    for row in table:
        team, n, pts, rank = row["team"], row["played"], row["pts"], row["rank"]
        lens, mid = lens_for(rank, route, seasons, n, pts)
        st = {k: status_for(k, pts, *L.get(k, n)) for k in LENSES}
        ppg, kk = recent_pace(row["cum"], n)
        R = N - n
        tot = pts + (min(3 * R, half_up(ppg * R)) if R > 0 else 0)
        fN, zN = L.get(lens, N)
        proj_ok = None if zN is None or R <= 0 else (tot > zN if lens == "rel" else tot >= zN)
        rows = cohort(seasons, n, pts, lens)
        k = sum(r["hit"] for r in rows)
        share = k / len(rows) if rows else None
        r_now = runs.get(team, {})
        new_state[team] = {"rank": rank, "pts": pts, "played": n, "lens": lens, "mid": mid, "status": st, "proj_ok": proj_ok,
                           "share": None if share is None else round(share, 4), "share_n": len(rows), "runs": r_now}
        old = pt.get(team)
        if baseline or not old:
            continue

        ev = []  # (score, text)
        # 1. crossing a line for this lens
        if old["status"].get(lens) != st[lens]:
            o, c = old["status"].get(lens), st[lens]
            ev.append((7 if c == "nr" else 5, f"moved from {STATUS_TEXT[lens].get(o, 'an earlier position')} to {STATUS_TEXT[lens][c]}"))
        # 2. table boundaries
        was_bottom, is_bottom = old["rank"] > T - spots, rank > T - spots
        if is_bottom != was_bottom:
            ev.append((6, f"{'dropped into' if is_bottom else 'climbed out of'} the bottom {spots} places (now {ordinal(rank)})"))
        if (rank <= 4) != (old["rank"] <= 4):
            ev.append((5, f"{'moved into' if rank <= 4 else 'fell out of'} the top four (now {ordinal(rank)})"))
        if rank == 1 and old["rank"] != 1:
            ev.append((4, "took over at the top of the table"))
        # 3. recent-pace total crossing the 60% line at the last game
        if proj_ok is not None and old.get("proj_ok") is not None and proj_ok != old["proj_ok"]:
            side = ("above" if proj_ok else "below") if lens == "rel" else ("at or above" if proj_ok else "below")
            ev.append((4, f"now has a recent-pace total of {tot} at game {N}, {side} the 60% line ({zN})"))
        # 4. share of similar past teams moving
        if share is not None and old.get("share") is not None and len(rows) >= 10 and old.get("share_n", 0) >= 10 and abs(share - old["share"]) >= 0.10:
            ev.append((3, f"saw the share of similar past teams that {GOAL[lens]} move from {pct(old['share'])} to {pct(share)}"))
        # 5. runs
        for kind, (thr, word) in RUN_RULES.items():
            v, ov = r_now.get(kind, 0), old.get("runs", {}).get(kind, 0)
            if v >= thr and v > ov and not (kind == "unbeaten" and r_now.get("win_run", 0) >= RUN_RULES["win_run"][0]) \
                    and not (kind == "winless" and r_now.get("lose_run", 0) >= RUN_RULES["lose_run"][0]):
                ev.append((2 + 0.2 * (v - thr), f"have {word.format(n=v)}"))
        if not ev:
            continue
        ev.sort(key=lambda e: -e[0])
        ci = wilson(k, len(rows))
        stories.append({
            "team": team, "lens": lens, "rank": rank, "played": n, "pts": pts, "gd": row["gd"], "score": round(ev[0][0], 2),
            "events": [t for _, t in ev], "recent": {"ppg": round(ppg, 2), "games": kk, "total_at_last_game": tot, "games_left": R,
                                                     "line60": zN, "floor": fN},
            "history": {"k": k, "n": len(rows), "ci": ci, "hit": examples(rows, True), "miss": examples(rows, False)},
        })

    stories.sort(key=lambda s: (-s["score"], s["team"]))
    stories = stories[: args.max_stories]

    # where things stand (always shown, so a quiet week still says something)
    names = [r["team"] for r in table]
    P = [r["pts"] for r in table]
    stand = [
        f"Top: {names[0]} on {pts_w(P[0])}, {names[1]} on {P[1]}.",
        f"Top-four line: {names[3]} {P[3]}, {names[4]} {P[4]} ({pts_w(P[3] - P[4])} apart).",
        f"Safety line: {names[T - spots - 1]} {P[T - spots - 1]}, {names[T - spots]} {P[T - spots]} ({pts_w(P[T - spots - 1] - P[T - spots])} apart). "
        f"Bottom {spots}: " + ", ".join(f"{names[i]} ({P[i]})" for i in range(T - spots, T)) + ".",
    ]
    last_date = max((m[0] for m in cur["matches"]), default="")
    delta = cur["matches_played"] - prev.get("matches_played", 0) if not baseline else 0
    payload = {"season": season, "run_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "matches_played": cur["matches_played"],
               "matches_delta": delta, "latest_match": last_date, "source": cur.get("source", ""), "baseline": baseline,
               "stories": stories, "stand": stand, "first_season": min(seasons), "support_url": support_url()}

    (out / "digest.md").write_text(render_md(payload), encoding="utf-8")
    (out / "digest.html").write_text(render_html(payload), encoding="utf-8")
    (out / "digest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if not args.dry_run:
        state_path.write_text(json.dumps({"season": season, "matches_played": cur["matches_played"], "teams": new_state},
                                         indent=1, sort_keys=True), encoding="utf-8")
    print(f"digest: {'baseline saved' if baseline else str(len(stories)) + ' stories'}; matches {cur['matches_played']} ({delta:+d})")


def story_lines(s):
    """Plain sentences for one club (shared by the Markdown and HTML versions)."""
    h, r = s["history"], s["recent"]
    head = f"{s['team']} {s['events'][0]}."
    out = [f"Now {ordinal(s['rank'])} with {pts_w(s['pts'])} from {s['played']} games (goal difference {s['gd']:+d})."]
    if r["games_left"] > 0:
        bits = [f"Over the last {r['games']} games they took {r['ppg']:.2f} points per game; at that pace they reach {r['total_at_last_game']} at game {r['games_left'] + s['played']}"]
        if r["line60"] is not None:
            bits.append(f", {margin(r['total_at_last_game'] - r['line60'])} the 60% line ({r['line60']})")
        if r["floor"] is not None:
            bits.append(f" and {margin(r['total_at_last_game'] - r['floor'])} the {'no-return' if s['lens'] == 'rel' else 'floor'} line ({r['floor']})")
        out.append("".join(bits) + ". Arithmetic on recent form, not a forecast.")
    if len(s["events"]) > 1:
        out.append("Also this week, they " + "; ".join(s["events"][1:]) + ".")
    if h["n"]:
        lo, hi = h["ci"]
        line = f"Of {h['n']} past teams within a point of this total after {s['played']} games, {h['k']} {GOAL[s['lens']]} ({pct(h['k'] / h['n'])}; 95% interval: {pct(lo)}–{pct(hi)})."
        if h["miss"]:
            line += f" Ones that {OTHER[s['lens']]}: {', '.join(h['miss'])}."
        if h["hit"]:
            line += f" Ones that {HIT[s['lens']]}: {', '.join(h['hit'])}."
        out.append(line)
        if h["n"] < 30:
            out.append(f"Small cohort ({h['n']} past cases). With finite n, the 95% Wilson interval is broad; treat this as an initial reference rather than a settled pattern.")
    return head, out


def intro_line(p):
    if p["baseline"]:
        return "First digest for this season: the starting point is saved, so from next time only changes are reported."
    if not p["stories"]:
        return ("No new matches since the last digest." if p["matches_delta"] == 0
                else f"No line crossings or table moves worth a story this time ({p['matches_delta']} new matches).")
    return f"{len(p['stories'])} {'story' if len(p['stories']) == 1 else 'stories'} from {p['matches_delta']} new matches."


def render_md(p):
    L = [f"# Football Lab: weekly digest ({p['season']})", "",
         f"**Run:** {p['run_date']} · **Matches played:** {p['matches_played']} ({p['matches_delta']:+d} since last digest) · **Source:** {p['source']}",
         "", intro_line(p), ""]
    for i, s in enumerate(p["stories"], 1):
        head, body = story_lines(s)
        L += [f"### {i}. {head}", *body, ""]
    L += ["## Where things stand", *[f"- {x}" for x in p["stand"]], "", "---",
          f"*Plain counting on real Premier League results ({p['first_season']} onward). Describes past cases, not a prediction.*"]
    if p.get("support_url"):
        L += ["", f"Football Lab is free, with no ads. If it helps, you can buy me a coffee: {p['support_url']}"]
    return "\n".join(L) + "\n"


def render_html(p):
    e = html.escape
    parts = []
    for i, s in enumerate(p["stories"], 1):
        head, body = story_lines(s)
        parts.append(f'<div style="margin:0 0 16px;padding:0 0 12px;border-bottom:1px solid #f3f4f6;"><p style="margin:0 0 6px;font-weight:600;color:#111827;">{i}. {e(head)}</p>'
                     + "".join(f'<p style="margin:0 0 6px;font-size:14px;color:#374151;">{e(b)}</p>' for b in body) + "</div>")
    support = (f'<p style="margin:14px 0 0;font-size:13px;color:#4b5563;">Football Lab is free, with no ads. If it helps, you can <a href="{e(p["support_url"])}" style="color:#0f766e;">buy me a coffee on Ko-fi</a>.</p>'
               if p.get("support_url") else "")
    stand = "".join(f'<li style="margin:0 0 4px;">{e(x)}</li>' for x in p["stand"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Football Lab: weekly digest ({e(p['season'])})</title></head>
<body style="margin:0;padding:24px 16px;background:#ffffff;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1f2937;line-height:1.55;">
<div style="max-width:640px;margin:0 auto;">
<h2 style="margin:0 0 8px;font-size:21px;color:#111827;">Football Lab: weekly digest ({e(p['season'])})</h2>
<p style="margin:0 0 16px;font-size:13px;color:#4b5563;"><strong>Run:</strong> {e(p['run_date'])} &middot; <strong>Matches played:</strong> {p['matches_played']} ({p['matches_delta']:+d} since last digest) &middot; <strong>Source:</strong> {e(p['source'])}</p>
<hr style="border:none;border-top:1px solid #e5e7eb;margin:16px 0;">
<p style="margin:0 0 16px;font-size:15px;color:#374151;">{e(intro_line(p))}</p>
{"".join(parts)}
<h3 style="margin:18px 0 8px;font-size:16px;color:#111827;">Where things stand</h3>
<ul style="margin:0 0 16px;padding-left:20px;font-size:14px;color:#374151;">{stand}</ul>
<hr style="border:none;border-top:1px solid #e5e7eb;margin:18px 0 14px;">
<p style="margin:0;font-size:12px;font-style:italic;color:#6b7280;">Plain counting on real Premier League results ({e(p['first_season'])} onward). Describes past cases, not a prediction.</p>
{support}
</div></body></html>
"""


if __name__ == "__main__":
    main()
