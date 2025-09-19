#!/usr/bin/env python3
"""
Robust, demo-ready stock recommendation engine (deterministic rules).
Copy this to rec_engine.py and run: python rec_engine.py

Required columns in the input DataFrame:
 - ticker, qty, avg_price, current_price, sector
Optional columns (will be defaulted): pe, fundamentals_ok, change_7d_pct
"""

import pandas as pd
from typing import Dict
from pprint import pprint

REQUIRED_COLS = {"ticker", "qty", "avg_price", "current_price", "sector"}

def generate_recommendations(
    df: pd.DataFrame,
    portfolio_value: float = None,
    sector_avg_pe: Dict[str, float] = None,
    user_prefs: Dict = None
) -> Dict:
    # defaults
    if user_prefs is None:
        user_prefs = {"min_holding_pct": 2.0, "allow_rebalancing": True}
    if sector_avg_pe is None:
        sector_avg_pe = {}

    # Input validation
    missing = REQUIRED_COLS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(list(missing))}. Please include {sorted(list(REQUIRED_COLS))}.")

    df = df.copy()

    # Ensure numeric columns are numeric (coerce bad values)
    for col in ["qty", "avg_price", "current_price", "change_7d_pct", "pe"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Fill optional columns with safe defaults
    if "change_7d_pct" not in df.columns:
        df["change_7d_pct"] = 0.0
    else:
        df["change_7d_pct"] = df["change_7d_pct"].fillna(0.0)

    if "pe" not in df.columns:
        df["pe"] = pd.NA
    if "fundamentals_ok" not in df.columns:
        df["fundamentals_ok"] = False
    else:
        df["fundamentals_ok"] = df["fundamentals_ok"].fillna(False)

    # Compute market values
    df["qty"] = df["qty"].fillna(0.0)
    df["current_price"] = df["current_price"].fillna(0.0)
    df["avg_price"] = df["avg_price"].fillna(0.0)

    df["market_value"] = df["qty"] * df["current_price"]

    # Portfolio value
    if portfolio_value is None:
        portfolio_value = df["market_value"].sum()
    if not portfolio_value or portfolio_value <= 0:
        # avoid division by zero; meaningful demo fallback
        portfolio_value = 1.0

    df["pct_of_portfolio"] = df["market_value"] / portfolio_value * 100.0

    # pl_pct: handle avg_price == 0 safely
    def pl_pct_calc(r):
        if r["avg_price"] == 0 or pd.isna(r["avg_price"]):
            return pd.NA
        return (r["current_price"] - r["avg_price"]) / r["avg_price"] * 100.0

    df["pl_pct"] = df.apply(pl_pct_calc, axis=1)

    # Apply rules in priority order
    per_stock = {}
    for _, r in df.iterrows():
        ticker = str(r["ticker"])
        action = "Hold"
        reason = "No rule triggered; maintain position."

        details = {
            "pct_of_portfolio": round(float(r["pct_of_portfolio"]), 2),
            "pl_pct": (round(float(r["pl_pct"]), 2) if not pd.isna(r["pl_pct"]) else None),
            "change_7d_pct": round(float(r["change_7d_pct"]), 2),
            "pe": (round(float(r["pe"]), 2) if pd.notna(r["pe"]) else None),
            "sector": r["sector"]
        }

        pl = r["pl_pct"]
        ch7 = float(r["change_7d_pct"])
        pct_port = float(r["pct_of_portfolio"])
        pe = r["pe"] if pd.notna(r["pe"]) else None
        sector = r["sector"]

        # Rule 1
        if pd.notna(pl) and pl < -15.0 and ch7 < -5.0:
            action = "Consider reducing"
            reason = "Loss >15% and recent downward trend."
        # Rule 2
        elif pd.notna(pl) and pl > 20.0 and pct_port > 10.0:
            action = "Consider trimming"
            reason = "Big winner and overweight."
        # Rule 3
        elif (pe is not None) and (sector in sector_avg_pe) and (sector_avg_pe.get(sector, 0) > 0) and (pe > 1.3 * sector_avg_pe[sector]):
            action = "Hold / Consider reducing"
            reason = "Valuation looks rich vs sector."
        # Rule 4
        elif pct_port < user_prefs.get("min_holding_pct", 2.0):
            action = "Consolidate / Consider selling"
            reason = "Tiny position increases maintenance overhead."
        # Rule 5
        elif pd.notna(r["avg_price"]) and r["current_price"] < r["avg_price"] and bool(r.get("fundamentals_ok", False)):
            if user_prefs.get("allow_rebalancing", True):
                action = "Buy more (average down) — optional"
                reason = "Price below avg and fundamentals OK; possible averaging opportunity."
            else:
                action = "Hold (rebalancing disabled)"
                reason = "Rebalancing not allowed."

        per_stock[ticker] = {"action": action, "reason": reason, "details": details}

    # Portfolio-level Rule 6: sector concentration
    sector_sums = df.groupby("sector")["market_value"].sum()
    sector_pct = (sector_sums / portfolio_value * 100.0).round(2).to_dict()

    portfolio_summary_lines = []
    portfolio_actions = []
    if sector_pct:
        # find top sector
        top_sector, top_pct = max(sector_pct.items(), key=lambda kv: kv[1])
        portfolio_summary_lines.append(f"Top sector: {top_sector} at {top_pct:.1f}% of portfolio.")
        if top_pct > 50.0:
            underrepresented = [s for s, p in sector_pct.items() if p < 10.0]
            suggested_tickers = [(s, [f"{s[:3].upper()}1", f"{s[:3].upper()}2"]) for s in underrepresented[:3]]
            portfolio_actions.append({
                "action": "Diversify",
                "reason": f"High concentration in {top_sector}.",
                "suggestions": suggested_tickers
            })
            portfolio_summary_lines.append("High concentration in {}. Consider adding: {}.".format(top_sector, ", ".join([s for s, _ in suggested_tickers])))
        else:
            portfolio_summary_lines.append("Sector concentrations are within acceptable demo limits.")
    else:
        portfolio_summary_lines.append("No sector information available.")

    return {
        "per_stock": per_stock,
        "portfolio_summary": " ".join(portfolio_summary_lines),
        "portfolio_actions": portfolio_actions,
        "sector_pct": sector_pct
    }


# ----------------------
# Demo runner
# ----------------------
if __name__ == "__main__":

    sample = pd.DataFrame([
        {"ticker": "TCS",   "qty": 10, "avg_price": 3000.0, "current_price": 3900.0, "pe": 28.0, "sector": "IT",   "fundamentals_ok": True,  "change_7d_pct": 2.0},
        {"ticker": "INFY",  "qty": 20, "avg_price": 1200.0, "current_price": 1164.0, "pe": 25.0, "sector": "IT",   "fundamentals_ok": True,  "change_7d_pct": -1.0},
        {"ticker": "ABCHEM","qty": 50, "avg_price": 150.0,  "current_price": 130.0,  "pe": 45.0, "sector": "Chem", "fundamentals_ok": False, "change_7d_pct": -6.5},
        {"ticker": "SMALL", "qty": 5,  "avg_price": 100.0,  "current_price": 98.0,   "pe": 12.0, "sector": "FMCG", "fundamentals_ok": True,  "change_7d_pct": -0.5},
    ])

    sector_avg = {"IT": 21.5, "Chem": 30.0, "FMCG": 22.0}
    prefs = {"min_holding_pct": 2.0, "allow_rebalancing": True}

    recs = generate_recommendations(sample, sector_avg_pe=sector_avg, user_prefs=prefs)
    pprint(recs)