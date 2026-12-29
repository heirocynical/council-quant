#!/usr/bin/env python3
"""Generate equity-curve, drawdown and rolling-Sharpe charts (PNG) from reproduce.py outputs.

    python scripts/reproduce.py && python scripts/make_charts.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OOS_START = pd.Timestamp("2020-01-01")
LABELS = {"s4": "S4 Multi-factor stocks", "s8": "S8 Walk-forward LightGBM ETFs", "spy": "SPY buy & hold"}
COLORS = {"s4": "#1f77b4", "s8": "#d62728", "spy": "#7f7f7f"}


def load(series_dir: Path, key: str, label: str) -> pd.Series:
    s = pd.read_csv(series_dir / f"{key}_{label}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return s.astype(float)


def drawdown(eq: pd.Series) -> pd.Series:
    return eq / eq.cummax() - 1.0


def rolling_sharpe(r: pd.Series, window: int = 252) -> pd.Series:
    return r.rolling(window).mean() / r.rolling(window).std(ddof=1) * np.sqrt(252)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="yfinance")
    ap.add_argument("--start", default="2015-01-01", help="chart start (S8 starts trading in 2015)")
    a = ap.parse_args()
    sdir = ROOT / "results" / "series"
    out = ROOT / "results" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    data = {k: load(sdir, k, a.label).loc[a.start:] for k in ("s4", "s8", "spy")}

    fig, ax = plt.subplots(figsize=(9, 5))
    for k, r in data.items():
        eq = (1 + r).cumprod()
        eq = eq / eq.iloc[0]
        ax.plot(eq.index, eq.values, label=LABELS[k], color=COLORS[k], lw=1.4)
    ax.axvline(OOS_START, color="k", ls="--", lw=0.8)
    ax.text(OOS_START, ax.get_ylim()[1] * 0.95, "  OOS start", va="top", fontsize=8)
    ax.set_yscale("log")
    ax.set_title(f"Growth of 1 (log scale), net of costs, from {a.start}")
    ax.set_ylabel("Equity (start = 1)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "equity_curves.png", dpi=110)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for k, r in data.items():
        eq = (1 + r).cumprod()
        dd = drawdown(eq)
        ax.plot(dd.index, dd.values * 100, label=LABELS[k], color=COLORS[k], lw=1.1)
    ax.axvline(OOS_START, color="k", ls="--", lw=0.8)
    ax.set_title("Drawdown from peak (%)")
    ax.set_ylabel("Drawdown (%)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "drawdowns.png", dpi=110)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for k, r in data.items():
        rs = rolling_sharpe(r)
        ax.plot(rs.index, rs.values, label=LABELS[k], color=COLORS[k], lw=1.1)
    ax.axhline(0, color="k", lw=0.6)
    ax.axvline(OOS_START, color="k", ls="--", lw=0.8)
    ax.set_title("Rolling 252-day Sharpe ratio")
    ax.set_ylabel("Sharpe")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "rolling_sharpe.png", dpi=110)
    print("wrote", sorted(p.name for p in out.glob("*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
