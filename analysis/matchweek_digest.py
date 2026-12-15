#!/usr/bin/env python3
"""Football Lab - Weekly Matchweek Digest Scanner.

Run from repo root after check_stage3.py:
  python analysis/matchweek_digest.py --out-dir outputs

Reads:  data/epl_current.json, data/epl_lines.json, data/epl_targets.json,
        data/epl_teamgames.json, data/meta.json, config/leagues.json
Writes: <out-dir>/digest.md, <out-dir>/digest.html, <out-dir>/digest.json,
        <out-dir>/digest_state.json
Standard library only. Does not mutate data/*.json.
"""
import argparse
import html
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CFG_PATH = ROOT / "config" / "leagues.json"

LENS_META = {
    "rel": {"label": "Relegation", "floor": "no-return line", "verb": "were relegated", "never": "stayed up", "cut": "rel"},
    "top4": {"label": "Top four", "floor": "floor line", "verb": "finished in the top four", "never": "finished in the top four", "cut": "top4"},
    "title": {"label": "Title", "floor": "floor line", "verb": "won the title", "never": "won the title", "cut": "title"},
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def wilson(k: int, n: int):
    if n <= 0:
        return None
    z = 1.96
    p = k / n
    d = 1.0 + (z * z) / n
    c = (p + (z * z) / (2.0 * n)) / d
    h = z * math.sqrt((p * (1.0 - p)) / n + (z * z) / (4.0 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def pct(x: float) -> str:
    return f"{round(x * 100)}%"


def ordinal(n: int) -> str:
    if 10 <= (n % 100) <= 20:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def fmt_gd(gd: int | None) -> str:
    if gd is None:
        return ""
    return f"GD {'+' if gd > 0 else ''}{gd}"


def rank_range(pts_list, p: int):
    hi = sum(1 for v in pts_list if v > p)
    eq = sum(1 for v in pts_list if v == p)
    return hi + 1, hi + max(1, eq), len(pts_list)


def sample_caveat(n: int, game_n: int, modern_games: int) -> str | None:
    if game_n > modern_games:
        return f"Only 42-game seasons reach game {game_n}; very few historical teams."
    if n == 0:
        return "No comparable past teams."
    if n < 10:
        return f"Very small sample (n={n}); treat as an anecdote, not a pattern."
    if n < 30:
        return f"Small sample (n={n}); wide 95% interval."
    return None


def _humanize_bracket_tag(match: re.Match) -> str:
    inner = match.group(1).strip()
    parts = [p.strip() for p in re.split(r"\s*\(\s*", inner.rstrip(")")) if p.strip()]
    if not parts:
        return ""
    label = parts[0].lower().capitalize()
    if len(parts) > 1:
        return f"{label} ({', '.join(parts[1:])})."
    return f"{label}."


def render_html(
    season: str,
    today_str: str,
    matches_played: int,
    new_matches_delta: int,
    source: str,
    is_quiet: bool,
    top_events: list[dict],
) -> str:
    e_season = html.escape(season)
    e_today = html.escape(today_str)
    e_source = html.escape(source)

    if is_quiet:
        body_section = """
  <div style="background-color: #f9fafb; border: 1px solid #e5e7eb; border-radius: 8px; padding: 18px 20px; margin: 16px 0 20px 0;">
    <p style="margin: 0; font-size: 15px; font-weight: 500; color: #374151;">No new event this week.</p>
  </div>"""
    else:
        cards = []
        for i, ev in enumerate(top_events, 1):
            headline = html.escape(ev["headline"])
            clean_detail = re.sub(r"^\[([^\]]+)\]\s*", _humanize_bracket_tag, ev["detail"])
            detail_html = html.escape(clean_detail)
            is_last = i == len(top_events)
            border_style = "" if is_last else "border-bottom: 1px solid #e5e7eb; padding-bottom: 14px;"
            cards.append(f"""
  <div style="margin-bottom: 14px; {border_style}">
    <p style="margin: 0 0 5px 0; font-size: 15px; font-weight: 600; color: #111827;">
      {i}. {headline}
    </p>
    <p style="margin: 0; font-size: 14px; color: #374151;">
      {detail_html}
    </p>
  </div>""")
        body_section = f"""
  <h3 style="margin: 0 0 14px 0; font-size: 16px; font-weight: 600; color: #111827;">What happened this gameweek</h3>
{''.join(cards)}"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Football Lab — Weekly Digest ({e_season})</title>
</head>
<body style="margin: 0; padding: 24px 16px; background-color: #ffffff; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1f2937; line-height: 1.55;">
  <div style="max-width: 640px; margin: 0 auto;">
    <h2 style="margin: 0 0 8px 0; font-size: 21px; font-weight: 700; letter-spacing: -0.01em; color: #111827;">
      Football Lab &mdash; Weekly Digest ({e_season})
    </h2>
    <p style="margin: 0 0 16px 0; font-size: 13px; color: #4b5563;">
      <strong>Run:</strong> {e_today} &middot; <strong>Matches played:</strong> {matches_played} (+{new_matches_delta} since last check) &middot;
      <strong>Source:</strong> <code style="background-color: #f3f4f6; padding: 2px 5px; border-radius: 4px; font-size: 12px; color: #111827;">{e_source}</code>
    </p>
    <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 16px 0 18px 0;">
{body_section}
    <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 18px 0 14px 0;">
    <p style="margin: 0; font-size: 12px; font-style: italic; color: #6b7280;">
      Plain counting on real Premier League results (<code style="background-color: #f3f4f6; padding: 1px 4px; border-radius: 3px; font-style: normal; color: #374151;">1992-93</code> onward). Describes past cases, not a prediction.
    </p>
  </div>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Generate weekly Football Lab editorial digest.")
    ap.add_argument("--out-dir", default="outputs", help="Directory for digest.md, digest.html, digest.json, and digest_state.json")
    ap.add_argument("--max-stories", type=int, default=5, help="Maximum key events in editorial summary")
    args = ap.parse_args()

    out_dir = (ROOT / args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    state_path = out_dir / "digest_state.json"

    cur = load_json(DATA / "epl_current.json")
    lines_raw = load_json(DATA / "epl_lines.json")["lines"]
    tgt = load_json(DATA / "epl_targets.json")
    tgames = load_json(DATA / "epl_teamgames.json")["seasons"]
    meta = load_json(DATA / "meta.json")["leagues"]["epl"]
    cfg = load_json(CFG_PATH)["leagues"]["epl"] if CFG_PATH.exists() else {}

    rel_lines = {x["n"]: x for x in lines_raw}
    t4_lines = {x["n"]: x for x in tgt["targets"]["top4"]["lines"]}
    ti_lines = {x["n"]: x for x in tgt["targets"]["title"]["lines"]}

    route_cfg = cfg.get("lens_routing", {"title_max_position": 3, "top4_max_position": 8})
    title_max = route_cfg.get("title_max_position", 3)
    top4_max = route_cfg.get("top4_max_position", 8)

    season = cur["season"]
    matches_played = cur["matches_played"]
    source = cur.get("source", "unknown")
    total_games = cur["rules"]["games"]
    total_teams = cur["rules"]["teams"]
    point_events = cfg.get("point_events", {}).get(season, [])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    prev_state = load_json(state_path) if state_path.exists() else {}
    prev_season = prev_state.get("season")
    prev_matches = prev_state.get("matches_played", -1)
    new_matches = matches_played - prev_matches if prev_season == season else matches_played

    pool = []
    for s, teams in tgames.items():
        for team_name, rec in teams.items():
            pool.append({
                "season": s,
                "team": team_name,
                "cum": rec["cum"],
                "final_pts": rec["final_pts"],
                "final_rank": rec["final_rank"],
                "relegated": rec["relegated"],
            })

    def get_line(lens: str, n: int):
        n_clamped = max(1, min(42, n))
        if lens == "rel":
            row = rel_lines[n_clamped]
            return {"floor": row["no_return"], "line60": row["line60"], "cases": row["cases"], "seasons": row["seasons"]}
        src = t4_lines[n_clamped] if lens == "top4" else ti_lines[n_clamped]
        return {"floor": src["floor"], "line60": src["line60"], "cases": src["cases"], "seasons": src["seasons"]}

    def hit_outcome(c, lens: str) -> bool:
        if lens == "rel":
            return bool(c["relegated"])
        if lens == "top4":
            return c["final_rank"] <= 4
        return c["final_rank"] == 1

    def match_cohort(n: int, pts: int, tol: int, lens: str):
        matched = [c for c in pool if len(c["cum"]) >= n and abs(c["cum"][n - 1] - pts) <= tol]
        k = sum(1 for c in matched if hit_outcome(c, lens))
        return k, len(matched)

    table = cur.get("table", [])
    full_table = len(table) == total_teams
    all_pts = [r["pts"] for r in table]

    events = []

    if new_matches > 0 and table:
        for row in table:
            team = row["team"]
            n = row["played"]
            pts = row["pts"]
            gd = row.get("gd")
            gd_cum = row.get("gd_cum", [])
            cum = row.get("cum", [])
            if n < 1:
                continue

            exact_rk = row.get("rank")
            if isinstance(exact_rk, int):
                rk_label = ordinal(exact_rk)
                rk_num = exact_rk
            else:
                best_rk, worst_rk, _ = rank_range(all_pts, pts)
                rk_label = ordinal(best_rk) if best_rk == worst_rk else f"{ordinal(best_rk)}–{ordinal(worst_rk)}"
                rk_num = best_rk

            gd_str = fmt_gd(gd)
            stat_tag = f"{pts} pts, {gd_str}, {rk_label}" if gd_str else f"{pts} pts, {rk_label}"

            if not full_table:
                lens = "rel"
            elif rk_num <= title_max:
                lens = "title"
            elif rk_num <= top4_max:
                lens = "top4"
            else:
                lens = "rel"

            lm = LENS_META[lens]
            L = get_line(lens, n)
            L_end = get_line(lens, total_games)
            rem = total_games - n
            ppg_now = pts / n
            k1, n1 = match_cohort(n, pts, 1, lens)
            ci1 = wilson(k1, n1)
            caveat = sample_caveat(n1, n, total_games)

            prev_pts = cum[n - 2] if len(cum) >= 2 and n >= 2 else None
            L_prev = get_line(lens, n - 1) if n >= 2 else None
            prev_gd = gd_cum[n - 2] if len(gd_cum) >= 2 and n >= 2 else None
            gd_delta_str = ""
            if gd is not None and prev_gd is not None:
                d_gd = gd - prev_gd
                gd_delta_str = f" (GD {'+' if d_gd > 0 else ''}{d_gd} in last game)"

            if L["floor"] is not None and L["floor"] >= 0 and pts <= L["floor"]:
                crossed = (
                    prev_pts is not None
                    and L_prev is not None
                    and L_prev["floor"] is not None
                    and prev_pts > L_prev["floor"]
                )
                score = 100 if crossed else 85
                status_tag = "NEWLY CROSSED" if crossed else "ACTIVE"
                headline = (
                    f"{team} ({stat_tag} after {n} games) sits at or below "
                    f"the {lens} {lm['floor']} ({L['floor']} pts)."
                )
                detail = (
                    f"[{status_tag}{gd_delta_str}] In {L['seasons']} historical seasons ({L['cases']} team-seasons), "
                    f"no club on {pts} pts or fewer after game {n} {lm['never']}. "
                    f"Within ±1 pt: {k1} of {n1} ({pct(k1 / n1) if n1 else '–'}"
                    f"{f', 95% CI {pct(ci1[0])}–{pct(ci1[1])}' if ci1 else ''})."
                )
                if caveat:
                    detail += f" Caveat: {caveat}"
                events.append({
                    "score": score,
                    "type": "floor_breach",
                    "team": team,
                    "lens": lens,
                    "played": n,
                    "pts": pts,
                    "gd": gd,
                    "rank": rk_label,
                    "headline": headline,
                    "detail": detail,
                    "cohort_pm1": {"k": k1, "n": n1, "ci95": [round(x, 4) for x in ci1] if ci1 else None},
                    "caveat": caveat,
                })

            elif lens == "rel" and L["line60"] is not None and L["line60"] >= 0 and pts <= L["line60"]:
                crossed = (
                    prev_pts is not None
                    and L_prev is not None
                    and L_prev["line60"] is not None
                    and prev_pts > L_prev["line60"]
                )
                if crossed or n >= 10:
                    score = 78 if crossed else 60
                    status_tag = "NEWLY ENTERED" if crossed else "IN ZONE"
                    headline = (
                        f"{team} ({stat_tag} after {n} games) is inside "
                        f"the relegation 60% zone (≤{L['line60']} pts)."
                    )
                    detail = (
                        f"[{status_tag}{gd_delta_str}] {pts - L['floor']} pts above the no-return line ({L['floor']} pts). "
                        f"Historical ±1 pt cohort: {k1} of {n1} relegated ({pct(k1 / n1) if n1 else '–'}"
                        f"{f', 95% CI {pct(ci1[0])}–{pct(ci1[1])}' if ci1 else ''})."
                    )
                    if caveat:
                        detail += f" Caveat: {caveat}"
                    events.append({
                        "score": score,
                        "type": "rel_60_zone",
                        "team": team,
                        "lens": lens,
                        "played": n,
                        "pts": pts,
                        "gd": gd,
                        "rank": rk_label,
                        "headline": headline,
                        "detail": detail,
                        "cohort_pm1": {"k": k1, "n": n1, "ci95": [round(x, 4) for x in ci1] if ci1 else None},
                        "caveat": caveat,
                    })

            elif lens in ("title", "top4") and L["line60"] is not None and pts >= L["line60"]:
                crossed = (
                    prev_pts is not None
                    and L_prev is not None
                    and L_prev["line60"] is not None
                    and prev_pts < L_prev["line60"]
                )
                if crossed or n >= 12:
                    score = 80 if crossed else 62
                    status_tag = "NEWLY REACHED" if crossed else "ABOVE LINE"
                    headline = (
                        f"{team} ({stat_tag} after {n} games) sits at or above "
                        f"the {lm['label'].lower()} 60% line ({L['line60']} pts)."
                    )
                    detail = (
                        f"[{status_tag}{gd_delta_str}] Historical ±1 pt cohort: {k1} of {n1} {lm['verb']} "
                        f"({pct(k1 / n1) if n1 else '–'}{f', 95% CI {pct(ci1[0])}–{pct(ci1[1])}' if ci1 else ''})."
                    )
                    if caveat:
                        detail += f" Caveat: {caveat}"
                    events.append({
                        "score": score,
                        "type": "target_60_line",
                        "team": team,
                        "lens": lens,
                        "played": n,
                        "pts": pts,
                        "gd": gd,
                        "rank": rk_label,
                        "headline": headline,
                        "detail": detail,
                        "cohort_pm1": {"k": k1, "n": n1, "ci95": [round(x, 4) for x in ci1] if ci1 else None},
                        "caveat": caveat,
                    })

            if rem > 0 and L_end["line60"] is not None and L_end["line60"] >= 0:
                target_tot = (L_end["line60"] + 1) if lens == "rel" else L_end["line60"]
                need = target_tot - pts
                if need > 0:
                    req_ppg = need / rem
                    gap = req_ppg - ppg_now
                    if req_ppg > 3.0 or (n >= 10 and gap >= 0.75):
                        score = 72 if req_ppg > 3.0 else 58
                        out_of_reach = " (mathematically out of reach at >3.00 PPG)" if req_ppg > 3.0 else ""
                        headline = (
                            f"{team} ({rk_label}, {gd_str or f'{pts} pts'}) needs {need} pts from {rem} games "
                            f"({req_ppg:.2f} PPG vs {ppg_now:.2f} so far) to reach the {lm['label'].lower()} "
                            f"60% benchmark ({target_tot} pts){out_of_reach}."
                        )
                        detail = (
                            f"Arithmetic pace check at game {n}{gd_delta_str}. "
                            f"Historical ±1 pt cohort: {k1} of {n1} {lm['verb']}."
                        )
                        events.append({
                            "score": score,
                            "type": "pace_gap",
                            "team": team,
                            "lens": lens,
                            "played": n,
                            "pts": pts,
                            "gd": gd,
                            "rank": rk_label,
                            "headline": headline,
                            "detail": detail,
                            "cohort_pm1": {"k": k1, "n": n1, "ci95": [round(x, 4) for x in ci1] if ci1 else None},
                            "caveat": caveat,
                        })

        for ev in point_events:
            if ev.get("date", "") <= today_str:
                t_row = next((r for r in table if r["team"] == ev["team"]), None)
                pts_str = f"{t_row['pts']} pts after {t_row['played']} games" if t_row else "active table"
                delta_str = f"+{ev['delta']}" if ev["delta"] > 0 else str(ev["delta"])
                events.append({
                    "score": 90,
                    "type": "point_event",
                    "team": ev["team"],
                    "lens": "rel",
                    "played": t_row["played"] if t_row else None,
                    "pts": t_row["pts"] if t_row else None,
                    "gd": t_row.get("gd") if t_row else None,
                    "rank": ordinal(t_row["rank"]) if t_row and isinstance(t_row.get("rank"), int) else None,
                    "headline": f"Points adjustment for {ev['team']}: {delta_str} pts effective {ev['date']} ({pts_str}).",
                    "detail": f"Ruling note: {ev.get('note', 'Point adjustment recorded in config/leagues.json')}.",
                    "cohort_pm1": None,
                    "caveat": None,
                })

    best_by_team = {}
    for ev in sorted(events, key=lambda x: (-x["score"], x["team"])):
        if ev["team"] not in best_by_team:
            best_by_team[ev["team"]] = ev
    top_events = list(best_by_team.values())[: args.max_stories]

    is_quiet = len(top_events) == 0
    status_line = "No new event this week" if is_quiet else f"{len(top_events)} key gameweek event(s) flagged"
    new_matches_delta = max(0, new_matches)

    payload = {
        "generated_utc": now_iso,
        "season": season,
        "matches_played": matches_played,
        "new_matches_since_last_run": new_matches_delta,
        "source": source,
        "historical_seasons": f"{meta['first_season']} to {meta['last_season']} ({meta['season_count']} seasons)",
        "quiet_run": is_quiet,
        "summary": status_line,
        "events": top_events,
    }

    md_lines = [
        f"# Football Lab — Weekly Digest ({season})",
        f"- **Run:** {today_str} · **Matches played:** {matches_played} (+{new_matches_delta} since last check) · **Source:** `{source}`",
        "",
    ]
    if is_quiet:
        md_lines.append("No new event this week.")
    else:
        md_lines.append("## What happened this gameweek")
        md_lines.append("")
        for i, ev in enumerate(top_events, 1):
            md_lines.append(f"{i}. **{ev['headline']}**")
            md_lines.append(f"   {ev['detail']}")
            md_lines.append("")
        md_lines.append("---")
        md_lines.append("*Plain counting on real Premier League results (`1992-93` onward). Describes past cases, not a prediction.*")

    html_doc = render_html(
        season=season,
        today_str=today_str,
        matches_played=matches_played,
        new_matches_delta=new_matches_delta,
        source=source,
        is_quiet=is_quiet,
        top_events=top_events,
    )

    (out_dir / "digest.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "digest.md").write_text("\n".join(md_lines).strip() + "\n", encoding="utf-8")
    (out_dir / "digest.html").write_text(html_doc, encoding="utf-8")
    state_path.write_text(
        json.dumps({"season": season, "matches_played": matches_played, "updated_utc": now_iso}, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {out_dir / 'digest.md'}, {out_dir / 'digest.html'}, and {out_dir / 'digest.json'} ({status_line})")


if __name__ == "__main__":
    main()