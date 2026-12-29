#!/usr/bin/env python3
"""Precompute historical return and risk statistics for the earnings calculator.

    python scripts/make_asset_presets.py
    python scripts/make_asset_presets.py --offline

The dashboard bundles the resulting JSON and makes no market-data requests.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from council_quant.data import CachedLoader  # noqa: E402
from council_quant.metrics import annualized_volatility  # noqa: E402

DEFAULT_START = "2016-12-28"
DEFAULT_END = "2026-12-28"
PRESETS = {
    "SPY": "SPY - S&P 500 ETF",
    "QQQ": "QQQ - Nasdaq-100 ETF",
    "VOO": "VOO - Vanguard S&P 500 ETF",
    "DIA": "DIA - Dow Jones ETF",
    "IWM": "IWM - Russell 2000 ETF",
    "AAPL": "AAPL - Apple",
    "MSFT": "MSFT - Microsoft",
    "NVDA": "NVDA - NVIDIA",
    "TSLA": "TSLA - Tesla",
    "GLD": "GLD - gold ETF",
    "SLV": "SLV - silver ETF",
    "BTC-USD": "BTC-USD - Bitcoin",
    "ETH-USD": "ETH-USD - Ethereum",
    "EURUSD=X": "EURUSD=X - euro in US dollars",
}


def periods_per_year(ticker: str) -> int:
    return 365 if ticker in ("BTC-USD", "ETH-USD") else 252


def calculate_stats(ticker: str, prices: pd.Series, start: str, end: str) -> dict:
    """Calculate statistics from adjusted closing prices within an inclusive date window."""
    p = prices.astype(float).copy()
    idx = pd.DatetimeIndex(pd.to_datetime(p.index))
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    p.index = idx.normalize()
    p = p.loc[(p.index >= pd.Timestamp(start)) & (p.index <= pd.Timestamp(end))]
    p = p[~p.index.duplicated(keep="last")]
    p = p.sort_index().dropna()
    if len(p) < 3:
        raise ValueError(f"{ticker}: need at least 3 prices between {start} and {end}")
    if not np.isfinite(p.to_numpy()).all() or (p <= 0).any():
        raise ValueError(f"{ticker}: prices must be finite and positive")
    days = (p.index[-1] - p.index[0]).days
    if days <= 0:
        raise ValueError(f"{ticker}: price history has no elapsed time")
    years = days / 365.25
    returns = p.pct_change().iloc[1:]
    annual = periods_per_year(ticker)
    return {
        "ticker": ticker,
        "label": PRESETS.get(ticker, ticker),
        "start": str(p.index[0].date()),
        "end": str(p.index[-1].date()),
        "n_observations": int(len(p)),
        "periods_per_year": annual,
        "cagr": round(float((p.iloc[-1] / p.iloc[0]) ** (1.0 / years) - 1.0), 6),
        "ann_vol": round(annualized_volatility(returns, periods_per_year=annual), 6),
        "max_drawdown": round(float((p / p.cummax() - 1.0).min()), 6),
    }


def build_presets(loader: CachedLoader, start: str = DEFAULT_START, end: str = DEFAULT_END,
                  refresh: bool = False) -> dict:
    if date.fromisoformat(end) <= date.fromisoformat(start):
        raise ValueError("end date must be after start date")
    assets = []
    for ticker in PRESETS:
        df = loader.load(ticker, start, end, auto_adjust=True, refresh=refresh)
        if "Close" not in df:
            raise ValueError(f"{ticker}: missing closing prices")
        stats = calculate_stats(ticker, df["Close"], start, end)
        # Fail rather than publish a truncated series caused by an incomplete download.
        if (pd.Timestamp(end) - pd.Timestamp(stats["end"])).days > 10:
            raise ValueError(f"{ticker}: data ends at {stats['end']}, expected near {end}")
        assets.append(stats)
    return {
        "schema_version": 1,
        "data_source": "yfinance",
        "price_basis": "adjusted close",
        "requested_start": start,
        "requested_end": end,
        "disclaimer": (
            "Hypothetical statistics from past data, not a promise. Preset assets are mostly well-known "
            "survivorship-biased winners. Research only, not financial advice."
        ),
        "assets": assets,
    }


def write_presets(payload: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    tmp.replace(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default=DEFAULT_START)
    ap.add_argument("--end", default=DEFAULT_END, help="inclusive end date")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "asset_presets.json")
    ap.add_argument("--cache-dir", default=None)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="use only cached prices")
    mode.add_argument("--refresh", action="store_true", help="download prices again")
    args = ap.parse_args()
    loader = CachedLoader(cache_dir=args.cache_dir, offline=args.offline)
    payload = build_presets(loader, args.start, args.end, args.refresh)
    write_presets(payload, args.out)
    print(f"wrote {args.out} ({len(payload['assets'])} assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
