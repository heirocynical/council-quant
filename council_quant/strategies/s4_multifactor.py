"""S4 - Multi-factor cross-sectional equity model (Zeus), ported faithfully.

Universe: 99 liquid US large caps. Every 21 trading days, at the close, score stocks by
  0.45 * z(risk-adjusted 6m momentum) + 0.35 * z(-60d vol) + 0.20 * z(-5d return),
where z is a cross-sectional z-score clipped to [-3, 3]. Hold the top 5 equal-weight from
the next open. If SPY close <= its 200d SMA at the signal close, hold 100% SHY.
Costs: 10 bps per side on one-way turnover.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ..backtest import run_rebalance_backtest, schedule_indices
from ..data import CachedLoader
from .common import DATA_END, aligned, load_market, spy_calendar

NAME = "S4: Multi-Factor Equity Model (Top 5 Monthly + SHY)"
STOCKS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "ORCL", "CRM", "AMD", "INTC", "QCOM",
    "TXN", "AMAT", "LRCX", "KLAC", "MU", "ADI", "MRVL", "ADBE", "NOW", "INTU", "PANW", "SNPS", "CDNS",
    "CSCO", "IBM", "ACN", "NFLX", "JPM", "BAC", "WFC", "GS", "MS", "C", "BLK", "SCHW", "AXP", "V", "MA",
    "SPGI", "PGR", "CB", "USB", "PNC", "LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO", "ABT", "DHR", "PFE",
    "AMGN", "GILD", "ISRG", "VRTX", "REGN", "BMY", "MDT", "CVS", "WMT", "COST", "HD", "LOW", "TGT", "PG",
    "KO", "PEP", "PM", "MDLZ", "MCD", "SBUX", "NKE", "BKNG", "MAR", "RCL", "DIS", "CMCSA", "CAT", "DE",
    "HON", "GE", "UNP", "UPS", "RTX", "LMT", "BA", "ETN", "XOM", "CVX", "COP", "SLB", "EOG", "LIN", "FCX",
    "NEM",
]
TOP_K = 5
REBAL_EVERY = 21
START_IDX = 201
COST_PER_SIDE = 0.0010
WEIGHTS = {"mom": 0.45, "lowvol": 0.35, "pullback": 0.20}


def xsec_z(df: pd.DataFrame) -> pd.DataFrame:
    m = df.mean(axis=1)
    s = df.std(axis=1).replace(0, np.nan)
    return df.sub(m, axis=0).div(s, axis=0).clip(-3, 3)


class S4Model:
    def __init__(self, loader: CachedLoader, end=DATA_END):
        data = load_market(loader, STOCKS + ["SPY", "SHY"], end=end)
        self.cal = spy_calendar(data["SPY"], end=end)
        a = aligned(data, self.cal)
        self.C = pd.DataFrame({s: a[s]["Close"] for s in STOCKS})
        self.O = pd.DataFrame({s: a[s]["Open"] for s in STOCKS})
        self.spy, self.shy = a["SPY"], a["SHY"]
        ret_d = self.C.pct_change()
        ret126 = self.C / self.C.shift(126) - 1.0
        vol126 = ret_d.rolling(126).std() * math.sqrt(252)
        f_mom = ret126 / vol126.replace(0, np.nan)
        f_lowvol = -(ret_d.rolling(60).std() * math.sqrt(252))
        f_rev = -(self.C / self.C.shift(5) - 1.0)
        self.score = (WEIGHTS["mom"] * xsec_z(f_mom) + WEIGHTS["lowvol"] * xsec_z(f_lowvol)
                      + WEIGHTS["pullback"] * xsec_z(f_rev))
        self.spy_sma200 = self.spy["Close"].rolling(200).mean()

    def target_at_signal(self, j: int) -> dict[str, float]:
        """Target weights from information at close of index j."""
        if self.spy["Close"].iloc[j] > self.spy_sma200.iloc[j]:
            sc = self.score.iloc[j].dropna().sort_values(ascending=False)
            picks = list(sc.index[:TOP_K])
            return {p: 1.0 / len(picks) for p in picks}
        return {"SHY": 1.0}

    def backtest(self, weight_mode: str = "fixed", cost_per_side: float = COST_PER_SIDE):
        opens = self.O.copy()
        closes = self.C.copy()
        opens["SHY"], closes["SHY"] = self.shy["Open"], self.shy["Close"]
        reb = schedule_indices(len(self.cal), START_IDX, REBAL_EVERY)
        return run_rebalance_backtest(opens, closes, lambda i: self.target_at_signal(i - 1), reb,
                                      cost_per_side=cost_per_side, start_idx=START_IDX,
                                      weight_mode=weight_mode)

    def latest_signal(self, asof=None) -> dict:
        j = len(self.cal) - 1 if asof is None else int(self.cal.searchsorted(pd.Timestamp(asof), side="right")) - 1
        bull = bool(self.spy["Close"].iloc[j] > self.spy_sma200.iloc[j])
        sc = self.score.iloc[j].dropna().sort_values(ascending=False)
        reb = schedule_indices(len(self.cal), START_IDX, REBAL_EVERY)
        last_reb = max([i for i in reb if i <= j], default=None)
        next_reb = min([i for i in reb if i > j], default=None)
        return {
            "strategy": "s4",
            "signal_date": str(self.cal[j].date()),
            "regime": "BULL (SPY > SMA200)" if bull else "DEFENSIVE (SPY <= SMA200)",
            "spy_close": float(self.spy["Close"].iloc[j]),
            "spy_sma200": float(self.spy_sma200.iloc[j]),
            "weights": self.target_at_signal(j),
            "ranking": [(k, float(v)) for k, v in sc.head(10).items()],
            "last_scheduled_rebalance": str(self.cal[last_reb].date()) if last_reb is not None else None,
            "held_since_last_rebalance": self.target_at_signal(last_reb - 1) if last_reb is not None else None,
            "next_scheduled_rebalance": str(self.cal[next_reb].date()) if next_reb is not None else
                f"in {next_reb_in(reb, j, len(self.cal))} trading days (after {self.cal[j].date()})",
            "is_scheduled_rebalance_signal": (j + 1) in set(reb),
        }


def next_reb_in(reb, j, n):
    last = max(reb)
    k = last
    while k <= j:
        k += REBAL_EVERY
    return k - j
