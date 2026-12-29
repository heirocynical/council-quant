"""Vectorised-schedule backtest harness for periodically rebalanced, long-only portfolios.

Timing convention (no lookahead):
  * A target weight decided from information available at the CLOSE of day t-1 is
    executed at the OPEN of day t (next regular-hours open).
  * On an execution day t the portfolio earns the overnight move (close t-1 -> open t)
    on the OLD holdings, pays transaction costs on the traded turnover at the open,
    then earns the intraday move (open t -> close t) on the NEW holdings.
  * Between rebalances holdings are marked close-to-close.

Two between-rebalance conventions are supported:
  * ``weight_mode='fixed'`` (Zeus convention): each day applies the target weights set at
    the last rebalance to that day's close-to-close returns (implicitly re-equal-weighting
    daily at no cost).
  * ``weight_mode='drift'`` (realistic buy-and-hold): weights drift with prices between
    rebalances; turnover is measured against the drifted pre-trade weights.

Costs: ``cost = one_way_turnover * 2 * cost_per_side`` where one-way turnover =
0.5 * sum_k |w_new_k - w_old_k|. A full switch of the portfolio (turnover 1.0) therefore
pays 2 * cost_per_side (a round trip); entering from cash pays one side.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


def one_way_turnover(old: Mapping[str, float], new: Mapping[str, float]) -> float:
    keys = set(old) | set(new)
    return 0.5 * float(sum(abs(new.get(k, 0.0) - old.get(k, 0.0)) for k in keys))


def schedule_indices(n: int, start_idx: int, every: int, dates: pd.DatetimeIndex | None = None,
                     not_before=None) -> list[int]:
    idx = list(range(start_idx, n, every))
    if dates is not None and not_before is not None:
        idx = [i for i in idx if dates[i] >= pd.Timestamp(not_before)]
    return idx


@dataclass
class BacktestResult:
    daily_returns: pd.Series
    turnover: pd.Series            # one-way turnover on each day (0 on non-trade days)
    costs: pd.Series               # cost fraction deducted each day
    trades: pd.DataFrame           # one row per completed holding period
    weights: pd.DataFrame          # target weights after each rebalance (index = execution date)
    rebalance_dates: list = field(default_factory=list)

    @property
    def equity(self) -> pd.Series:
        return (1.0 + self.daily_returns).cumprod()


def run_rebalance_backtest(
    opens: pd.DataFrame,
    closes: pd.DataFrame,
    target_fn: Callable[[int], Mapping[str, float]],
    rebalance_idx: list[int],
    cost_per_side: float,
    start_idx: int | None = None,
    weight_mode: str = "fixed",
    trade_from=None,
) -> BacktestResult:
    """Simulate a scheduled rebalance strategy.

    ``target_fn(i)`` receives the *execution* index i and must only use data up to the
    close of i-1. It returns a dict of ticker -> weight (weights should sum to <= 1).
    ``trade_from``: skip days before this date (used by S8, which starts in 2015).
    """
    if weight_mode not in ("fixed", "drift"):
        raise ValueError(weight_mode)
    dates = closes.index
    n = len(dates)
    start_idx = rebalance_idx[0] if start_idx is None else start_idx
    rebal = set(rebalance_idx)
    daily = np.zeros(n)
    turn = np.zeros(n)
    costs = np.zeros(n)
    trades = []
    weight_rows = []
    holdings: dict[str, float] = {}   # fixed mode: target weights; drift mode: current drifted weights
    eq = 1.0
    period_start_eq = 1.0
    last_reb = None
    O = {c: opens[c].values for c in opens.columns}
    C = {c: closes[c].values for c in closes.columns}
    tf = pd.Timestamp(trade_from) if trade_from is not None else None

    def asset_ret(k, a, b, i):
        src_a = C[k][i - 1] if a == "C" else O[k][i]
        src_b = C[k][i] if b == "C" else O[k][i]
        return src_b / src_a - 1.0

    for i in range(start_idx, n):
        if tf is not None and dates[i] < tf:
            continue
        if i in rebal:
            if last_reb is not None:
                trades.append({"entry_date": dates[last_reb], "exit_date": dates[i],
                               "ret": eq / period_start_eq - 1.0, "hold_days": i - last_reb})
            new_w = {k: float(v) for k, v in target_fn(i).items() if v != 0}
            t = one_way_turnover(holdings, new_w)
            cost = t * 2.0 * cost_per_side
            r_on = sum(w * asset_ret(k, "C", "O", i) for k, w in holdings.items())
            r_in = sum(w * asset_ret(k, "O", "C", i) for k, w in new_w.items())
            day_r = (1.0 + r_on) * (1.0 - cost) * (1.0 + r_in) - 1.0
            turn[i], costs[i] = t, cost
            holdings = dict(new_w)
            if weight_mode == "drift":
                # drift new holdings from open to close of execution day
                grown = {k: w * (1.0 + asset_ret(k, "O", "C", i)) for k, w in new_w.items()}
                port = (1.0 + r_in)
                holdings = {k: v / port for k, v in grown.items()} if port > 0 else dict(new_w)
            weight_rows.append({"date": dates[i], **new_w})
            last_reb = i
            daily[i] = day_r
            eq *= 1.0 + day_r
            period_start_eq = eq
        else:
            if weight_mode == "fixed":
                day_r = sum(w * asset_ret(k, "C", "C", i) for k, w in holdings.items())
            else:
                grown = {k: w * (1.0 + asset_ret(k, "C", "C", i)) for k, w in holdings.items()}
                cash = 1.0 - sum(holdings.values())
                tot = sum(grown.values()) + cash
                day_r = tot - 1.0
                holdings = {k: v / tot for k, v in grown.items()} if tot > 0 else holdings
            daily[i] = day_r
            eq *= 1.0 + day_r
    dr = pd.Series(daily, index=dates)
    wdf = pd.DataFrame(weight_rows).set_index("date").fillna(0.0) if weight_rows else pd.DataFrame()
    return BacktestResult(
        daily_returns=dr,
        turnover=pd.Series(turn, index=dates),
        costs=pd.Series(costs, index=dates),
        trades=pd.DataFrame(trades, columns=["entry_date", "exit_date", "ret", "hold_days"]),
        weights=wdf,
        rebalance_dates=[dates[i] for i in rebalance_idx],
    )


def slice_trades(trades: pd.DataFrame, start, end) -> pd.DataFrame:
    if len(trades) == 0:
        return trades
    return trades[(trades["entry_date"] >= pd.Timestamp(start)) & (trades["entry_date"] <= pd.Timestamp(end))]
