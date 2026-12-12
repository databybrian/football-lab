"""Core tables: per-game points, historical lines, current table, relegation-fight assessment."""
import numpy as np, pandas as pd
import config as C

# ------------------------------------------------------------- per-game points
def build_team_seasons(m: pd.DataFrame) -> pd.DataFrame:
    """One row per team per game with cumulative points. Final table info is filled for completed seasons only."""
    m = m.sort_values(["season", "seq"])
    h = m.assign(team=m.home, gf=m.home_goals, ga=m.away_goals)
    a = m.assign(team=m.away, gf=m.away_goals, ga=m.home_goals)
    long = pd.concat([h, a]).sort_values(["season", "seq"], kind="stable")
    long["pts"] = np.select([long.gf > long.ga, long.gf == long.ga], [3, 1], 0)
    long["game"] = long.groupby(["season", "team"]).cumcount() + 1
    long["cum_pts"] = long.groupby(["season", "team"]).pts.cumsum()
    long = long[["season", "team", "game", "seq", "date", "gf", "ga", "pts", "cum_pts"]]

    fin = long.groupby(["season", "team"]).agg(final_pts=("pts", "sum"), gf=("gf", "sum"), ga=("ga", "sum"), played=("game", "max")).reset_index()
    fin["gd"] = fin.gf - fin.ga
    for (s, t), d in C.DEDUCTIONS.items():
        fin.loc[(fin.season == s) & (fin.team == t), "final_pts"] -= d
    fin["complete"] = fin.played == fin.season.map(lambda s: C.GAMES_IN_SEASON.get(s, 38))
    done = fin[fin.groupby("season").complete.transform("all")].copy()
    done = done.sort_values(["season", "final_pts", "gd", "gf"], ascending=[True, False, False, False])
    done["rank"] = done.groupby("season").cumcount() + 1
    n = done.groupby("season").team.transform("count")
    done["relegated"] = done["rank"] > n - done.season.map(C.RELEGATION_SPOTS).fillna(3)
    return long.merge(done[["season", "team", "final_pts", "rank", "relegated"]], on=["season", "team"], how="left")

# ------------------------------------------------------------- historical lines
def thresholds(ts: pd.DataFrame, share: float = C.SHARE_THRESHOLD) -> pd.DataFrame:
    """For each game number n: the 'no-return' points (highest total with zero survivors at/below it)
    and the 60% line (highest total where >= 60% of teams at/below it were relegated)."""
    hist = ts[ts.relegated.notna()].copy(); hist["relegated"] = hist.relegated.astype(bool)
    rows = []
    for n in range(1, 39):
        g = hist[hist.game == n]
        if g.empty: continue
        low_surv = g.loc[~g.relegated, "cum_pts"].min()
        p60 = None
        for p in range(0, 3 * n + 1):
            sub = g[g.cum_pts <= p]
            if len(sub) and sub.relegated.mean() >= share: p60 = p
        rows.append(dict(game=n, no_return_pts=low_surv - 1, lowest_survivor_pts=low_surv, line_60pct_pts=p60,
                         team_seasons=len(g), seasons=g.season.nunique()))
    df = pd.DataFrame(rows)
    # the 60% line should never fall as games pass: enforce with a running maximum (smooths small-sample wobble)
    df["line_60pct_pts"] = df.line_60pct_pts.fillna(-1).cummax().replace(-1, np.nan)
    return df

def safety_reference(ts: pd.DataFrame) -> dict:
    """Lowest total that ever kept a team up, and the median points of the last safe place (17th)."""
    fin = ts[ts.relegated.notna()].drop_duplicates(["season", "team"]).copy()
    fin["relegated"] = fin.relegated.astype(bool)
    safe = fin[~fin.relegated]
    last_safe = safe.sort_values("rank").groupby("season").tail(1)
    return dict(lowest_survivor=int(safe.final_pts.min()), median_last_safe=float(last_safe.final_pts.median()))

# ------------------------------------------------------------- current season
def current_table(ts: pd.DataFrame, season: str) -> pd.DataFrame:
    cur = ts[ts.season == season]
    rows = []
    for t, g in cur.groupby("team"):
        g = g.sort_values("game")
        p = len(g); pts = int(g.pts.sum())
        def ppg(k): return g.pts.tail(k).sum() / min(k, p) if p else np.nan
        rows.append(dict(team=t, played=p, points=pts, won=int((g.pts == 3).sum()), drawn=int((g.pts == 1).sum()),
                         lost=int((g.pts == 0).sum()), gf=int(g.gf.sum()), ga=int(g.ga.sum()),
                         last5_pts=int(g.pts.tail(5).sum()), last10_pts=int(g.pts.tail(10).sum()),
                         ppg_season=pts / p, ppg_last5=ppg(5), ppg_last10=ppg(10)))
    t = pd.DataFrame(rows); t["gd"] = t.gf - t.ga
    t = t.sort_values(["points", "gd", "gf"], ascending=False).reset_index(drop=True); t["pos"] = t.index + 1
    return t

def assess(table: pd.DataFrame, th: pd.DataFrame, hist_ts: pd.DataFrame, season_games: int = 38,
           margin: int = C.FIGHT_MARGIN, window: int = C.FORM_WINDOW) -> pd.DataFrame:
    """Status, historical odds and projections for every team in the current table."""
    hist = hist_ts[hist_ts.relegated.notna()].copy(); hist["relegated"] = hist.relegated.astype(bool)
    thi = th.set_index("game")
    n_teams = len(table); pts17 = int(table.points.iloc[n_teams - 4])        # 17th place = safety line
    out = []
    for r in table.itertuples():
        g, p = r.played, r.points
        nr = thi.no_return_pts.get(g, np.nan); p60 = thi.line_60pct_pts.get(g, np.nan)
        at_below = hist[(hist.game == g) & (hist.cum_pts <= p)]
        exact = hist[(hist.game == g) & (hist.cum_pts == p)]
        pace_s = r.ppg_season; pace_f = getattr(r, f"ppg_last{window}")
        left = season_games - g
        def crossing(pace):
            for k in range(0, left + 1):
                gg = g + k; v = thi.no_return_pts.get(gg, np.nan)
                if not np.isnan(v) and p + pace * k <= v: return gg
            return np.nan
        if p <= nr: status = "Past point of no return"
        elif not np.isnan(p60) and p <= p60: status = "In 60% danger zone"
        elif p <= pts17 + margin: status = "In the fight"
        else: status = "Not in the fight"
        out.append(dict(team=r.team, pos=r.pos, played=g, points=p, gd=r.gd, gap_to_17th=p - pts17,
                        no_return_line=nr, line_60pct=p60, pts_above_no_return=p - nr,
                        hist_teams_at_or_below=len(at_below), hist_relegated_at_or_below=int(at_below.relegated.sum()),
                        hist_share_relegated=at_below.relegated.mean() if len(at_below) else np.nan,
                        hist_teams_exactly=len(exact), hist_relegated_exactly=int(exact.relegated.sum()),
                        ppg_season=pace_s, ppg_form=pace_f, last5_pts=r.last5_pts, last10_pts=r.last10_pts,
                        proj_final_season_pace=p + pace_s * left, proj_final_form=p + pace_f * left,
                        crosses_no_return_season_pace=crossing(pace_s), crosses_no_return_form=crossing(pace_f),
                        ppg_needed_for_40=max(0.0, (C.SAFETY_MARK - p) / left) if left else np.nan, status=status))
    return pd.DataFrame(out)
