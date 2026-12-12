"""Share-ready charts for the weekly relegation-battle update."""
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config as C

INK, GRID = "#1f2430", "#e3e6ec"
STATUS_COLOR = {"Past point of no return": "#b3122d", "In 60% danger zone": "#e8743b",
                "In the fight": "#e3b505", "Not in the fight": "#9aa3b2"}
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": GRID, "axes.labelcolor": INK, "text.color": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})

def _frame(fig, ax, title, subtitle, footer):
    fig.text(0.04, 0.965, title, fontsize=17, fontweight="bold", ha="left", va="top")
    fig.text(0.04, 0.915, subtitle, fontsize=10.5, ha="left", va="top", color="#4a5263")
    fig.text(0.04, 0.012, footer, fontsize=7.6, ha="left", va="bottom", color="#7a8294", linespacing=1.3)
    ax.grid(axis="both", color=GRID, lw=.8); ax.set_axisbelow(True)

def fight_set(a: pd.DataFrame, max_teams: int = 8) -> pd.DataFrame:
    f = a[a.status != "Not in the fight"].sort_values("points")
    return f.head(max_teams) if len(f) else a.sort_values("points").head(max_teams)

def chart_lines(a, th, cur_ts, footer, out):
    f = fight_set(a); thx = th[th.game >= 8]
    fig, ax = plt.subplots(figsize=(11, 7)); fig.subplots_adjust(top=.85, bottom=.13, left=.07, right=.97)
    ax.step(thx.game, thx.line_60pct_pts, where="post", color="#e8743b", lw=2.2, label="60% line: ≥60% of teams at/below it went down")
    ax.step(thx.game, thx.no_return_pts, where="post", color="#b3122d", lw=3.2, label="Point of no return: no team at/below it has ever stayed up")
    ax.fill_between(thx.game, 0, thx.no_return_pts, step="post", color="#b3122d", alpha=.07)
    pal = plt.get_cmap("tab10")
    for i, r in enumerate(f.itertuples()):
        g = cur_ts[cur_ts.team == r.team].sort_values("game")
        ax.plot(g.game, g.cum_pts, color=pal(i), lw=2.4, label=f"{r.team}: {r.points} pts after {r.played}")
        ax.scatter([r.played], [r.points], color=pal(i), s=40, zorder=5)
        ax.plot([r.played, 38], [r.points, r.proj_final_season_pace], "--", color=pal(i), lw=1.4, alpha=.9)
    ax.set_xlim(8, 38.3); ax.set_ylim(0, max(45, a.proj_final_season_pace.max() * 0 + 45))
    ax.set_xlabel("Games played"); ax.set_ylabel("Points"); ax.legend(fontsize=8.5, loc="upper left", frameon=False)
    _frame(fig, ax, "The relegation lines since 1992", "Solid = points so far, dashed = projection at each team's season-average pace", footer)
    fig.savefig(out, dpi=170); plt.close(fig)

def chart_gap(a, footer, out):
    f = fight_set(a, 9)
    fig, ax = plt.subplots(figsize=(10.5, 6)); fig.subplots_adjust(top=.85, bottom=.13, left=.25, right=.95)
    y = np.arange(len(f))
    ax.barh(y, f.gap_to_17th, color=[STATUS_COLOR[s] for s in f.status], height=.62)
    ax.axvline(0, color=INK, lw=1.4)
    for yi, r in zip(y, f.itertuples()):
        ax.text(r.gap_to_17th + (.2 if r.gap_to_17th >= 0 else -.2), yi, f"{r.points} pts · {r.played} played",
                va="center", ha="left" if r.gap_to_17th >= 0 else "right", fontsize=9)
    ax.set_yticks(y); ax.set_yticklabels(f.team); ax.invert_yaxis(); lim = max(abs(f.gap_to_17th).max() + 7, 8)
    ax.set_xlim(-lim, lim); ax.set_xlabel("Points above / below 17th place (the last safe spot)")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in STATUS_COLOR.values() if c != STATUS_COLOR["Not in the fight"]],
              labels=[k for k in STATUS_COLOR if k != "Not in the fight"], fontsize=8.5, loc="lower right", frameon=False)
    _frame(fig, ax, "Who is in the relegation battle?", "Gap to safety. Colour = where each team sits against the historical lines", footer)
    fig.savefig(out, dpi=170); plt.close(fig)

