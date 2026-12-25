"""Parse TheWrap India scans (Stage 2 leaders, New 52-week high today, New all-time high)
and select the top 100 highest-conviction Indian Stage 2 leaders using a transparent
composite scoring rubric (scan confluence + RS + 1Y momentum + earnings/sales growth + liquidity).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

COMP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = COMP_DIR / "data"
STEPS_DIR = Path(r"C:\Users\user\.gemini\antigravity\brain\dd51ef27-615c-4f6f-a560-af3158fba6af\.system_generated\steps")

# Exact scan results from TheWrap as of 2026-12-24
NEW_52WH_ROWS = [
    ("DIVISLAB", 343224, "S2", 96, 99.0, "+21.6%", "+35.3%", "2026-12-24", "https://thewrap.in/india-data/company/DIVISLAB"),
    ("LAURUSLABS", 157555, "S2", 98, 168.8, "+23.0%", "+95.9%", "2026-12-22", "https://thewrap.in/india-data/company/LAURUSLABS"),
    ("AEGISLOG", 59899, "S2", 94, 117.2, "+19.7%", "+85.8%", "2026-12-23", "https://thewrap.in/india-data/company/AEGISLOG"),
    ("SAILIFE", 47801, "S2", 98, 149.9, "+15.5%", "+31.4%", "2026-12-23", "https://thewrap.in/india-data/company/SAILIFE"),
    ("STARHEALTH", 37657, "S2", 90, 41.1, "—", "—", "2026-12-24", "https://thewrap.in/india-data/company/STARHEALTH"),
    ("ACUTAAS", 37169, "S2", 96, 174.6, "+45.2%", "+96.1%", "2026-12-21", "https://thewrap.in/india-data/company/ACUTAAS"),
    ("BELRISE", 28496, "S2", 96, 70.5, "—", "—", "2026-12-23", "https://thewrap.in/india-data/company/BELRISE"),
    ("AETHER", 27671, "S2", 95, 149.1, "+30.1%", "+28.0%", "2026-12-24", "https://thewrap.in/india-data/company/AETHER"),
    ("COHANCE", 23000, "S4", 97, 12.1, "+13.7%", "-80.9%", "2026-12-22", "https://thewrap.in/india-data/company/COHANCE"),
    ("FINEORG", 22294, "S2", 98, 73.8, "+12.9%", "+18.8%", "2026-12-24", "https://thewrap.in/india-data/company/FINEORG"),
    ("ENGINERSIN", 18753, "S2", 93, 65.9, "+6.0%", "+67.0%", "2026-12-24", "https://thewrap.in/india-data/company/ENGINERSIN"),
    ("ASTRAMICRO", 17968, "S2", 91, 95.0, "+9.9%", "+34.0%", "2026-12-24", "https://thewrap.in/india-data/company/ASTRAMICRO"),
    ("SHAILY", 17792, "S2", 94, 65.8, "+18.4%", "+27.8%", "2026-12-23", "https://thewrap.in/india-data/company/SHAILY"),
    ("LUMAXTECH", 17686, "S2", 95, 67.1, "+32.8%", "+67.3%", "2026-12-23", "https://thewrap.in/india-data/company/LUMAXTECH"),
    ("KMEW", 9664, "S2", 94, 109.6, "+68.8%", "+179.0%", "2026-12-23", "https://thewrap.in/india-data/company/KMEW"),
    ("AJAXENGG", 8617, "S2", 97, 26.1, "-2.8%", "-4.5%", "2026-12-22", "https://thewrap.in/india-data/company/AJAXENGG"),
    ("HARSHA", 4641, "S2", 92, 35.1, "+22.3%", "+65.4%", "2026-12-22", "https://thewrap.in/india-data/company/HARSHA"),
    ("TCPLPACK", 4401, "S2", 92, 59.2, "+10.8%", "+4.2%", "2026-12-23", "https://thewrap.in/india-data/company/TCPLPACK"),
    ("GRANDOAK", 3732, "S2", 100, 68.7, "+343416.0%", "-95.1%", "2026-12-18", "https://thewrap.in/india-data/company/GRANDOAK"),
    ("HIIL", 3449, "S2", 100, 974.5, "+71.8%", "turned to profit", "—", "https://thewrap.in/india-data/company/539984"),
    ("SOBME", 2589, "S2", 100, 183.0, "+5.3%", "-1.9%", "2026-12-18", "https://thewrap.in/india-data/company/512014"),
    ("GALAPREC", 1807, "S2", 96, 77.8, "+30.2%", "+30.1%", "2026-12-24", "https://thewrap.in/india-data/company/GALAPREC"),
    ("AUDROC", 1431, "S2", 100, None, "—", "turned to profit", "—", "https://thewrap.in/india-data/company/530889"),
    ("SANCODE", 1273, "S2", 100, 1045.6, "+4.2%", "-56.9%", "2026-12-17", "https://thewrap.in/india-data/company/543897"),
    ("GLOBAL", 933, "S2", 98, 100.0, "+29.2%", "+78.7%", "2026-12-22", "https://thewrap.in/india-data/company/GLOBAL"),
    ("SCPL", 854, "S2", 96, 157.0, "+26.1%", "+62.1%", "2026-12-23", "https://thewrap.in/india-data/company/SCPL"),
    ("UNIVPHOTO", 726, "S2", 98, 182.9, "-17.2%", "turned to profit", "2026-12-23", "https://thewrap.in/india-data/company/UNIVPHOTO"),
    ("INDUSFINL", 563, "S2", 100, 1084.7, "+110.4%", "+499.5%", "2026-12-02", "https://thewrap.in/india-data/company/531841"),
]

NEW_ATH_TICKERS = {
    "DIVISLAB", "LAURUSLABS", "AEGISLOG", "SAILIFE", "ACUTAAS", "BELRISE", "AETHER",
    "FINEORG", "ENGINERSIN", "ASTRAMICRO", "SHAILY", "LUMAXTECH", "KMEW", "AJAXENGG",
    "TCPLPACK", "HIIL", "SOBME", "GALAPREC", "AUDROC", "SANCODE", "GLOBAL", "SCPL",
    "INDUSFINL", "KKJEWELS", "EASTINDIA", "SIMMOND", "PHOTON", "HRMNYCP", "VEERHEALTH",
}


def parse_num(s: str) -> float | None:
    s = s.strip().replace(",", "").replace("%", "").replace("+", "")
    if not s or s in ("—", "-", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_stage2_md(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith("| Ticker") or line.startswith("| ---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 9:
            continue
        ticker, mcap_s, stage, rs_s, ret_s, sales_s, profit_s, since_s, link = parts[:9]
        bse_code = None
        m = re.search(r"/company/(\d+)$", link)
        if m:
            bse_code = m.group(1)
        rows.append({
            "ticker": ticker,
            "mcap_cr": parse_num(mcap_s),
            "stage": stage,
            "rs": parse_num(rs_s),
            "ret_1y": parse_num(ret_s),
            "sales_g": sales_s,
            "profit_g": profit_s,
            "in_s2_since": since_s,
            "thewrap_url": link,
            "bse_code": bse_code,
        })
    return rows


def parse_most_scans_md(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith("| Ticker") or line.startswith("| ---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) >= 2:
            cnt = parse_num(parts[1])
            if cnt is not None:
                out[parts[0]] = int(cnt)
    return out


def parse_growth_pct(s: str) -> float | None:
    if not s:
        return None
    if "turned to profit" in s.lower():
        return 60.0  # turnaround credit
    return parse_num(s)


def main() -> None:
    universe: dict[str, dict[str, Any]] = {}

    # 1. Load Stage 2 leaders (Pages 1, 2, 3 -> Mcap >= 500 Cr)
    for step_num in (35, 46, 55):
        for r in parse_stage2_md(STEPS_DIR / str(step_num) / "output.txt"):
            t = r["ticker"]
            r["scans"] = ["Stage 2 leaders"]
            universe[t] = r

    # 2. Merge New 52-week high today (Mcap >= 500 Cr)
    for t, mcap, stage, rs, ret1y, sg, pg, since, url in NEW_52WH_ROWS:
        if t not in universe:
            m = re.search(r"/company/(\d+)$", url)
            universe[t] = {
                "ticker": t,
                "mcap_cr": float(mcap),
                "stage": stage,
                "rs": float(rs),
                "ret_1y": ret1y,
                "sales_g": sg,
                "profit_g": pg,
                "in_s2_since": since,
                "thewrap_url": url,
                "bse_code": m.group(1) if m else None,
                "scans": [],
            }
        if "New 52-week high today" not in universe[t]["scans"]:
            universe[t]["scans"].append("New 52-week high today")

    # 3. Tag New all-time high
    for t in NEW_ATH_TICKERS:
        if t in universe and "New all-time high" not in universe[t]["scans"]:
            universe[t]["scans"].append("New all-time high")

    # 4. Merge Most Scans count (confluence indicator across all 231 TheWrap scans)
    most_scans = parse_most_scans_md(STEPS_DIR / "29" / "output.txt")

    # 5. Compute Composite Leader Score
    scored: list[dict[str, Any]] = []
    for t, rec in universe.items():
        mcap = rec.get("mcap_cr") or 0
        if mcap < 500:
            continue
        # Only keep Stage 2 stocks (skip COHANCE S4 etc. from 52WH unless Stage 2)
        if rec.get("stage") != "S2":
            continue

        scans = rec["scans"]
        rs = rec.get("rs") or 80.0
        ret1y = rec.get("ret_1y")
        ret1y_val = ret1y if ret1y is not None else 50.0
        sg = parse_growth_pct(rec.get("sales_g", ""))
        pg = parse_growth_pct(rec.get("profit_g", ""))
        total_scans = most_scans.get(t, 0)

        score = 0.0
        # Scan membership (core user criteria)
        if "New all-time high" in scans:
            score += 28.0
        if "New 52-week high today" in scans:
            score += 18.0
        if "Stage 2 leaders" in scans:
            score += 12.0

        # Relative strength (80 to 100 -> 0 to 24 pts)
        score += max(0.0, (rs - 80.0) * 1.2)

        # 1Y momentum (capped at +250% -> up to 20 pts; penalize negative 1Y)
        if ret1y_val >= 0:
            score += min(ret1y_val, 250.0) * 0.08
        else:
            score -= 8.0

        # Earnings & sales fundamental quality (up to 16 pts)
        if sg is not None:
            if sg >= 30:
                score += 7.0
            elif sg >= 15:
                score += 4.5
            elif sg > 0:
                score += 2.0
            elif sg < -10:
                score -= 3.0
        if pg is not None:
            if pg >= 50:
                score += 9.0
            elif pg >= 20:
                score += 6.0
            elif pg > 0:
                score += 2.5
            elif pg < -20:
                score -= 4.0

        # Multi-scan institutional confluence bonus
        if total_scans >= 30:
            score += (total_scans - 28) * 0.8

        # Institutional liquidity preference (prefer NSE-listed liquid stocks; slight penalty for BSE-only numeric codes)
        if rec.get("bse_code") is not None:
            score -= 8.0
        if mcap >= 5000:
            score += 4.0
        elif mcap >= 1500:
            score += 2.0

        rec["most_scans_count"] = total_scans
        rec["composite_score"] = round(score, 2)
        scored.append(rec)

    scored.sort(key=lambda r: (-r["composite_score"], -(r.get("rs") or 0), -(r.get("mcap_cr") or 0)))

    # Save full scored universe & top 120 shortlist (we'll pick best 100 with verified OHLCV)
    (DATA_DIR / "in_universe_scored.json").write_text(json.dumps(scored, indent=2), encoding="utf-8")
    shortlist = scored[:125]
    (DATA_DIR / "in_shortlist_125.json").write_text(json.dumps(shortlist, indent=2), encoding="utf-8")

    print(f"Total liquid Stage 2 universe (Mcap >= 500 Cr): {len(scored)}")
    print(f"Top 100 cutoff score: {scored[99]['composite_score']} ({scored[99]['ticker']})")
    print("\nTop 35 preview:")
    for i, r in enumerate(scored[:35], 1):
        print(
            f"{i:3d}. {r['ticker']:12s} | Score {r['composite_score']:5.1f} | RS {int(r['rs']):3d} | "
            f"1Y {str(r['ret_1y']):>6s}% | Mcap ₹{int(r['mcap_cr']):>7,d}Cr | Scans: {', '.join(r['scans'])}"
        )


if __name__ == "__main__":
    main()
