"""Poseidon S3 - US sector ETF dual momentum rotation (9 sector SPDRs + SHY), ported faithfully.

At the close of the last trading day of each month, score each sector by the average of its
63-, 126- and 252-day returns. Take the top 3 sectors; a slot whose sector score does not
exceed SHY's score goes to SHY. Execute at the next trading day's open. Costs 10 bps/side.
Between rebalances Poseidon applies the target weights to close-to-close returns (fixed weights).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..backtest import run_rebalance_backtest
from ..data import CachedLoader, align_to_calendar

NAME = "Poseidon S3: US Sector ETF Dual Momentum (Top-3 + SHY)"
SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"]
DATA_START = "2005-01-03"
DATA_END = "2026-12-28"
TOP_N = 3
LOOKBACKS = (63, 126, 252)
COST_PER_SIDE = 0.0010
LOOP_START = 255  # Poseidon loops signal index i from 255


def month_end_signal_mask(dates: pd.DatetimeIndex) -> np.ndarray:
    """True on the last trading day of each month (Poseidon's convention; last bar forced False)."""
    ym = dates.to_period("M")
    m = np.asarray(ym != np.roll(ym, -1))
    m[-1] = False
    return m


class PoseidonS3:
    def __init__(self, loader: CachedLoader, end=DATA_END, top_n=TOP_N, lookbacks=LOOKBACKS):
        tickers = SECTORS + ["SHY"]
        data = loader.load_many(tickers + ["SPY"], DATA_START, end)
        self.cal = data["SPY"].loc[DATA_START:end].index
        a = {t: align_to_calendar(data[t], self.cal) for t in tickers}
        self.C = pd.DataFrame({t: a[t]["Close"] for t in tickers})
        self.O = pd.DataFrame({t: a[t]["Open"] for t in tickers})
        self.top_n, self.lookbacks = top_n, lookbacks
        self.score = sum(self.C.pct_change(lb) for lb in lookbacks) / len(lookbacks)
        self.month_end = month_end_signal_mask(self.cal)

    def target_at_signal(self, j: int) -> dict[str, float]:
        sc = self.score.iloc[j]
        shy_sc = float(sc["SHY"])
        sec = sc[SECTORS].dropna().sort_values(ascending=False)
        w: dict[str, float] = {}
        for s, val in sec.head(self.top_n).items():
            k = s if val > shy_sc else "SHY"
            w[k] = w.get(k, 0.0) + 1.0 / self.top_n
        return w

    def rebalance_exec_indices(self) -> list[int]:
        n = len(self.cal)
        # Poseidon: signal at i (month end), executed at i+1, with i in [255, n-2]
        return [i + 1 for i in range(LOOP_START, n - 1) if self.month_end[i]]

    def backtest(self, weight_mode: str = "fixed", cost_per_side: float = COST_PER_SIDE):
        reb = self.rebalance_exec_indices()
        return run_rebalance_backtest(self.O, self.C, lambda i: self.target_at_signal(i - 1), reb,
                                      cost_per_side=cost_per_side, start_idx=LOOP_START + 1,
                                      weight_mode=weight_mode)

    def signal_asof(self, asof=None) -> dict:
        j = len(self.cal) - 1 if asof is None else int(self.cal.searchsorted(pd.Timestamp(asof), side="right")) - 1
        sc = self.score.iloc[j]
        ranked = sc[SECTORS].sort_values(ascending=False)
        return {
            "signal_date": str(self.cal[j].date()),
            "is_month_end_close": bool(self.month_end[j]),
            "shy_score": float(sc["SHY"]),
            "ranking": [(k, float(v)) for k, v in ranked.items()],
            "weights": self.target_at_signal(j),
        }
