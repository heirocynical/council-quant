"""Performance metrics, including the Probabilistic and Deflated Sharpe ratios.

References
----------
Bailey, D. & Lopez de Prado, M. (2012). The Sharpe Ratio Efficient Frontier.
    Journal of Risk 15(2).  -> Probabilistic Sharpe Ratio (PSR).
Bailey, D. & Lopez de Prado, M. (2014). The Deflated Sharpe Ratio: Correcting for
    Selection Bias, Backtest Overfitting and Non-Normality. Journal of Portfolio
    Management 40(5).  -> DSR.

Conventions (matching Zeus unless stated): daily returns, 252 periods/year, zero
risk-free rate, sample standard deviation (ddof=1). Sharpe/PSR/DSR are computed on
*per-period* (non-annualised) Sharpe ratios internally; annualised figures are only
for reporting.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

EULER_MASCHERONI = 0.5772156649015329
TRADING_DAYS = 252


def _clean(returns) -> np.ndarray:
    r = np.asarray(pd.Series(returns).astype(float).dropna(), dtype=float)
    return r[np.isfinite(r)]


def equity_curve(returns: pd.Series) -> pd.Series:
    return (1.0 + returns.fillna(0.0)).cumprod()


def cagr(returns: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    """Compound annual growth rate.

    ``basis='calendar'`` (default, Zeus convention): years = (last - first).days / 365.25.
    Use :func:`cagr_trading` for the 252-trading-day convention.
    """
    r = returns.dropna()
    if len(r) < 2:
        return 0.0
    eq = float((1.0 + r).prod())
    years = (r.index[-1] - r.index[0]).days / 365.25
    if years <= 0:
        return 0.0
    return float(eq ** (1.0 / years) - 1.0) if eq > 0 else -1.0


def cagr_trading(returns: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    r = returns.dropna()
    if len(r) == 0:
        return 0.0
    eq = float((1.0 + r).prod())
    return float(eq ** (periods_per_year / len(r)) - 1.0) if eq > 0 else -1.0


def sharpe_per_period(returns) -> float:
    r = _clean(returns)
    if len(r) < 2:
        return 0.0
    sd = r.std(ddof=1)
    return float(r.mean() / sd) if sd > 1e-15 else 0.0


def sharpe_ratio(returns, periods_per_year: int = TRADING_DAYS, rf_per_period: float = 0.0) -> float:
    r = _clean(returns) - rf_per_period
    if len(r) < 2:
        return 0.0
    sd = r.std(ddof=1)
    return float(r.mean() / sd * math.sqrt(periods_per_year)) if sd > 1e-15 else 0.0


def sortino_ratio(returns, periods_per_year: int = TRADING_DAYS, target: float = 0.0) -> float:
    """Annualised Sortino: mean excess / downside deviation, downside deviation =
    sqrt(mean(min(r - target, 0)^2)) over *all* observations."""
    r = _clean(returns)
    if len(r) < 2:
        return 0.0
    downside = np.minimum(r - target, 0.0)
    dd = math.sqrt(float(np.mean(downside ** 2)))
    if dd < 1e-15:
        return float("inf") if r.mean() - target > 0 else 0.0
    return float((r.mean() - target) / dd * math.sqrt(periods_per_year))


def max_drawdown(returns) -> float:
    r = pd.Series(returns).astype(float).fillna(0.0)
    if len(r) == 0:
        return 0.0
    eq = (1.0 + r).cumprod()
    eq = pd.concat([pd.Series([1.0]), eq.reset_index(drop=True)], ignore_index=True)
    return float((eq / eq.cummax() - 1.0).min())


def annualized_volatility(returns, periods_per_year: int = TRADING_DAYS) -> float:
    r = _clean(returns)
    return float(r.std(ddof=1) * math.sqrt(periods_per_year)) if len(r) > 1 else 0.0


def probabilistic_sharpe_ratio(returns=None, sr_benchmark: float = 0.0, *, sr: float | None = None,
                              n_obs: int | None = None, skewness: float | None = None,
                              kurt: float | None = None) -> float:
    """PSR: probability that the true (per-period) Sharpe exceeds ``sr_benchmark``.

    Either pass a return series, or pass ``sr`` (per-period), ``n_obs``, ``skewness`` and
    ``kurt`` (Pearson kurtosis, normal = 3) directly.
    """
    if returns is not None:
        r = _clean(returns)
        n_obs = len(r)
        if n_obs < 3:
            return float("nan")
        sr = sharpe_per_period(r)
        skewness = float(skew(r))
        kurt = float(kurtosis(r, fisher=False))
    if sr is None or n_obs is None or skewness is None or kurt is None:
        raise ValueError("provide returns or sr, n_obs, skewness and kurt")
    var_term = 1.0 - skewness * sr + ((kurt - 1.0) / 4.0) * sr * sr
    denom = math.sqrt(max(var_term, 1e-12) / (n_obs - 1))
    return float(norm.cdf((sr - sr_benchmark) / denom))


def expected_max_sharpe(n_trials: int, sr_variance: float) -> float:
    """E[max SR] across ``n_trials`` independent trials with cross-trial variance
    ``sr_variance`` (per-period units), assuming zero true SR (Bailey & LdP 2014, eq. 1)."""
    if n_trials <= 1:
        return 0.0
    z1 = norm.ppf(1.0 - 1.0 / n_trials)
    z2 = norm.ppf(1.0 - 1.0 / (n_trials * math.e))
    return float(math.sqrt(sr_variance) * ((1.0 - EULER_MASCHERONI) * z1 + EULER_MASCHERONI * z2))


def deflated_sharpe_ratio(returns=None, n_trials: int = 1, *, sr_variance: float | None = None,
                         trial_sharpes=None, variance_mode: str = "sampling",
                         sr: float | None = None, n_obs: int | None = None,
                         skewness: float | None = None, kurt: float | None = None) -> dict:
    """Deflated Sharpe Ratio = PSR evaluated at the expected maximum SR of ``n_trials``.

    Cross-trial variance of Sharpe estimates (per-period):
      * ``trial_sharpes`` given: sample variance of those per-period Sharpes;
      * ``sr_variance`` given: used directly;
      * otherwise ``variance_mode='sampling'``: 1 / (T - 1), the estimation variance of a
        single SR under the null for iid normal returns. This is the convention Zeus
        used, and it is a *lower bound* proxy when the trials differ a lot;
      * ``variance_mode='null_nonnormal'``: (1 - g3*SR + (g4-1)/4 SR^2) / (T - 1).

    Returns dict with ``dsr``, ``sr0`` (deflated benchmark, per period), ``sr`` and ``psr0``.
    """
    if returns is not None:
        r = _clean(returns)
        n_obs = len(r)
        if n_obs < 3:
            return {"dsr": float("nan"), "sr0": float("nan"), "sr": float("nan"), "psr0": float("nan")}
        sr = sharpe_per_period(r)
        skewness = float(skew(r))
        kurt = float(kurtosis(r, fisher=False))
    if sr is None or n_obs is None or skewness is None or kurt is None:
        raise ValueError("provide returns or sr, n_obs, skewness and kurt")
    if trial_sharpes is not None:
        ts = np.asarray(trial_sharpes, dtype=float)
        sr_variance = float(np.var(ts, ddof=1)) if len(ts) > 1 else 0.0
    if sr_variance is None:
        if variance_mode == "sampling":
            sr_variance = 1.0 / (n_obs - 1)
        elif variance_mode == "null_nonnormal":
            sr_variance = max(1e-12, 1.0 - skewness * sr + ((kurt - 1.0) / 4.0) * sr * sr) / (n_obs - 1)
        else:
            raise ValueError(f"unknown variance_mode {variance_mode}")
    sr0 = expected_max_sharpe(n_trials, sr_variance)
    dsr = probabilistic_sharpe_ratio(sr_benchmark=sr0, sr=sr, n_obs=n_obs, skewness=skewness, kurt=kurt)
    psr0 = probabilistic_sharpe_ratio(sr_benchmark=0.0, sr=sr, n_obs=n_obs, skewness=skewness, kurt=kurt)
    return {"dsr": float(dsr), "sr0": float(sr0), "sr": float(sr), "psr0": float(psr0),
            "n_trials": int(n_trials), "sr_variance": float(sr_variance)}


def trade_stats(trades: pd.DataFrame, ret_col: str = "ret") -> dict:
    if trades is None or len(trades) == 0:
        return {"n": 0, "win_rate": 0.0, "avg_win": 0.0, "avg_loss": 0.0, "expectancy": 0.0,
                "profit_factor": 0.0, "avg_hold": 0.0}
    r = trades[ret_col].astype(float).values
    w, l = r[r > 0], r[r <= 0]
    return {
        "n": int(len(r)),
        "win_rate": float(len(w) / len(r)),
        "avg_win": float(w.mean()) if len(w) else 0.0,
        "avg_loss": float(l.mean()) if len(l) else 0.0,
        "expectancy": float(r.mean()),
        "profit_factor": float(w.sum() / abs(l.sum())) if len(l) and abs(l.sum()) > 1e-12 else 99.0,
        "avg_hold": float(trades["hold_days"].mean()) if "hold_days" in trades else float("nan"),
    }


def summary_metrics(returns: pd.Series, n_trials: int = 1, turnover: pd.Series | None = None,
                    trial_sharpes=None) -> dict:
    """Standard metric bundle for a daily return series."""
    r = returns.dropna()
    d = deflated_sharpe_ratio(r, n_trials=n_trials, trial_sharpes=trial_sharpes)
    out = {
        "start": str(r.index[0].date()) if len(r) else None,
        "end": str(r.index[-1].date()) if len(r) else None,
        "n_days": int(len(r)),
        "total_return": float((1.0 + r).prod() - 1.0) if len(r) else 0.0,
        "cagr": cagr(r),
        "ann_vol": annualized_volatility(r),
        "sharpe": sharpe_ratio(r),
        "sortino": sortino_ratio(r),
        "max_drawdown": max_drawdown(r),
        "psr": probabilistic_sharpe_ratio(r) if len(r) >= 3 else float("nan"),
        "dsr": d["dsr"],
        "dsr_sr0_per_period": d["sr0"],
        "n_trials": int(n_trials),
    }
    if turnover is not None:
        t = turnover.reindex(r.index).fillna(0.0)
        years = max((r.index[-1] - r.index[0]).days / 365.25, 1e-9) if len(r) > 1 else 1.0
        out["turnover_one_way_total"] = float(t.sum())
        out["turnover_one_way_annual"] = float(t.sum() / years)
    return out
