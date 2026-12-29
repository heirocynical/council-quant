"""Run the ported strategies through the harness and summarise IS / OOS / recent periods."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import metrics as M
from .backtest import BacktestResult, slice_trades
from .data import CachedLoader
from .strategies.common import IS_END, IS_START, OOS_END, OOS_START, REC_START
from .strategies.s4_multifactor import S4Model
from .strategies.s8_lgbm_etf import S8Model

N_TRIALS = 9  # Zeus counted 9 strategies/variants

PERIODS = {
    "s4": {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "REC": (REC_START, OOS_END)},
    "s8": {"IS": ("2015-01-01", IS_END), "OOS": (OOS_START, OOS_END), "REC": (REC_START, OOS_END)},
}


def spy_benchmark_returns(loader: CachedLoader) -> pd.Series:
    spy = loader.load("SPY", "2008-01-02", OOS_END)
    return spy["Close"].pct_change().fillna(0.0)


def evaluate_result(res: BacktestResult, periods: dict, n_trials: int = N_TRIALS,
                    trial_sharpes_annual=None) -> dict:
    out = {}
    trial_daily = None
    if trial_sharpes_annual is not None:
        trial_daily = np.asarray(trial_sharpes_annual, dtype=float) / np.sqrt(252)
    for name, (s, e) in periods.items():
        r = res.daily_returns.loc[s:e]
        m = M.summary_metrics(r, n_trials=n_trials, turnover=res.turnover)
        ts = M.trade_stats(slice_trades(res.trades, s, e))
        m.update({"trades": ts["n"], "win_rate": ts["win_rate"], "expectancy": ts["expectancy"],
                  "profit_factor": ts["profit_factor"], "avg_win": ts["avg_win"], "avg_loss": ts["avg_loss"]})
        if trial_daily is not None:
            m["dsr_trial_variance"] = M.deflated_sharpe_ratio(
                r, n_trials=len(trial_daily), trial_sharpes=trial_daily)["dsr"]
        out[name] = m
    return out


def run_all(loader: CachedLoader, weight_mode: str = "fixed", trial_sharpes_annual=None) -> dict:
    """Returns {strategy: {"model", "result", "metrics", "drift_metrics"}}."""
    models = {"s4": S4Model(loader), "s8": S8Model(loader)}
    out = {}
    for k, mdl in models.items():
        res = mdl.backtest(weight_mode=weight_mode)
        drift = mdl.backtest(weight_mode="drift")
        out[k] = {
            "model": mdl,
            "result": res,
            "metrics": evaluate_result(res, PERIODS[k], trial_sharpes_annual=trial_sharpes_annual),
            "drift_metrics": evaluate_result(drift, PERIODS[k], trial_sharpes_annual=trial_sharpes_annual),
            "drift_result": drift,
        }
    bench = spy_benchmark_returns(loader)
    out["spy"] = {p: M.summary_metrics(bench.loc[s:e]) for p, (s, e) in
                  {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "REC": (REC_START, OOS_END)}.items()}
    out["spy_returns"] = bench
    return out


def zeus_pass_check(m_oos: dict, m_rec: dict) -> tuple[bool, list[str]]:
    """Zeus's unified PASS criteria on OOS 2020-2026 (net of costs)."""
    checks = {
        "OOS trades >= 30": m_oos["trades"] >= 30,
        "OOS expectancy > 0": m_oos["expectancy"] > 0,
        "OOS profit factor > 1.05": m_oos["profit_factor"] > 1.05,
        "OOS CAGR > 0": m_oos["cagr"] > 0,
        "OOS max drawdown > -35%": m_oos["max_drawdown"] > -0.35,
        "OOS Sharpe >= 0.40": m_oos["sharpe"] >= 0.40,
        "Recent (2024-26) expectancy > 0": m_rec["expectancy"] > 0,
    }
    failed = [k for k, v in checks.items() if not v]
    return (not failed), failed
