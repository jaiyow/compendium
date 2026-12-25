"""Parse all TheWrap batch event outputs (Quarterly Results, Order Wins, Capacity Expansions,
M&A/JVs/Spin-offs, Company Timelines), match catalysts around each of the 100 Indian leaders'
pinpointed Move Start date (T0), and build:
- data/in_events.json
- data/compendium_data.js (bundles both US_EVENTS and IN_EVENTS for zero-CORS file:// & GitHub Pages loading)
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

COMP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = COMP_DIR / "data"
STEPS_DIR = Path(r"C:\Users\user\.gemini\antigravity\brain\dd51ef27-615c-4f6f-a560-af3158fba6af\.system_generated\steps")

RESULT_STEPS = [105, 106, 107, 125]
FILING_STEPS = [110, 111, 112, 113, 114, 115, 116, 117, 121, 122, 123, 124, 138, 139, 140, 141]


def parse_dt(s: str) -> datetime | None:
    s = (s or "").strip()
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d")
    except Exception:
        return None


def norm_name(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"\b(limited|ltd|private|pvt|india|the|inc|corp|corporation|company|co|industries|enterprises)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def parse_filings_file(path: Path, events_by_ticker: dict[str, list[dict[str, Any]]]) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("|") or line.startswith("| Date") or line.startswith("| ---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 6:
            continue
        dt_s, comp, industry, cat, val, headline = parts[:6]
        summary = parts[6] if len(parts) > 6 else ""
        if summary in ("—", "-"):
            summary = ""
        m = re.search(r"\(([A-Z0-9&-]+)\)\s*$", comp)
        if not m:
            continue
        ticker = m.group(1).strip()
        if not parse_dt(dt_s):
            continue
        val_txt = f" (Value: ₹{val} Cr)" if val and val not in ("—", "-") and "USD" not in val else (f" ({val})" if val and "USD" in val else "")
        events_by_ticker.setdefault(ticker, []).append({
            "date": dt_s[:10],
            "kind": cat,
            "industry": industry,
            "headline": headline + (val_txt if val_txt and val not in headline else ""),
            "summary": summary or headline,
            "source": f"TheWrap · {cat}",
            "priority": 3 if "Order" in cat or "Capacity" in cat or "Acquisition" in cat or "Joint" in cat or "Open Offer" in cat or "Spin" in cat else 2,
        })


def parse_results_file(path: Path, stocks: list[dict[str, Any]], events_by_ticker: dict[str, list[dict[str, Any]]]) -> None:
    if not path.exists():
        return
    # Build company name -> ticker lookup
    name_map: dict[str, str] = {}
    for s in stocks:
        name_map[norm_name(s.get("company_name", ""))] = s["ticker"]
        name_map[s["ticker"].lower()] = s["ticker"]

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("|") or line.startswith("| Company") or line.startswith("| ---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 13:
            continue
        comp_raw, figs, quarter, sector, res_day, sales, sales_g, op_g, pat, pat_g, eps_g, opm, npm = parts[:13]
        if not parse_dt(res_day):
            continue
        comp_clean = re.sub(r"\s*\(half year\)\s*", "", comp_raw, flags=re.I).strip()
        nk = norm_name(comp_clean)
        ticker = name_map.get(nk)
        if not ticker:
            # Fuzzy prefix / token match
            best_t = None
            best_ov = 0
            c_toks = set(nk.split())
            for s in stocks:
                s_toks = set(norm_name(s.get("company_name", "")).split())
                if not s_toks:
                    continue
                ov = len(c_toks & s_toks) / max(len(c_toks | s_toks), 1)
                if ov > best_ov:
                    best_ov = ov
                    best_t = s["ticker"]
            if best_ov >= 0.45:
                ticker = best_t
        if not ticker:
            continue

        hl = f"{quarter} Results: Sales ₹{sales} Cr ({sales_g} YoY), PAT ₹{pat} Cr ({pat_g} YoY)"
        summ = (
            f"{comp_clean} reported {quarter} ({figs.lower()}) results on {res_day}: "
            f"Revenue ₹{sales} Cr ({sales_g} YoY), Operating Profit {op_g} YoY (OPM {opm}), "
            f"PAT ₹{pat} Cr ({pat_g} YoY, EPS {eps_g} YoY)."
        )
        events_by_ticker.setdefault(ticker, []).append({
            "date": res_day[:10],
            "kind": "Quarterly Results",
            "industry": sector,
            "headline": hl,
            "summary": summ,
            "source": f"TheWrap · {quarter} Results",
            "priority": 4,
        })


def parse_timeline_file(path: Path, events_by_ticker: dict[str, list[dict[str, Any]]]) -> None:
    if not path.exists():
        return
    txt = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Matched:.*?\(([A-Z0-9&-]+)\)", txt)
    if not m:
        return
    ticker = m.group(1)
    for line in txt.splitlines():
        if not line.startswith("|") or line.startswith("| Date") or line.startswith("| ---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 5:
            continue
        dt_s, ev_type, summ = parts[0], parts[1], parts[2]
        if not parse_dt(dt_s):
            continue
        # Skip boilerplate conference/transcript notices unless nothing else
        low = (ev_type + " " + summ).lower()
        prio = 1
        if any(k in low for k in ("quarterly results", "earnings call", "order", "acquisition", "capacity", "expansion", "joint venture", "credit rating", "usfda", "approval", "guidance", "record")):
            prio = 3
        if "investor meetings" in low or "recording" in low or "transcript" in low or "invite" in low or "notice" in low:
            prio = 0
        hl = summ.split(" — ")[0][:140] if " — " in summ else f"{ev_type}: {summ[:120]}"
        events_by_ticker.setdefault(ticker, []).append({
            "date": dt_s[:10],
            "kind": ev_type,
            "industry": "",
            "headline": hl,
            "summary": summ,
            "source": f"TheWrap · {ev_type}",
            "priority": prio,
        })


def map_sub_type(kind: str) -> str:
    k = (kind or "").lower()
    if "result" in k or "earnings" in k:
        return "Earnings Catalyst"
    if "order" in k:
        return "Order Win"
    if "capacity" in k or "venture" in k or "capex" in k:
        return "Capex / Expansion"
    if any(w in k for w in ("acquis", "joint", "merger", "spin", "open offer", "takeover", "divest")):
        return "M&A / JV / Strategic"
    if any(w in k for w in ("rating", "usfda", "regulat", "approval")):
        return "Regulatory / Rating"
    if "dividend" in k or "split" in k or "bonus" in k or "buyback" in k:
        return "Corporate Action"
    return "Stage 2 Breakout"


def main() -> None:
    stocks = json.loads((DATA_DIR / "in_ohlcv_100.json").read_text(encoding="utf-8"))
    events_by_ticker: dict[str, list[dict[str, Any]]] = {}

    for step in RESULT_STEPS:
        parse_results_file(STEPS_DIR / str(step) / "output.txt", stocks, events_by_ticker)
    for step in FILING_STEPS:
        parse_filings_file(STEPS_DIR / str(step) / "output.txt", events_by_ticker)

    # Also load any extra timeline files saved under data/in_timelines/
    tl_dir = DATA_DIR / "in_timelines"
    if tl_dir.exists():
        for p in tl_dir.glob("*.txt"):
            parse_timeline_file(p, events_by_ticker)
    # Auto-discover every saved Company Timeline output in STEPS_DIR
    if STEPS_DIR.exists():
        for out_file in STEPS_DIR.glob("*/output.txt"):
            try:
                head = out_file.read_text(encoding="utf-8", errors="replace")[:500]
                if "## Company Timeline (" in head:
                    parse_timeline_file(out_file, events_by_ticker)
            except Exception:
                pass

    near_14 = 0
    near_30 = 0
    needs_timeline: list[tuple[int, str, str]] = []

    out_stocks: list[dict[str, Any]] = []
    for s in stocks:
        item = dict(s)
        ticker = item["ticker"]
        t0_dt = parse_dt(item["actual_trigger_date"])
        item["key"] = f"IN:{item['id']:03d}:{ticker}:{item['actual_trigger_date']}"

        raw_evs = events_by_ticker.get(ticker, [])
        # Deduplicate by (date, headline[:40])
        seen = set()
        uniq_evs = []
        for ev in raw_evs:
            sig = (ev["date"], ev["headline"][:40].lower())
            if sig in seen:
                continue
            seen.add(sig)
            ed = parse_dt(ev["date"])
            if ed and t0_dt:
                ev["days_from_t0"] = (ed - t0_dt).days
                ev["abs_days"] = abs((ed - t0_dt).days)
            else:
                ev["days_from_t0"] = 999
                ev["abs_days"] = 999
            uniq_evs.append(ev)

        # Prefer informative events (priority > 0) closest to T0
        # Slight preference for events on or just before T0 (-7 to +5 days)
        def rank_ev(ev: dict[str, Any]) -> tuple:
            d = ev["days_from_t0"]
            ad = ev["abs_days"]
            in_tight = 0 if (-10 <= d <= 7) else (1 if ad <= 18 else (2 if ad <= 35 else 3))
            return (in_tight, -ev.get("priority", 1), ad)

        uniq_evs.sort(key=rank_ev)
        substantive = [ev for ev in uniq_evs if ev.get("priority", 1) > 0] or uniq_evs

        if substantive and substantive[0]["abs_days"] <= 16:
            near_14 += 1
            top = substantive[0]
            item["sub_type"] = map_sub_type(top["kind"])
            delta_lbl = "on T0" if top["days_from_t0"] == 0 else (f"{abs(top['days_from_t0'])}d before T0" if top["days_from_t0"] < 0 else f"{top['days_from_t0']}d after T0")
            item["trigger_headline"] = f"[{top['date']} · {delta_lbl}] {top['headline']}"
            item["trigger_summary"] = top["summary"]
            item["trigger_source"] = top["source"]
        elif substantive and substantive[0]["abs_days"] <= 35:
            near_30 += 1
            top = substantive[0]
            item["sub_type"] = map_sub_type(top["kind"])
            delta_lbl = f"{abs(top['days_from_t0'])}d before T0" if top["days_from_t0"] < 0 else f"{top['days_from_t0']}d after T0"
            item["trigger_headline"] = f"[{top['date']} · {delta_lbl}] {top['headline']}"
            item["trigger_summary"] = top["summary"]
            item["trigger_source"] = top["source"]
            needs_timeline.append((item["id"], ticker, item["actual_trigger_date"]))
        else:
            needs_timeline.append((item["id"], ticker, item["actual_trigger_date"]))
            if substantive:
                top = substantive[0]
                item["sub_type"] = "Stage 2 Breakout"
                item["trigger_headline"] = (
                    f"Stage 2 Volume Ignition ({item['day0_chg_pct']:+.1f}% on {item['rvol']:.1f}x RVOL) — Nearest Filing: {top['date']}"
                )
                item["trigger_summary"] = (
                    f"Technical Stage 2 breakout on {item['actual_trigger_date']} ({item['day0_chg_pct']:+.1f}%, {item['rvol']:.1f}x RVOL). "
                    f"Nearest major corporate milestone: [{top['date']}] {top['summary']}"
                )
                item["trigger_source"] = "TheWrap"
            else:
                item["sub_type"] = "Stage 2 Breakout"
                item["trigger_headline"] = (
                    f"Stage 2 Institutional Breakout ({item['day0_chg_pct']:+.1f}% on {item['rvol']:.1f}x RVOL)"
                )
                item["trigger_summary"] = (
                    f"High-volume Stage 2 move start on {item['actual_trigger_date']} with {item['day0_chg_pct']:+.1f}% gain on {item['rvol']:.1f}x 20-day average volume; "
                    f"RS {int(item['rs'] or 0)}, 4Q Sales {item['sales_growth']}, 4Q Profit {item['profit_growth']}."
                )
                item["trigger_source"] = "TheWrap"

        # Fill industry if yfinance missed it
        if not item.get("sector") and substantive and substantive[0].get("industry"):
            item["sector"] = substantive[0]["industry"]

        # Related events (up to 6 closest/most important corporate milestones in 2026)
        rel = []
        for ev in substantive[:6]:
            rel.append({
                "date": ev["date"],
                "title": ev["headline"],
                "source": ev["source"],
                "url": item.get("thewrap_url", ""),
            })
        item["related_articles"] = rel
        out_stocks.append(item)

    (DATA_DIR / "in_events.json").write_text(json.dumps(out_stocks, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build combined JS bundle so file:// works with zero CORS errors!
    us_events = json.loads((DATA_DIR / "us_events.json").read_text(encoding="utf-8"))
    bundle = (
        "window.US_EVENTS = " + json.dumps(us_events, ensure_ascii=False) + ";\n"
        "window.IN_EVENTS = " + json.dumps(out_stocks, ensure_ascii=False) + ";\n"
    )
    (DATA_DIR / "compendium_data.js").write_text(bundle, encoding="utf-8")

    print(f"Built data/in_events.json ({len(out_stocks)} stocks) and data/compendium_data.js")
    print(f"Matched <=16d of T0: {near_14}/100 | 17-35d of T0: {near_30}/100 | Needs timeline check: {len(needs_timeline)}")
    if needs_timeline:
        print("Top candidates for company_timeline enrichment (first 40):")
        for rk, tk, dt in needs_timeline[:40]:
            print(f"  #{rk:03d} {tk:12s} T0={dt}")


if __name__ == "__main__":
    main()
