import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from council_quant import metrics as M


def _series(vals, start="2020-01-01"):
    return pd.Series(vals, index=pd.bdate_range(start, periods=len(vals)), dtype=float)


def test_sharpe_matches_manual():
    rng = np.random.default_rng(0)
    r = _series(rng.normal(0.0005, 0.01, 500))
    expected = r.mean() / r.std(ddof=1) * math.sqrt(252)
    assert M.sharpe_ratio(r) == pytest.approx(expected)


def test_cagr_constant_growth():
    # 252 business days spanning ~1 year; constant daily growth
    r = _series([0.001] * 253)
    years = (r.index[-1] - r.index[0]).days / 365.25
    expected = (1.001 ** 253) ** (1 / years) - 1
    assert M.cagr(r) == pytest.approx(expected, rel=1e-9)
    assert M.cagr_trading(r) == pytest.approx(1.001 ** 252 - 1, rel=1e-9)


def test_max_drawdown_known():
    r = _series([0.10, -0.50, 0.20, 0.10])
    # equity: 1.1, 0.55, 0.66, 0.726 -> dd from 1.1 to 0.55 = -50%
    assert M.max_drawdown(r) == pytest.approx(-0.5)
    # drawdown from the initial capital counts too
    assert M.max_drawdown(_series([-0.2, 0.1])) == pytest.approx(-0.2)


def test_sortino_known():
    r = _series([0.01, -0.02, 0.03, -0.01])
    dd = math.sqrt((0.02 ** 2 + 0.01 ** 2) / 4)
    assert M.sortino_ratio(r) == pytest.approx(r.mean() / dd * math.sqrt(252))


def test_psr_known_value_normal():
    # For normal returns PSR(0) = Phi(SR * sqrt(n-1) / sqrt(1 + SR^2/2))
    sr, n = 0.05, 1000
    got = M.probabilistic_sharpe_ratio(sr=sr, n_obs=n, skewness=0.0, kurt=3.0)
    exp = norm.cdf(sr * math.sqrt(n - 1) / math.sqrt(1 + 0.5 * sr ** 2))
    assert got == pytest.approx(exp)
    assert M.probabilistic_sharpe_ratio(sr=0.0, n_obs=n, skewness=0.0, kurt=3.0) == pytest.approx(0.5)


def test_dsr_bailey_lopez_de_prado_numerical_example():
    # Bailey & Lopez de Prado (2014) numerical example: annualised SR 2.5, 250 obs/yr,
    # T=1250, skew -3, kurtosis 10, V[{SR}] = 1/2 annualised.
    sr = 2.5 / math.sqrt(250)
    var = 0.5 / 250
    d100 = M.deflated_sharpe_ratio(sr=sr, n_obs=1250, skewness=-3, kurt=10, n_trials=100, sr_variance=var)
    assert d100["sr0"] == pytest.approx(0.1132, abs=1e-4)
    assert d100["dsr"] == pytest.approx(0.9004, abs=1e-4)
    d46 = M.deflated_sharpe_ratio(sr=sr, n_obs=1250, skewness=-3, kurt=10, n_trials=46, sr_variance=var)
    assert d46["dsr"] == pytest.approx(0.9505, abs=1e-4)


def test_dsr_reduces_to_psr_for_single_trial_and_decreases_with_trials():
    rng = np.random.default_rng(1)
    r = _series(rng.normal(0.0006, 0.01, 1500))
    psr = M.probabilistic_sharpe_ratio(r)
    assert M.deflated_sharpe_ratio(r, n_trials=1)["dsr"] == pytest.approx(psr)
    vals = [M.deflated_sharpe_ratio(r, n_trials=n)["dsr"] for n in (1, 5, 10, 50, 200)]
    assert all(a > b for a, b in zip(vals, vals[1:]))


def test_dsr_with_trial_sharpes_uses_their_variance():
    rng = np.random.default_rng(2)
    r = _series(rng.normal(0.0006, 0.01, 1500))
    trials = np.array([0.02, 0.05, -0.01, 0.03, 0.0])
    a = M.deflated_sharpe_ratio(r, n_trials=5, trial_sharpes=trials)
    b = M.deflated_sharpe_ratio(r, n_trials=5, sr_variance=float(np.var(trials, ddof=1)))
    assert a["dsr"] == pytest.approx(b["dsr"])


def test_trade_stats():
    t = pd.DataFrame({"ret": [0.02, -0.01, 0.03, -0.02], "hold_days": [21] * 4})
    s = M.trade_stats(t)
    assert s["n"] == 4 and s["win_rate"] == 0.5
    assert s["profit_factor"] == pytest.approx(0.05 / 0.03)
