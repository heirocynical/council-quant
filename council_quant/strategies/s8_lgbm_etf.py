"""S8 - Strict walk-forward monthly LightGBM ETF classifier (Zeus), ported faithfully.

Universe: 16 liquid ETFs + SHY. 11 causal features at close t. Label: next-21-day
open-to-open return (open t+1 -> open t+22) above the cross-sectional median AND > 0.
Annual expanding-window walk-forward: for test year Y, train on 2011-01-01 .. (Y-1)-11-20
(a ~25-trading-day purge before Jan 1 of Y), subsample every 5th panel row.
Every 21 trading days pick up to the top 3 ETFs with P > 0.50, equal weight; if none,
hold SHY. Executed at next open. Costs 5 bps per side.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ..backtest import run_rebalance_backtest, schedule_indices
from ..data import CachedLoader
from .common import DATA_END, aligned, load_market, spy_calendar

NAME = "S8: Walk-Forward Monthly LightGBM Classifier (16 ETFs + SHY)"
ETFS = ["SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "SMH",
        "GLD", "TLT"]
FEAT_COLS = ["ret_21", "ret_63", "ret_126", "vol_60", "sharpe_126", "vol_ratio", "dist_sma50",
             "dist_sma200", "rel_spy_63", "vix", "vix_term"]
LGB_PARAMS = dict(n_estimators=40, max_depth=2, num_leaves=4, learning_rate=0.05, min_child_samples=50,
                  subsample=0.8, colsample_bytree=0.8, reg_lambda=5.0, random_state=42, verbose=-1,
                  deterministic=True, force_row_wise=True, n_jobs=1)
FIRST_TEST_YEAR = 2015
LAST_TEST_YEAR = 2026
TRADE_FROM = "2015-01-01"
START_IDX = 201
REBAL_EVERY = 21
TOP_K = 3
PROB_THRESHOLD = 0.50
COST_PER_SIDE = 0.0005
PURGE_TRAIN_END = "11-20"


def build_panel(a: dict[str, pd.DataFrame], cal: pd.DatetimeIndex) -> pd.DataFrame:
    spy_c, vix_c = a["SPY"]["Close"], a["^VIX"]["Close"]
    vix_ratio = vix_c / a["^VIX3M"]["Close"]
    rows = []
    for e in ETFS:
        c, o = a[e]["Close"], a[e]["Open"]
        r1 = c.pct_change()
        f = pd.DataFrame(index=cal)
        f["ticker"] = e
        f["ret_21"] = c / c.shift(21) - 1.0
        f["ret_63"] = c / c.shift(63) - 1.0
        f["ret_126"] = c / c.shift(126) - 1.0
        f["vol_60"] = r1.rolling(60).std() * math.sqrt(252)
        f["sharpe_126"] = f["ret_126"] / (r1.rolling(126).std() * math.sqrt(252)).replace(0, np.nan)
        f["vol_ratio"] = r1.rolling(20).std() / r1.rolling(60).std().replace(0, np.nan)
        f["dist_sma50"] = c / c.rolling(50).mean() - 1.0
        f["dist_sma200"] = c / c.rolling(200).mean() - 1.0
        f["rel_spy_63"] = f["ret_63"] - (spy_c / spy_c.shift(63) - 1.0)
        f["vix"] = vix_c / 100.0
        f["vix_term"] = vix_ratio
        f["fwd_21d"] = o.shift(-22) / o.shift(-1) - 1.0
        f["Date"] = cal
        rows.append(f)
    panel = pd.concat(rows, ignore_index=True)
    med = panel.groupby("Date")["fwd_21d"].transform("median")
    panel["y"] = ((panel["fwd_21d"] > med) & (panel["fwd_21d"] > 0)).astype(int)
    return panel


def training_slice(panel: pd.DataFrame, year: int, purge_days: int | None = None,
                   cal: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Training rows for test ``year``.

    Default (Zeus): Date <= Nov 20 of year-1.  If ``purge_days`` is given, training ends
    ``purge_days`` trading days before the first trading day of ``year`` instead.
    """
    if purge_days is None:
        tr_end = pd.Timestamp(f"{year - 1}-{PURGE_TRAIN_END}")
    else:
        first = int(cal.searchsorted(pd.Timestamp(f"{year}-01-01"), side="left"))
        tr_end = cal[first - purge_days - 1]
    tr = panel[(panel["Date"] >= "2011-01-01") & (panel["Date"] <= tr_end)]
    return tr.dropna(subset=FEAT_COLS + ["fwd_21d"])


