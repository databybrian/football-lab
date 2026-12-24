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
  * a club's season-long-pace total at the last game moving across the 60% line (same pace basis as the site)
  * the "k of n" share of similar past teams moving by 10 points or more
  * a winning, losing, unbeaten or winless run reaching a length worth a mention
Each story also carries the site's wording: the season-long pace projection against the lines at the last game, a separate
recent-form sentence (last five games against the season average, same +/-0.10 rule), a milestone line from the fixtures
(data/epl_fixtures.json, optional) and neutral wording for a mid-table club. The email opens with "This week in one line".
The first run (or a new season) only saves a baseline, so it never floods the email.
Plain counting on past cases; arithmetic on the pace is not a forecast. Standard library only.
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
FORM_BAND = 0.10  # same band as the site: last-five points per game vs the season average
FMON = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
NAMES = {  # (floor, 60% line) names, as the site words them
    "rel": ("the no-return line", "the historical 60% relegation threshold"),
    "top4": ("the floor line", "the historical 60% top-four line"),
    "title": ("the floor line", "the historical 60% title line"),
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
        self.cs = {"rel": {n: (l["cases"], l["seasons"]) for n, l in rel.items()}}
        for k in ("top4", "title"):
            self.t[k] = {l["n"]: (l["floor"], l["line60"]) for l in tg[k]["lines"]}
            self.cs[k] = {l["n"]: (l["cases"], l["seasons"]) for l in tg[k]["lines"]}

    def get(self, lens, n):
        f, z = self.t[lens].get(n, (None, None))
        return (f if f is not None and f >= 0 else None), (z if z is not None and z >= 0 else None)

    def drawn(self, lens, n):
        """(team-seasons, seasons) the lines at game n are drawn from."""
        return self.cs[lens].get(n, (0, 0))


def recent_pace(cum, n):
    k = min(5, n)
    base = cum[n - k - 1] if n > k else 0
    return max(0.0, (cum[n - 1] - base) / k), k


def season_total(pts, n, R):
    """Points at the last game if the club keeps its season-long pace: points + round(pace x games left), at most 3 a game."""
    return pts + (min(3 * R, half_up(pts / n * R)) if R > 0 and n > 0 else 0)


def margin_list(lens, tot, floor, z):
    """The site's wording of a total against the two lines: '3 below the no-return line (31) and 12 below ... (40)'."""
    nf, nz = NAMES[lens]
    items = []
    if floor is not None:
        items.append((tot - floor, nf, floor))
    if z is not None:
        items.append((tot - z, nz, z))
    out = []
    for x, name, v in items:
        out.append(f"level with {name} ({v})" if x == 0 else f"{abs(x)} {'above' if x > 0 else 'below'} {name} ({v})")
    return " and ".join(out)


def form_class(rec_ppg, season_ppg):
    """Recent form against the season average: 'below', 'inline' or 'above' (site rule, band 0.10)."""
    delta = half_up((rec_ppg - season_ppg) * 1e6) / 1e6
    if delta <= -FORM_BAND + 1e-9:
        return "below", delta
    if delta >= FORM_BAND - 1e-9:
        return "above", delta
    return "inline", delta


def date_window(w):
    a = [int(x) for x in w[0].split("-")]
    b = [int(x) for x in w[1].split("-")]
    if w[0] == w[1]:
        return f"{a[2]} {FMON[a[1] - 1]} {a[0]}"
    if a[0] == b[0] and a[1] == b[1]:
        return f"{a[2]} to {b[2]} {FMON[a[1] - 1]} {a[0]}"
    return f"{a[2]} {FMON[a[1] - 1]}{'' if a[0] == b[0] else ' ' + str(a[0])} to {b[2]} {FMON[b[1] - 1]} {b[0]}"


def long_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {FMON[m - 1]} {y}"


def load_fixtures(season):
    """data/epl_fixtures.json if it passes the site's checks (season, complete, columns, built within 14 days of meta.generated); else None.
    Per-club checks (first game = games played + 1, count = games left) are made in milestones()."""
    try:
        fx = load_json(DATA / "epl_fixtures.json")
        if fx.get("season") != season or fx.get("complete") is not True or fx.get("columns") != ["n", "gw", "opp", "ha"]:
            return None
        try:
            ref = datetime.strptime(load_json(DATA / "meta.json")["generated"], "%Y-%m-%d")
        except Exception:
            ref = datetime.now(timezone.utc).replace(tzinfo=None)
        if abs((ref - datetime.strptime(fx["built"], "%Y-%m-%d")).days) > 14:
            return None
        return fx
    except Exception:
        return None


def milestones(team, lens, pts, n0, N, L, fx):
    """The site's milestone rule (current season, latest game): the game from which the whole-point season-pace total stays on the
    milestone side of a line through the last game. Skipped if already true from the next game on or never true at the last game.
    Returns [(game, total, line, label, direction, fixture-or-None)], earliest first."""
    if n0 >= N:
        return []
    rows = None
    if fx:
        r = fx["teams"].get(team)
        if r and r[0][0] == n0 + 1 and len(r) == N - n0:
            rows = r
    rel = lens == "rel"
    fs = "no-return" if rel else "floor"
    defs = [
        (lambda T, f, z: f is not None and T <= f, 0, fs, f"at or below the {fs} line"),
        (lambda T, f, z: z is not None and (T <= z if rel else T >= z), 1, "60%", f"{'at or below' if rel else 'at or above'} the 60% line"),
    ]
    out = []
    for ok, idx, label, direction in defs:
        seq = []
        for n in range(n0 + 1, N + 1):
            T = half_up(pts + pts / n0 * (n - n0))
            lines = L.get(lens, n)
            seq.append((n, T, lines, ok(T, *lines)))
        if not seq or not seq[-1][3] or all(x[3] for x in seq):
            continue
        g = len(seq) - 1
        while g > 0 and seq[g - 1][3]:
            g -= 1
        n, T, lines, _ = seq[g]
        row = next((x for x in rows if x[0] == n), None) if rows else None
        fxd = {"gw": row[1], "when": date_window(fx["matchdays"][str(row[1])]), "opp": row[2], "ha": row[3]} if row else None
        out.append((n, T, lines[idx], label, direction, fxd))
    return sorted(out, key=lambda m: m[0])


def milestone_text(team, m, N):
    n, T, line, label, direction, fxd = m
    if n == N:  # only the last game qualifies: say where the total lands, as the site does
        rel = f"level with the {label} line" if T == line else direction
        end = f" The last game is matchday {fxd['gw']}, around {fxd['when']}, {'at home to ' if fxd['ha'] == 'H' else 'away to '}{fxd['opp']}." if fxd else ""
        return f"On season-long pace, {team} reach {T} pts at game {n}, {rel} ({line}).{end}"
    tail = f": matchday {fxd['gw']}, around {fxd['when']}, {'at home to ' if fxd['ha'] == 'H' else 'away to '}{fxd['opp']}" if fxd else ""
    return f"On season-long pace ({T} pts at game {n} vs. a {line}-point {label} line), {team} stays {direction} from game {n} through game {N}{tail}."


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
    fx = load_fixtures(season)
    events_cfg = cfg.get("point_events", {}).get(season, [])
    runs = team_runs(cur["matches"], cur["match_columns"])

    prev = load_json(state_path) if state_path.exists() else {}
    baseline = prev.get("season") != season or not prev.get("teams")
    pt = prev.get("teams", {})

    new_state, stories = {}, []
    pace_same = prev.get("pace_basis") == "season"  # an older state file is not compared on the pace flag
    for row in table:
        team, n, pts, rank = row["team"], row["played"], row["pts"], row["rank"]
        lens, mid = lens_for(rank, route, seasons, n, pts)
        st = {k: status_for(k, pts, *L.get(k, n)) for k in LENSES}
        ppg, kk = recent_pace(row["cum"], n)
        R = N - n
        tot = season_total(pts, n, R)  # season-long pace is the headline series
        fN, zN = L.get(lens, N)
        form = None
        if n > 5 and R > 0 and not any(e["team"] == team for e in events_cfg):
            cls, delta = form_class(ppg, pts / n)
            form = {"cls": cls, "ppg": round(ppg, 2), "games": kk, "total": pts + min(3 * R, half_up(ppg * R)), "delta": round(delta, 3)}
        ms = [milestone_text(team, m, N) for m in milestones(team, lens, row["cum"][n - 1], n, N, L, fx)]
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

        ev = []  # (score, text, kind)
        # 1. crossing a line for this lens
        if old["status"].get(lens) != st[lens]:
            o, c = old["status"].get(lens), st[lens]
            ev.append((7 if c == "nr" else 5, f"moved from {STATUS_TEXT[lens].get(o, 'an earlier position')} to {STATUS_TEXT[lens][c]}", "line"))
        # 2. table boundaries
        was_bottom, is_bottom = old["rank"] > T - spots, rank > T - spots
        if is_bottom != was_bottom:
            ev.append((6, f"{'dropped into' if is_bottom else 'climbed out of'} the bottom {spots} places (now {ordinal(rank)})", "zone"))
        if (rank <= 4) != (old["rank"] <= 4):
            ev.append((5, f"{'moved into' if rank <= 4 else 'fell out of'} the top four (now {ordinal(rank)})", "zone"))
        if rank == 1 and old["rank"] != 1:
            ev.append((4, "took over at the top of the table", "leader"))
        # 3. season-pace total crossing the 60% line at the last game
        if pace_same and proj_ok is not None and old.get("proj_ok") is not None and proj_ok != old["proj_ok"]:
            side = ("above" if proj_ok else "below") if lens == "rel" else ("at or above" if proj_ok else "below")
            ev.append((4, f"moved to a season pace {side} the 60% line (about {tot} points over {N} games, line {zN})", "pace"))
        # 4. share of similar past teams moving
        if share is not None and old.get("share") is not None and len(rows) >= 10 and old.get("share_n", 0) >= 10 and abs(share - old["share"]) >= 0.10:
            ev.append((3, f"saw the share of similar past teams that {GOAL[lens]} move from {pct(old['share'])} to {pct(share)}", "share"))
        # 5. runs
        for kind, (thr, word) in RUN_RULES.items():
            v, ov = r_now.get(kind, 0), old.get("runs", {}).get(kind, 0)
            if v >= thr and v > ov and not (kind == "unbeaten" and r_now.get("win_run", 0) >= RUN_RULES["win_run"][0]) \
                    and not (kind == "winless" and r_now.get("lose_run", 0) >= RUN_RULES["lose_run"][0]):
                ev.append((2 + 0.2 * (v - thr), f"have {word.format(n=v)}", "run"))
        if not ev:
            continue
        ev.sort(key=lambda e: -e[0])
        ci = wilson(k, len(rows))
        stories.append({
            "team": team, "lens": lens, "mid": mid, "rank": rank, "played": n, "pts": pts, "gd": row["gd"], "score": round(ev[0][0], 2),
            "events": [t for _, t, _k in ev], "kinds": [k_ for _, _t, k_ in ev],
            "season": {"ppg": round(pts / n, 2), "total_at_last_game": tot, "games_left": R, "line60": zN, "floor": fN,
                       "drawn": L.drawn(lens, N)},
            "form": form, "milestones": ms,
            "history": {"k": k, "n": len(rows), "ci": ci, "hit": examples(rows, True), "miss": examples(rows, False)},
        })

    stories.sort(key=lambda s: (-s["score"], s["team"]))
    n_stories_all = len(stories)
    stories = stories[: args.max_stories]
    ms_used = any(" matchday " in t for st_ in stories for t in st_["milestones"])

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
               "stories": stories, "stories_all": n_stories_all, "opener": opener_line(stories, n_stories_all, baseline),
               "fixtures_built": fx["built"] if fx and ms_used else "", "min_share": route["min_share"], "stand": stand, "first_season": min(seasons), "support_url": support_url()}

    (out / "digest.md").write_text(render_md(payload), encoding="utf-8")
    (out / "digest.html").write_text(render_html(payload), encoding="utf-8")
    (out / "digest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if not args.dry_run:
        state_path.write_text(json.dumps({"season": season, "matches_played": cur["matches_played"], "pace_basis": "season", "teams": new_state},
                                         indent=1, sort_keys=True), encoding="utf-8")
    print(f"digest: {'baseline saved' if baseline else str(len(stories)) + ' stories'}; matches {cur['matches_played']} ({delta:+d})")


def story_lines(s, min_share=0.05):
    """Plain sentences for one club (shared by the Markdown and HTML versions). Same wording as the site."""
    h, r, f = s["history"], s["season"], s["form"]
    team, lens = s["team"], s["lens"]
    head = f"{team} {s['events'][0]}."
    out = [f"Now {ordinal(s['rank'])} with {pts_w(s['pts'])} from {s['played']} games (goal difference {s['gd']:+d})."]
    if s.get("mid"):
        out.append(f"Mid-table: fewer than {half_up(min_share * 100)}% of similar past teams were relegated or finished in the top four, "
                   "so the relegation lines below are shown for reference.")
    if r["games_left"] > 0:
        fl, z = r["floor"], r["line60"]
        ml = margin_list(lens, r["total_at_last_game"], fl, z)
        out.append("At their season-long pace, they are projected to finish on approximately "
                   f"{r['total_at_last_game']} points" + (f", {ml}" if ml else "") + ". Arithmetic, not a forecast.")
        if f:
            fml = margin_list(lens, f["total"], fl, z)
            cases, seasons = r["drawn"]
            lead = "Recent form is " + {"below": "below", "inline": "in line with", "above": "above"}[f["cls"]] + " the season average."
            out.append(f"{lead} At {f['ppg']:.2f} points per game over their last five matches, {team} are projected to finish on approximately "
                       f"{f['total']} points" + (f", {fml}" if fml else "") + f". Lines are drawn from {cases} team-seasons across {seasons} seasons.")
        out.extend(s.get("milestones", []))
    if len(s["events"]) > 1:
        out.append("Also this week, they " + "; ".join(s["events"][1:]) + ".")
    if h["n"]:
        lo, hi = h["ci"]
        ref = "For reference, of" if s.get("mid") else "Of"
        line = f"{ref} {h['n']} past teams within a point of this total after {s['played']} games, {h['k']} {GOAL[lens]} ({pct(h['k'] / h['n'])}; 95% interval: {pct(lo)}–{pct(hi)})."
        if h["miss"]:
            line += f" Ones that {OTHER[lens]}: {', '.join(h['miss'])}."
        if h["hit"]:
            line += f" Ones that {HIT[lens]}: {', '.join(h['hit'])}."
        out.append(line)
        if h["n"] < 30:
            out.append(f"Small cohort ({h['n']} past cases). With finite n, the 95% Wilson interval is broad; treat this as an initial reference rather than a settled pattern.")
    return head, out


def opener_line(stories, total, baseline):
    """'This week in one line', rule-based from the stories: the top story, how many other clubs also have one, and a new leader if not already named."""
    if baseline or not stories:
        return ""
    top = stories[0]
    parts = [f"{top['team']} {top['events'][0]}"]
    rest = total - 1
    if rest > 0:
        parts.append(f"{rest} other {'club has' if rest == 1 else 'clubs have'} a story too")
    leader = next((x for x in stories[1:] if "leader" in x["kinds"]), None)
    if leader and "leader" not in top["kinds"]:
        parts.append(f"{leader['team']} took over at the top")
    return "; ".join(parts) + "."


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
    if p.get("opener"):
        L += [f"**This week in one line:** {p['opener']}", ""]
    for i, s in enumerate(p["stories"], 1):
        head, body = story_lines(s, p['min_share'])
        L += [f"### {i}. {head}", *body, ""]
    if p.get("fixtures_built"):
        L += [f"*Fixture dates as scheduled on {long_date(p['fixtures_built'])}.*", ""]
    L += ["## Where things stand", *[f"- {x}" for x in p["stand"]], "", "---",
          f"*Plain counting on real Premier League results ({p['first_season']} onward). Describes past cases, not a prediction.*"]
    if p.get("support_url"):
        L += ["", f"Football Lab is free, with no ads. If it helps, you can buy me a coffee: {p['support_url']}"]
    return "\n".join(L) + "\n"


def render_html(p):
    e = html.escape
    parts = []
    for i, s in enumerate(p["stories"], 1):
        head, body = story_lines(s, p['min_share'])
        parts.append(f'<div style="margin:0 0 16px;padding:0 0 12px;border-bottom:1px solid #f3f4f6;"><p style="margin:0 0 6px;font-weight:600;color:#111827;">{i}. {e(head)}</p>'
                     + "".join(f'<p style="margin:0 0 6px;font-size:14px;color:#374151;">{e(b)}</p>' for b in body) + "</div>")
    support = (f'<p style="margin:14px 0 0;font-size:13px;color:#4b5563;">Football Lab is free, with no ads. If it helps, you can <a href="{e(p["support_url"])}" style="color:#0f766e;">buy me a coffee on Ko-fi</a>.</p>'
               if p.get("support_url") else "")
    opener = (f'<p style="margin:0 0 16px;font-size:15px;color:#111827;"><strong>This week in one line:</strong> {e(p["opener"])}</p>' if p.get("opener") else "")
    fxnote = (f'<p style="margin:0 0 12px;font-size:12px;color:#6b7280;">Fixture dates as scheduled on {e(long_date(p["fixtures_built"]))}.</p>' if p.get("fixtures_built") else "")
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
{opener}
{"".join(parts)}{fxnote}
<h3 style="margin:18px 0 8px;font-size:16px;color:#111827;">Where things stand</h3>
<ul style="margin:0 0 16px;padding-left:20px;font-size:14px;color:#374151;">{stand}</ul>
<hr style="border:none;border-top:1px solid #e5e7eb;margin:18px 0 14px;">
<p style="margin:0;font-size:12px;font-style:italic;color:#6b7280;">Plain counting on real Premier League results ({e(p['first_season'])} onward). Describes past cases, not a prediction.</p>
{support}
</div></body></html>
"""


if __name__ == "__main__":
    main()
