"""Generate +/- 4-week daily OHLCV candlestick + Volume + 9/21/50 EMA charts for the Top 100 Indian leaders.

Strictly follows GEMINI.md visualization standards:
- Zero floating ax.annotate() text boxes on the chart canvas.
- Clean scatter markers with white outlines on the Move Start Trigger Bar (T0) and +4W peak.
- All key metrics (Trigger Date, Close, Day-0 %, Gap %, RVOL, +4W Peak, +4W Close, Run to Now) in the legend.
- Unobstructed candlesticks, EMAs, and gridlines.
- Versioned filenames (*_v1.png) under charts/in/.
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

COMP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = COMP_DIR / "data"
CHARTS_DIR = COMP_DIR / "charts" / "in"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)


def fmt_pct(val: float | None) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "N/A"
    return f"{val:+.1f}%"


def fmt_vol(v: float) -> str:
    if v >= 1e7:
        return f"{v / 1e7:.2f}Cr"
    if v >= 1e5:
        return f"{v / 1e5:.1f}L"
    if v >= 1e3:
        return f"{v / 1e3:.1f}K"
    return f"{int(v)}"


def fmt_inr(p: float) -> str:
    if p >= 1000:
        return f"Rs.{p:,.0f}"
    if p >= 10:
        return f"Rs.{p:,.2f}"
    return f"Rs.{p:.2f}"


def render_single_chart(ev: dict[str, Any]) -> tuple[int, str, bool]:
    ev_id = ev["id"]
    ticker = ev["ticker"]
    ev_date = ev["actual_trigger_date"]
    out_name = f"{ev_id:03d}_{ticker}_{ev_date}_v1.png"
    out_path = CHARTS_DIR / out_name

    if not ev.get("has_ohlcv") or not ev.get("window_csv"):
        return ev_id, out_name, False

    win_path = COMP_DIR / ev["window_csv"]
    if not win_path.exists():
        return ev_id, out_name, False

    df = pd.read_csv(win_path, parse_dates=["Date"]).sort_values("Date").reset_index(drop=True)
    if df.empty:
        return ev_id, out_name, False

    date_strs = df["Date"].dt.strftime("%Y-%m-%d").tolist()
    if ev_date not in date_strs:
        return ev_id, out_name, False
    t0_idx = date_strs.index(ev_date)

    x = np.arange(len(df))
    opens = df["Open"].values
    highs = df["High"].values
    lows = df["Low"].values
    closes = df["Close"].values
    vols = df["Volume"].values
    ema9 = df["EMA9"].values
    ema21 = df["EMA21"].values
    ema50 = df["EMA50"].values
    vol20 = df["Vol20"].values if "Vol20" in df.columns else np.full(len(df), np.nan)

    # Dark institutional theme matching US compendium
    bg_color = "#0d1117"
    panel_color = "#11161f"
    grid_color = "#212936"
    text_color = "#e6edf3"
    muted_color = "#8b949e"
    up_color = "#22c55e"
    down_color = "#ef4444"
    trigger_gold = "#facc15"
    peak_cyan = "#38bdf8"

    fig, (ax_p, ax_v) = plt.subplots(
        2,
        1,
        figsize=(12.5, 7.2),
        dpi=140,
        gridspec_kw={"height_ratios": [3.2, 1.05], "hspace": 0.06},
        sharex=True,
    )
    fig.patch.set_facecolor(bg_color)
    for ax in (ax_p, ax_v):
        ax.set_facecolor(panel_color)
        ax.grid(True, color=grid_color, linestyle="-", linewidth=0.6, alpha=0.85, zorder=0)
        for spine in ax.spines.values():
            spine.set_color("#30363d")
            spine.set_linewidth(0.8)
        ax.tick_params(colors=muted_color, labelsize=8.5)

    # Highlight Trigger Bar (Move Start T0)
    for ax in (ax_p, ax_v):
        ax.axvspan(t0_idx - 0.45, t0_idx + 0.45, color=trigger_gold, alpha=0.11, zorder=1)
        ax.axvline(t0_idx, color=trigger_gold, linestyle="--", linewidth=1.35, alpha=0.9, zorder=2)

    # Candlesticks
    bar_w = 0.62
    for i in range(len(df)):
        is_up = closes[i] >= opens[i]
        c = up_color if is_up else down_color
        edge_c = trigger_gold if i == t0_idx else c
        lw = 1.6 if i == t0_idx else 1.0
        ax_p.plot([x[i], x[i]], [lows[i], highs[i]], color=edge_c, linewidth=1.3 if i == t0_idx else 1.0, zorder=3)
        body_low = min(opens[i], closes[i])
        body_h = max(abs(closes[i] - opens[i]), (highs[i] - lows[i]) * 0.02, 1e-6)
        rect = Rectangle((x[i] - bar_w / 2, body_low), bar_w, body_h, facecolor=c, edgecolor=edge_c, linewidth=lw, zorder=4)
        ax_p.add_patch(rect)

    # EMAs
    ax_p.plot(x, ema9, color="#38bdf8", linewidth=1.45, alpha=0.95, zorder=5, label=f"9 EMA ({fmt_inr(ema9[t0_idx])} @ T0)")
    ax_p.plot(x, ema21, color="#f59e0b", linewidth=1.55, alpha=0.95, zorder=5, label=f"21 EMA ({fmt_inr(ema21[t0_idx])} @ T0)")
    ax_p.plot(x, ema50, color="#c084fc", linewidth=1.65, alpha=0.95, zorder=5, label=f"50 EMA ({fmt_inr(ema50[t0_idx])} @ T0)")

    p_min = float(np.nanmin([lows.min(), np.nanmin(ema9), np.nanmin(ema21), np.nanmin(ema50)]))
    p_max = float(np.nanmax([highs.max(), np.nanmax(ema9), np.nanmax(ema21), np.nanmax(ema50)]))
    p_rng = max(p_max - p_min, p_max * 0.05, 1e-4)

    rvol_str = f"{ev['rvol']:.1f}x" if ev.get("rvol") is not None else "N/A"
    t0_label = (
        f"Move Start T0 ({ev_date}): Close {fmt_inr(closes[t0_idx])} | "
        f"Day0 {fmt_pct(ev.get('day0_chg_pct'))} | Gap {fmt_pct(ev.get('gap_pct'))} | RVOL {rvol_str}"
    )
    ax_p.scatter([t0_idx], [closes[t0_idx]], s=95, color=trigger_gold, edgecolors="#ffffff", linewidths=1.5, zorder=8, label=t0_label)
    ax_p.scatter([t0_idx], [lows[t0_idx] - p_rng * 0.045], marker="^", s=85, color=trigger_gold, edgecolors="#ffffff", linewidths=1.0, zorder=8)

    peak_date = ev.get("post_4w_peak_date")
    if peak_date in date_strs:
        pk_idx = date_strs.index(peak_date)
        pk_label = (
            f"+4W Peak ({peak_date}): {fmt_inr(highs[pk_idx])} "
            f"({fmt_pct(ev.get('post_4w_peak_vs_prev_pct'))} vs Prev) | "
            f"Since T0 to Now: {fmt_pct(ev.get('move_to_now_pct'))}"
        )
        ax_p.scatter([pk_idx], [highs[pk_idx]], s=80, color=peak_cyan, edgecolors="#ffffff", linewidths=1.4, zorder=8, label=pk_label)

    ax_p.set_ylim(p_min - p_rng * 0.12, p_max + p_rng * 0.17)
    ax_p.set_ylabel("Price (INR)", color=text_color, fontsize=9.5, fontweight="bold")

    leg = ax_p.legend(
        loc="upper left",
        frameon=True,
        facecolor="#0d1117",
        edgecolor="#30363d",
        framealpha=0.88,
        fontsize=7.8,
        labelcolor=text_color,
        ncol=1,
    )
    leg.set_zorder(10)

    # Volume panel
    vol_colors = [trigger_gold if i == t0_idx else (up_color if closes[i] >= opens[i] else down_color) for i in range(len(df))]
    vol_alphas = [0.95 if i == t0_idx else 0.72 for i in range(len(df))]
    for i in range(len(df)):
        ax_v.bar(x[i], vols[i], width=0.68, color=vol_colors[i], alpha=vol_alphas[i], zorder=3)

    if not np.all(np.isnan(vol20)):
        ax_v.plot(x, vol20, color="#94a3b8", linestyle="--", linewidth=1.15, zorder=4, label=f"20D Avg Vol | T0 Vol: {fmt_vol(vols[t0_idx])}")
        vleg = ax_v.legend(loc="upper left", frameon=True, facecolor="#0d1117", edgecolor="#30363d", framealpha=0.85, fontsize=7.5, labelcolor=text_color)
        vleg.set_zorder(10)

    ax_v.set_ylabel("Volume", color=text_color, fontsize=9.0, fontweight="bold")
    ax_v.yaxis.set_major_formatter(plt.FuncFormatter(lambda val, _: fmt_vol(val)))

    # X-axis ticks ensuring T0 is starred and unobstructed
    step = max(1, len(df) // 8)
    tick_positions = sorted(set(list(range(0, len(df), step)) + [t0_idx, len(df) - 1]))
    filtered_ticks = []
    for tp in tick_positions:
        if tp != t0_idx and abs(tp - t0_idx) <= 1:
            continue
        if filtered_ticks and tp - filtered_ticks[-1] <= 1 and tp != t0_idx:
            continue
        filtered_ticks.append(tp)
    if t0_idx not in filtered_ticks:
        filtered_ticks.append(t0_idx)
        filtered_ticks.sort()

    tick_labels = [
        f"* {df['Date'].iloc[i].strftime('%Y-%m-%d')}" if i == t0_idx else df["Date"].iloc[i].strftime("%b %d")
        for i in filtered_ticks
    ]
    ax_v.set_xticks(filtered_ticks)
    ax_v.set_xticklabels(tick_labels, fontsize=8.3, color=muted_color)
    for lbl in ax_v.get_xticklabels():
        if lbl.get_text().startswith("*"):
            lbl.set_color(trigger_gold)
            lbl.set_fontweight("bold")

    ax_p.set_xlim(-0.8, len(df) - 0.2)

    cname = ev.get("company_name") or ticker
    scans_str = " + ".join(ev.get("scans", []))
    rs_str = f"RS {int(ev['rs'])}" if ev.get("rs") is not None else ""
    mcap_str = f"Mcap Rs.{int(ev['mcap_cr']):,}Cr" if ev.get("mcap_cr") else ""
    title_main = f"#{ev_id:03d}  {ticker} ({cname})  —  {ev['catalyst_type']} | {rs_str} | {mcap_str}"
    title_sub = f"Window ({ev['window_start']} to {ev['window_end']})  |  Move Start T0: {ev_date}  |  Scans: {scans_str}"
    fig.suptitle(title_main, color=text_color, fontsize=11.6, fontweight="bold", y=0.975)
    ax_p.set_title(title_sub, color=muted_color, fontsize=8.5, pad=6)

    plt.subplots_adjust(left=0.075, right=0.975, top=0.905, bottom=0.075)
    fig.savefig(out_path, facecolor=bg_color, dpi=140)
    plt.close(fig)
    return ev_id, out_name, True


def main() -> None:
    src = DATA_DIR / "in_events.json"
    if not src.exists():
        src = DATA_DIR / "in_ohlcv_100.json"
    events = json.loads(src.read_text(encoding="utf-8"))
    print(f"Generating IN charts for {len(events)} Indian leaders...")
    ok = 0
    failed = []
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(render_single_chart, ev): ev["id"] for ev in events}
        for fut in as_completed(futs):
            ev_id, fname, success = fut.result()
            if success:
                ok += 1
            else:
                failed.append((ev_id, fname))
    print(f"DONE: {ok}/{len(events)} charts rendered. Failed: {failed}")


if __name__ == "__main__":
    main()
