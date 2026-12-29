"""Hades - Low-volatility ETF rotation (PureLowVol_Top4_Trend), ported faithfully.

Universe: 13 liquid ETFs (SPY, QQQ, IWM, XLK, XLF, XLV, XLE, XLI, XLP, XLU, XLY, XLB, GLD) + SHY.
At the close of the last trading day of each month rank the 13 ETFs by lowest 63-day realised
volatility, take the top 4, weight them by inverse volatility, and route any selected ETF that
closes below its 200-day SMA into SHY. Execute at the next open. Costs 5 bps/side.
Selected by Hades as the variant with the best in-sample Sharpe among 6 variants.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..backtest import run_rebalance_backtest
from ..data import CachedLoader

NAME = "Hades: Low-Vol + Trend ETF Rotation (Top 4, inverse vol, SMA200 filter)"
RISKY = ["SPY", "QQQ", "IWM", "XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB", "GLD"]
DEFENSIVE = "SHY"
DATA_START = "2006-01-03"
DATA_END = "2026-12-28"
TOP_K = 4
COST_PER_SIDE = 0.0005
LOOP_START = 253  # Hades loops execution index i from 253


class HadesLowVol:
    def __init__(self, loader: CachedLoader, end=DATA_END, top_k=TOP_K):
        tickers = RISKY + [DEFENSIVE]
        data = loader.load_many(tickers, DATA_START, end)
        # Hades: open panel dropna (inner join), close panel on the same index
        self.O = pd.DataFrame({t: data[t]["Open"] for t in tickers}).dropna()
        self.O = self.O.loc[:pd.Timestamp(end)]
        self.C = pd.DataFrame({t: data[t]["Close"] for t in tickers}).loc[self.O.index]
        self.cal = self.O.index
        self.top_k = top_k
        self.vol63 = self.C.pct_change().rolling(63).std() * np.sqrt(252)
        self.sma200 = self.C.rolling(200).mean()
        months = self.cal.to_period("M")
        me = np.zeros(len(self.cal), dtype=bool)
        me[:-1] = np.asarray(months[:-1] != months[1:])
        self.month_end = me

    def target_at_signal(self, j: int) -> dict[str, float]:
        v = self.vol63[RISKY].iloc[j]
        score = (-v).rank(pct=True)  # w_lowvol = 1, w_mom = 0
        top = score.nlargest(self.top_k).index.tolist()
        inv = 1.0 / v[top].replace(0, np.nan)
        inv = inv / inv.sum()
        w: dict[str, float] = {}
        for t in top:
            k = DEFENSIVE if self.C[t].iloc[j] < self.sma200[t].iloc[j] else t
            w[k] = w.get(k, 0.0) + float(inv[t])
        return w

    def rebalance_exec_indices(self) -> list[int]:
        return [i for i in range(LOOP_START, len(self.cal)) if self.month_end[i - 1]]

    def backtest(self, weight_mode: str = "fixed", cost_per_side: float = COST_PER_SIDE):
        reb = self.rebalance_exec_indices()
        return run_rebalance_backtest(self.O, self.C, lambda i: self.target_at_signal(i - 1), reb,
                                      cost_per_side=cost_per_side, start_idx=LOOP_START,
                                      weight_mode=weight_mode)

    def signal_asof(self, asof=None) -> dict:
        j = len(self.cal) - 1 if asof is None else int(self.cal.searchsorted(pd.Timestamp(asof), side="right")) - 1
        v = self.vol63[RISKY].iloc[j]
        score = (-v).rank(pct=True)
        return {
            "signal_date": str(self.cal[j].date()),
            "is_month_end_close": bool(self.month_end[j]),
            "weights": self.target_at_signal(j),
            "vol63": {k: float(x) for k, x in v.sort_values().items()},
            "score": {k: float(x) for k, x in score.sort_values(ascending=False).items()},
        }