class S8Model:
    def __init__(self, loader: CachedLoader, end=DATA_END, purge_days: int | None = None,
                 last_test_year: int = LAST_TEST_YEAR):
        data = load_market(loader, ETFS + ["SHY", "^VIX", "^VIX3M"], end=end)
        self.cal = spy_calendar(data["SPY"], end=end)
        self.a = aligned(data, self.cal)
        self.panel = build_panel(self.a, self.cal)
        self.purge_days = purge_days
        self.probs: dict[tuple[pd.Timestamp, str], float] = {}
        self.train_info: list[dict] = []
        self._fit(last_test_year)

    def _fit(self, last_test_year: int):
        import lightgbm as lgb

        panel, cal = self.panel, self.cal
        for yr in range(FIRST_TEST_YEAR, last_test_year + 1):
            tr = training_slice(panel, yr, self.purge_days, cal)
            te = panel[(panel["Date"] >= f"{yr}-01-01") & (panel["Date"] <= f"{yr}-12-31")].dropna(subset=FEAT_COLS)
            if len(tr) < 500 or len(te) == 0:
                continue
            tr_sub = tr.iloc[::5]
            clf = lgb.LGBMClassifier(**LGB_PARAMS)
            clf.fit(tr_sub[FEAT_COLS].values, tr_sub["y"].values)
            p = clf.predict_proba(te[FEAT_COLS].values)[:, 1]
            for dt, tk, pr in zip(te["Date"].values, te["ticker"].values, p):
                self.probs[(pd.Timestamp(dt), tk)] = float(pr)
            self.train_info.append({"year": yr, "train_rows": int(len(tr)), "train_rows_sub": int(len(tr_sub)),
                                    "train_last_date": str(tr["Date"].max().date()),
                                    "test_first_date": str(te["Date"].min().date())})

    def target_at_signal(self, j: int) -> dict[str, float]:
        dt = self.cal[j]
        cand = sorted([(self.probs[(dt, e)], e) for e in ETFS if (dt, e) in self.probs], reverse=True)
        top = [e for p, e in cand[:TOP_K] if p > PROB_THRESHOLD]
        return {e: 1.0 / len(top) for e in top} if top else {"SHY": 1.0}

    def backtest(self, weight_mode: str = "fixed", cost_per_side: float = COST_PER_SIDE):
        a = self.a
        opens = pd.DataFrame({e: a[e]["Open"] for e in ETFS + ["SHY"]})
        closes = pd.DataFrame({e: a[e]["Close"] for e in ETFS + ["SHY"]})
        reb = schedule_indices(len(self.cal), START_IDX, REBAL_EVERY, self.cal, TRADE_FROM)
        return run_rebalance_backtest(opens, closes, lambda i: self.target_at_signal(i - 1), reb,
                                      cost_per_side=cost_per_side, start_idx=START_IDX,
                                      weight_mode=weight_mode, trade_from=TRADE_FROM)

    def latest_signal(self, asof=None) -> dict:
        j = len(self.cal) - 1 if asof is None else int(self.cal.searchsorted(pd.Timestamp(asof), side="right")) - 1
        dt = self.cal[j]
        cand = sorted([(self.probs[(dt, e)], e) for e in ETFS if (dt, e) in self.probs], reverse=True)
        reb = schedule_indices(len(self.cal), START_IDX, REBAL_EVERY, self.cal, TRADE_FROM)
        last_reb = max([i for i in reb if i <= j], default=None)
        nxt = min([i for i in reb if i > j], default=None)
        if nxt is None:
            k = max(schedule_indices(len(self.cal), START_IDX, REBAL_EVERY))
            while k <= j:
                k += REBAL_EVERY
            nxt_str = f"in {k - j} trading days (after {dt.date()})"
        else:
            nxt_str = str(self.cal[nxt].date())
        return {
            "strategy": "s8",
            "signal_date": str(dt.date()),
            "weights": self.target_at_signal(j),
            "ranking": [(e, float(p)) for p, e in cand],
            "last_scheduled_rebalance": str(self.cal[last_reb].date()) if last_reb is not None else None,
            "held_since_last_rebalance": self.target_at_signal(last_reb - 1) if last_reb is not None else None,
            "next_scheduled_rebalance": nxt_str,
            "is_scheduled_rebalance_signal": (j + 1) in set(reb),
        }
