import numpy as np
import pandas as pd
import pytest

from council_quant.backtest import one_way_turnover, run_rebalance_backtest, schedule_indices


def _prices(n=60, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    out_o, out_c = {}, {}
    for k, drift in (("A", 0.0005), ("B", 0.0002), ("SHY", 0.0001)):
        c = 100 * np.exp(np.cumsum(rng.normal(drift, 0.01, n)))
        o = c * (1 + rng.normal(0, 0.002, n))
        out_o[k], out_c[k] = o, c
    return pd.DataFrame(out_o, index=idx), pd.DataFrame(out_c, index=idx)


def test_one_way_turnover():
    assert one_way_turnover({}, {"A": 1.0}) == pytest.approx(0.5)          # enter from cash
    assert one_way_turnover({"A": 1.0}, {"B": 1.0}) == pytest.approx(1.0)  # full switch
    assert one_way_turnover({"A": 0.5, "B": 0.5}, {"A": 0.5, "B": 0.5}) == 0.0


def test_costs_charged_on_turnover_round_trip():
    O, C = _prices()
    reb = [5, 15]
    targets = {5: {"A": 1.0}, 15: {"B": 1.0}}
    free = run_rebalance_backtest(O, C, lambda i: targets[i], reb, cost_per_side=0.0)
    cost = run_rebalance_backtest(O, C, lambda i: targets[i], reb, cost_per_side=0.001)
    # day 5: enter from cash -> one side (10 bps); day 15: full switch -> two sides (20 bps)
    assert cost.costs.iloc[5] == pytest.approx(0.001)
    assert cost.costs.iloc[15] == pytest.approx(0.002)
    assert cost.turnover.iloc[5] == pytest.approx(0.5)
    assert cost.turnover.iloc[15] == pytest.approx(1.0)
    assert (1 + cost.daily_returns.iloc[5]) == pytest.approx((1 + free.daily_returns.iloc[5]) * (1 - 0.001))
    assert (1 + cost.daily_returns.iloc[15]) == pytest.approx((1 + free.daily_returns.iloc[15]) * (1 - 0.002))
    # non-rebalance days unaffected
    other = [i for i in range(len(O)) if i not in reb]
    assert np.allclose(cost.daily_returns.iloc[other], free.daily_returns.iloc[other])


def test_next_open_execution_and_no_position_before_first_rebalance():
    O, C = _prices()
    res = run_rebalance_backtest(O, C, lambda i: {"A": 1.0}, [10], cost_per_side=0.0)
    assert (res.daily_returns.iloc[:10] == 0).all()
    # execution day return = open->close of A (no prior holdings, no cost)
    assert res.daily_returns.iloc[10] == pytest.approx(C["A"].iloc[10] / O["A"].iloc[10] - 1)
    # next day close-to-close
    assert res.daily_returns.iloc[11] == pytest.approx(C["A"].iloc[11] / C["A"].iloc[10] - 1)


def test_signal_cannot_see_execution_day_or_later():
    """Perturbing prices from the execution day onward must not change the target chosen for it."""
    O, C = _prices(seed=3)
    seen = {}

    def make_target(closes):
        def f(i):
            # momentum over the previous 5 closes, using data up to i-1 only
            seen[i] = closes["A"].iloc[i - 6:i].values.copy()
            return {"A": 1.0} if closes["A"].iloc[i - 1] > closes["A"].iloc[i - 6] else {"B": 1.0}
        return f

    reb = [20, 40]
    r1 = run_rebalance_backtest(O, C, make_target(C), reb, 0.0)
    w1 = r1.weights.copy()
    C2, O2 = C.copy(), O.copy()
    C2.iloc[20:] *= 3.0
    O2.iloc[20:] *= 3.0
    r2 = run_rebalance_backtest(O2, C2, make_target(C2), reb, 0.0)
    assert (w1.iloc[0] == r2.weights.iloc[0]).all()
    assert np.allclose(r1.daily_returns.iloc[:20], r2.daily_returns.iloc[:20])


def test_drift_mode_buy_and_hold():
    O, C = _prices(seed=5)
    res = run_rebalance_backtest(O, C, lambda i: {"A": 0.5, "B": 0.5}, [1], 0.0, weight_mode="drift")
    # buy 50/50 at open of day 1 and hold: equity at end = average of the two open-to-final-close growths
    eq_end = res.equity.iloc[-1]
    expected = 0.5 * C["A"].iloc[-1] / O["A"].iloc[1] + 0.5 * C["B"].iloc[-1] / O["B"].iloc[1]
    assert eq_end == pytest.approx(expected)


def test_schedule_indices():
    idx = pd.bdate_range("2020-01-01", periods=100)
    s = schedule_indices(100, 10, 21)
    assert s[:3] == [10, 31, 52]
    s2 = schedule_indices(100, 10, 21, idx, "2020-03-01")
    assert all(idx[i] >= pd.Timestamp("2020-03-01") for i in s2)
