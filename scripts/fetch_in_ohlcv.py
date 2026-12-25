"""Fetch 2Y daily OHLCV via yfinance for the top Indian Stage 2 / 52WH / ATH shortlist,
lock in the best 100 stocks with verified OHLCV data, compute 9/21/50 EMA & 20D Avg Vol,
and algorithmically pinpoint each stock's Stage 2 Move Start / Ignition Bar (T0).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

COMP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = COMP_DIR / "data"
OHLCV_DIR = DATA_DIR / "in_ohlcv"
OHLCV_DIR.mkdir(parents=True, exist_ok=True)


def fetch_stock_df(ticker: str, bse_code: str | None) -> tuple[pd.DataFrame | None, str, str]:
    """Try NSE (.NS) first, then BSE (.BO), then numeric BSE code (.BO)."""
    candidates = [f"{ticker}.NS", f"{ticker}.BO"]
    if bse_code:
        candidates.append(f"{bse_code}.BO")
    for sym in candidates:
        try:
            t = yf.Ticker(sym)
            df = t.history(period="2y", auto_adjust=True)
            if df is not None and not df.empty and len(df) >= 35:
                df = df.reset_index()
                if "Date" not in df.columns:
                    continue
                df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
                df = df[["Date", "Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Open", "High", "Low", "Close"])
                df = df.sort_values("Date").reset_index(drop=True)
                # Ensure recent data exists (late 2026) and non-zero volume
                if len(df) >= 35 and df["Date"].iloc[-1] >= pd.Timestamp("2026-12-01") and df["Volume"].tail(20).sum() > 0:
                    name = ""
                    sector = ""
                    industry = ""
                    try:
                        info = t.fast_info
                        _ = info.last_price
                    except Exception:
                        pass
                    try:
                        full_info = t.info or {}
                        name = full_info.get("longName") or full_info.get("shortName") or ticker
                        sector = full_info.get("sector") or ""
                        industry = full_info.get("industry") or ""
                    except Exception:
                        name = ticker
                    return df, sym, json.dumps({"name": name, "sector": sector, "industry": industry})
        except Exception:
            continue
    return None, "", "{}"


def pinpoint_move_start(df: pd.DataFrame) -> int:
    """Identify the primary Stage 2 move start / ignition bar (T0) within the last ~11 months.

    Criteria:
    - Looks for the highest-conviction volume-backed expansion / base breakout bar
      that initiated a sustained Stage 2 advance (holding above T0 low/close with minimal
      subsequent drawdown and strong follow-through to current price).
    """
    n = len(df)
    closes = df["Close"].values
    opens = df["Open"].values
    highs = df["High"].values
    lows = df["Low"].values
    vols = df["Volume"].values
    ema21 = df["EMA21"].values
    ema50 = df["EMA50"].values
    vol20 = df["Vol20"].values

    # Search window: from max(25, n-220) to n-4 (at least 3 bars after T0 if possible; fallback n-1)
    start_i = max(25, n - 210)
    end_i = max(start_i + 1, n - 4)

    best_idx = -1
    best_score = -1e9
    curr_close = closes[-1]

    for i in range(start_i, end_i):
        prev_c = closes[i - 1]
        if prev_c <= 0 or np.isnan(ema50[i]):
            continue
        day_chg = (closes[i] / prev_c - 1.0) * 100.0
        gap_pct = (opens[i] / prev_c - 1.0) * 100.0
        v20 = vol20[i] if (not np.isnan(vol20[i]) and vol20[i] > 0) else np.nanmean(vols[max(0, i - 20):i])
        rvol = (vols[i] / v20) if v20 and v20 > 0 else 1.0

        # Must be an upward expansion day with meaningful institutional participation
        if day_chg < 2.5:
            continue
        bar_rng = max(highs[i] - lows[i], 1e-6)
        clv = (closes[i] - lows[i]) / bar_rng  # Close Location Value (0..1)
        if clv < 0.45:
            continue
        # Must close above 21 EMA and near/above 50 EMA
        if closes[i] < ema21[i] * 0.99 or closes[i] < ema50[i] * 0.97:
            continue

        # Check forward move from T0 to current / peak
        fwd_highs = highs[i + 1:]
        fwd_closes = closes[i + 1:]
        if len(fwd_closes) == 0:
            continue
        fwd_peak = float(np.max(fwd_highs))
        fwd_peak_pct = (fwd_peak / closes[i] - 1.0) * 100.0
        run_to_now_pct = (curr_close / closes[i] - 1.0) * 100.0
        min_after = float(np.min(fwd_closes))
        max_dd_after = (min_after / closes[i] - 1.0) * 100.0

        # Skip bars where stock later crashed far below T0 (not the true move start)
        if max_dd_after < -22.0 or run_to_now_pct < 5.0:
            continue

        # Breakout / Stage 2 launch context
        prev_20_hi = float(np.max(highs[max(0, i - 20):i]))
        prev_50_hi = float(np.max(highs[max(0, i - 50):i]))
        broke_50 = closes[i] >= prev_50_hi * 0.985
        broke_20 = closes[i] >= prev_20_hi * 0.985

        # Tight base / near 50 EMA launch bonus (classic Stage 2 ignition vs extended chase)
        dist_from_ema50_prev = abs(prev_c / ema50[i - 1] - 1.0) * 100.0 if ema50[i - 1] > 0 else 50.0
        near_base = dist_from_ema50_prev <= 12.0
        crossed_ema50 = prev_c <= ema50[i - 1] * 1.02 and closes[i] > ema50[i]

        # Pre-4W flatness bonus (launching out of consolidation rather than already parabolic)
        pre_idx = max(0, i - 20)
        pre_4w = (prev_c / closes[pre_idx] - 1.0) * 100.0 if closes[pre_idx] > 0 else 0.0
        base_tight_bonus = 10.0 if -12.0 <= pre_4w <= 15.0 else (-5.0 if pre_4w > 35.0 else 0.0)

        # +4W post-T0 follow-through
        w4_end = min(n, i + 21)
        w4_peak = float(np.max(highs[i:w4_end]))
        w4_peak_pct = (w4_peak / prev_c - 1.0) * 100.0

        score = (
            min(day_chg, 20.0) * 1.8
            + min(rvol, 12.0) * 2.4
            + max(0.0, min(gap_pct, 12.0)) * 0.8
            + (12.0 if broke_50 else (6.0 if broke_20 else 0.0))
            + (10.0 if crossed_ema50 else (7.0 if near_base else 0.0))
            + base_tight_bonus
            + min(w4_peak_pct, 100.0) * 0.35
            + min(run_to_now_pct, 150.0) * 0.22
            + (8.0 if max_dd_after >= -6.0 else (2.0 if max_dd_after >= -12.0 else -10.0))
        )

        # Slight preference for moves starting in the last 6 months (mid-to-late 2026) when comparable
        bars_ago = n - 1 - i
        if 15 <= bars_ago <= 140:
            score += 6.0
        elif bars_ago < 15:
            score += 1.0

        if score > best_score:
            best_score = score
            best_idx = i

    if best_idx < 0:
        # Fallback: biggest volume-weighted up day in last 120 sessions
        sub = df.iloc[max(20, n - 120):max(21, n - 2)]
        chg = sub["Close"].pct_change().fillna(0)
        rv = (sub["Volume"] / sub["Vol20"].replace(0, np.nan)).fillna(1.0).clip(0, 10)
        best_idx = int((chg * np.sqrt(rv)).idxmax())

    return best_idx


def process_stock(rank: int, rec: dict[str, Any]) -> dict[str, Any] | None:
    ticker = rec["ticker"]
    df, yf_sym, meta_s = fetch_stock_df(ticker, rec.get("bse_code"))
    if df is None:
        return None
    meta = json.loads(meta_s)

    # Compute indicators on full 2Y history
    df["EMA9"] = df["Close"].ewm(span=9, adjust=False).mean()
    df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()
    df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()
    df["Vol20"] = df["Volume"].rolling(20, min_periods=5).mean().shift(1)

    t0_idx = pinpoint_move_start(df)
    t0_row = df.iloc[t0_idx]
    prev_row = df.iloc[max(0, t0_idx - 1)]
    prev_close = float(prev_row["Close"])

    # Window: 20 trading days before T0 to 20 trading days after T0 (or end of data if more recent)
    w_start = max(0, t0_idx - 20)
    w_end = min(len(df) - 1, t0_idx + 20)
    win_df = df.iloc[w_start:w_end + 1].copy()

    actual_date = t0_row["Date"].strftime("%Y-%m-%d")
    win_csv_rel = f"data/in_ohlcv/{rank:03d}_{ticker}_{actual_date}.csv"
    win_df.to_csv(COMP_DIR / win_csv_rel, index=False)

    t0_open = float(t0_row["Open"])
    t0_high = float(t0_row["High"])
    t0_low = float(t0_row["Low"])
    t0_close = float(t0_row["Close"])
    t0_vol = float(t0_row["Volume"])
    vol20_val = float(t0_row["Vol20"]) if pd.notna(t0_row["Vol20"]) and t0_row["Vol20"] > 0 else float(df["Volume"].iloc[max(0, t0_idx - 20):t0_idx].mean() or 1.0)

    gap_pct = round((t0_open / prev_close - 1.0) * 100.0, 2) if prev_close > 0 else 0.0
    day0_chg_pct = round((t0_close / prev_close - 1.0) * 100.0, 2) if prev_close > 0 else 0.0
    rvol = round(t0_vol / vol20_val, 2) if vol20_val > 0 else 1.0

    pre_base_close = float(win_df.iloc[0]["Close"])
    pre_4w_ret = round((prev_close / pre_base_close - 1.0) * 100.0, 2) if pre_base_close > 0 else 0.0

    post_df = df.iloc[t0_idx:w_end + 1]
    pk_idx_global = int(post_df["High"].idxmax())
    pk_high = float(df.loc[pk_idx_global, "High"])
    pk_date = df.loc[pk_idx_global, "Date"].strftime("%Y-%m-%d")
    end_close = float(win_df.iloc[-1]["Close"])

    post_4w_peak_vs_prev = round((pk_high / prev_close - 1.0) * 100.0, 2)
    post_4w_peak_vs_t0 = round((pk_high / t0_close - 1.0) * 100.0, 2)
    post_4w_close_vs_prev = round((end_close / prev_close - 1.0) * 100.0, 2)
    post_4w_close_vs_t0 = round((end_close / t0_close - 1.0) * 100.0, 2)

    after_t0_df = df.iloc[min(len(df) - 1, t0_idx + 1):w_end + 1]
    min_low_post = float(after_t0_df["Low"].min()) if not after_t0_df.empty else t0_low
    max_dd_from_t0 = round((min_low_post / t0_close - 1.0) * 100.0, 2)

    curr_close = float(df.iloc[-1]["Close"])
    curr_date = df.iloc[-1]["Date"].strftime("%Y-%m-%d")
    move_to_now_pct = round((curr_close / prev_close - 1.0) * 100.0, 2)

    # Determine primary scan category badge
    scans = rec.get("scans", [])
    if "New all-time high" in scans:
        cat_type = "New ATH"
    elif "New 52-week high today" in scans:
        cat_type = "New 52W High"
    else:
        cat_type = "Stage 2 Leader"

    return {
        "id": rank,
        "market": "IN",
        "ticker": ticker,
        "yf_symbol": yf_sym,
        "company_name": meta.get("name") or ticker,
        "sector": meta.get("sector") or "",
        "industry": meta.get("industry") or "",
        "date": actual_date,
        "actual_trigger_date": actual_date,
        "catalyst_type": cat_type,
        "sub_type": "Stage 2 Ignition",
        "scans": scans,
        "mcap_cr": rec.get("mcap_cr"),
        "stage": rec.get("stage", "S2"),
        "rs": rec.get("rs"),
        "ret_1y": rec.get("ret_1y"),
        "sales_growth": rec.get("sales_g", "—"),
        "profit_growth": rec.get("profit_g", "—"),
        "composite_score": rec.get("composite_score"),
        "most_scans_count": rec.get("most_scans_count", 0),
        "thewrap_url": rec.get("thewrap_url", ""),
        "has_ohlcv": True,
        "window_csv": win_csv_rel,
        "chart_file": f"charts/in/{rank:03d}_{ticker}_{actual_date}_v1.png",
        "window_start": win_df.iloc[0]["Date"].strftime("%Y-%m-%d"),
        "window_end": win_df.iloc[-1]["Date"].strftime("%Y-%m-%d"),
        "t0_open": round(t0_open, 2),
        "t0_high": round(t0_high, 2),
        "t0_low": round(t0_low, 2),
        "t0_close": round(t0_close, 2),
        "t0_volume": int(t0_vol),
        "ema9_t0": round(float(t0_row["EMA9"]), 2),
        "ema21_t0": round(float(t0_row["EMA21"]), 2),
        "ema50_t0": round(float(t0_row["EMA50"]), 2),
        "gap_pct": gap_pct,
        "day0_chg_pct": day0_chg_pct,
        "rvol": rvol,
        "pre_4w_return_pct": pre_4w_ret,
        "post_4w_peak_date": pk_date,
        "post_4w_peak_vs_prev_pct": post_4w_peak_vs_prev,
        "post_4w_peak_vs_t0_pct": post_4w_peak_vs_t0,
        "post_4w_close_vs_prev_pct": post_4w_close_vs_prev,
        "post_4w_close_vs_t0_pct": post_4w_close_vs_t0,
        "max_dd_from_t0_pct": max_dd_from_t0,
        "current_price": round(curr_close, 2),
        "current_date": curr_date,
        "move_to_now_pct": move_to_now_pct,
        "trigger_headline": "",
        "trigger_summary": "",
        "trigger_source": "TheWrap",
        "trigger_url": rec.get("thewrap_url", ""),
        "related_articles": [],
    }


def main() -> None:
    shortlist = json.loads((DATA_DIR / "in_shortlist_125.json").read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    skipped: list[str] = []

    for rec in shortlist:
        if len(results) >= 100:
            break
        rank = len(results) + 1
        item = process_stock(rank, rec)
        if item is None:
            skipped.append(rec["ticker"])
            print(f"  [SKIP] {rec['ticker']} (no clean yfinance OHLCV)")
            continue
        results.append(item)
        if rank % 10 == 0 or rank <= 5:
            print(
                f"  [{rank:3d}/100] {item['ticker']:12s} ({item['yf_symbol']}) | "
                f"T0={item['actual_trigger_date']} Day0={item['day0_chg_pct']:+.1f}% "
                f"RVOL={item['rvol']:.1f}x +4Wpk={item['post_4w_peak_vs_prev_pct']:+.1f}% Now={item['move_to_now_pct']:+.1f}%"
            )

    (DATA_DIR / "in_ohlcv_100.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nDONE: {len(results)} Indian stocks processed with verified OHLCV. Skipped: {len(skipped)} ({skipped})")


if __name__ == "__main__":
    main()