def chart_history(a, footer, out):
    f = fight_set(a, 9).sort_values("hist_share_relegated", ascending=False)
    fig, ax = plt.subplots(figsize=(10.5, 6)); fig.subplots_adjust(top=.85, bottom=.13, left=.31, right=.93)
    y = np.arange(len(f)); share = f.hist_share_relegated.fillna(0) * 100
    bars = ax.barh(y, share, color=[STATUS_COLOR[s] for s in f.status], height=.62)
    for b, r in zip(bars, f.itertuples()):
        if r.hist_teams_at_or_below < 12: b.set_hatch("//"); b.set_edgecolor("white")
        ax.text(b.get_width() + 1, b.get_y() + b.get_height() / 2,
                f"{r.hist_relegated_at_or_below} of {r.hist_teams_at_or_below} went down", va="center", fontsize=9)
    ax.axvline(C.SHARE_THRESHOLD * 100, color="#e8743b", ls="--", lw=1.6); ax.text(C.SHARE_THRESHOLD * 100 + .5, -0.7, "60%", color="#e8743b", fontsize=9)
    ax.set_yticks(y); ax.set_yticklabels([f"{r.team} ({r.points} pts, {r.played}g)" for r in f.itertuples()]); ax.invert_yaxis()
    ax.set_xlim(0, 118); ax.set_xlabel("% of teams since 1992 on this many points or fewer, after the same number of games, who were relegated")
    ax.xaxis.label.set_size(8.5)
    _frame(fig, ax, "What history says", "Hatched bars = fewer than 12 comparable teams (small sample)", footer)
    fig.savefig(out, dpi=170); plt.close(fig)

def chart_projection(a, ref, footer, out):
    f = fight_set(a, 9).sort_values("proj_final_season_pace")
    fig, ax = plt.subplots(figsize=(10.5, 6)); fig.subplots_adjust(top=.85, bottom=.13, left=.25, right=.95)
    y = np.arange(len(f))
    ax.axvspan(0, ref["lowest_survivor"], color="#b3122d", alpha=.08)
    ax.axvline(ref["lowest_survivor"], color="#b3122d", lw=1.4, ls=":"); ax.text(ref["lowest_survivor"] - .3, 1.012, f"lowest ever survivor: {ref['lowest_survivor']}", ha="right", fontsize=8, color="#b3122d", transform=ax.get_xaxis_transform())
    ax.axvline(ref["median_last_safe"], color="#e3b505", lw=1.6); ax.text(ref["median_last_safe"] + .3, 1.012, f"typical 17th: {ref['median_last_safe']:.0f}", fontsize=8, color="#8a6d00", transform=ax.get_xaxis_transform())
    ax.axvline(C.SAFETY_MARK, color=INK, lw=1, ls="--"); ax.text(C.SAFETY_MARK + .3, 1.012, "40", fontsize=8, transform=ax.get_xaxis_transform())
    for yi, r in zip(y, f.itertuples()):
        lo, hi = sorted([r.proj_final_season_pace, r.proj_final_form])
        ax.plot([lo, hi], [yi, yi], color="#9aa3b2", lw=3, zorder=2)
        ax.scatter([r.proj_final_season_pace], [yi], s=70, color="#2a6fdb", zorder=3, label="Season-average pace" if yi == 0 else None)
        ax.scatter([r.proj_final_form], [yi], s=70, color="#b3122d", zorder=3, label=f"Last-{C.FORM_WINDOW}-games pace" if yi == 0 else None)
        ax.scatter([r.points], [yi], s=45, facecolors="none", edgecolors=INK, zorder=4, label="Points now" if yi == 0 else None)
    ax.set_yticks(y); ax.set_yticklabels(f.team); ax.invert_yaxis(); ax.set_xlim(0, 50); ax.set_xlabel("Projected final points")
    ax.legend(fontsize=8.5, loc="lower right", frameon=False)
    _frame(fig, ax, "Where current form leads", "Straight-line projections: they ignore fixtures and opposition strength", footer)
    fig.savefig(out, dpi=170); plt.close(fig)
