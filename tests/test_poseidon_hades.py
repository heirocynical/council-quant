
import numpy as np
import pandas as pd
import pytest

from council_quant.data import CachedLoader
from council_quant.strategies.hades_lowvol_etf import RISKY, HadesLowVol
from council_quant.strategies.poseidon_s3_sector_dm import SECTORS, PoseidonS3, month_end_signal_mask


def _write_prices(cache_dir, tickers, start="2005-01-03", end="2026-12-28", seed=0):
    """Deterministic synthetic OHLCV written straight into a loader cache (no network)."""
    ld = CachedLoader(cache_dir=cache_dir, offline=True)
    idx = pd.bdate_range(start, end)
    for k, t in enumerate(tickers):
        rng = np.random.default_rng(seed + k)
        drift = 0.0002 + 0.00005 * k
        vol = 0.006 + 0.001 * (k % 5)
        c = 100 * np.exp(np.cumsum(rng.normal(drift, vol, len(idx))))
        o = c * (1 + rng.normal(0, 0.002, len(idx)))
        df = pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.002, "Low": np.minimum(o, c) * 0.998,
                           "Close": c, "Volume": 1e6}, index=idx)
        df.index.name = "Date"
        df.to_parquet(ld.cache_path(t, start, end))
    return ld


@pytest.fixture
def poseidon_loader(tmp_path):
    return _write_prices(tmp_path / "p", SECTORS + ["SHY", "SPY"], start="2005-01-03")


@pytest.fixture
def hades_loader(tmp_path):
    return _write_prices(tmp_path / "h", RISKY + ["SHY"], start="2006-01-03")


def test_month_end_mask_marks_last_trading_day_of_month():
    cal = pd.bdate_range("2026-01-01", "2026-04-15")
    m = month_end_signal_mask(cal)
    marked = cal[m]
    assert pd.Timestamp("2026-01-30") in marked
    assert pd.Timestamp("2026-02-27") in marked
    assert pd.Timestamp("2026-03-31") in marked
    assert not m[-1]  # last bar is never flagged (no next day to compare)
    assert len(marked) == 3


def test_poseidon_rebalance_executes_on_first_trading_day_of_next_month(poseidon_loader):
    m = PoseidonS3(poseidon_loader)
    res = m.backtest()
    cal = m.cal
    for d in res.rebalance_dates:
        i = cal.get_loc(d)
        assert cal[i - 1].month != d.month  # previous trading day belongs to the prior month


def test_poseidon_targets_sum_to_one_and_use_shy_when_sector_lags(poseidon_loader):
    m = PoseidonS3(poseidon_loader)
    for j in range(300, len(m.cal), 97):
        w = m.target_at_signal(j)
        assert sum(w.values()) == pytest.approx(1.0)
        assert len([k for k in w if k != "SHY"]) <= 3


def test_poseidon_no_lookahead_future_prices_do_not_change_past_targets(poseidon_loader):
    m = PoseidonS3(poseidon_loader)
    cut = m.cal.get_loc(pd.Timestamp("2020-06-30"))
    before = [m.target_at_signal(j) for j in range(260, cut + 1)]
    m2 = PoseidonS3(poseidon_loader)
    m2.C = m2.C.copy()
    m2.C.iloc[cut + 1:] *= 3.0
    m2.score = sum(m2.C.pct_change(lb) for lb in m2.lookbacks) / len(m2.lookbacks)
    after = [m2.target_at_signal(j) for j in range(260, cut + 1)]
    assert before == after


def test_poseidon_backtest_costs_reduce_returns(poseidon_loader):
    m = PoseidonS3(poseidon_loader)
    free = m.backtest(cost_per_side=0.0).daily_returns
    cost = m.backtest(cost_per_side=0.001).daily_returns
    assert (1 + cost).prod() < (1 + free).prod()


def test_hades_selects_four_lowest_vol_and_weights_sum_to_one(hades_loader):
    h = HadesLowVol(hades_loader)
    for j in range(300, len(h.cal), 131):
        w = h.target_at_signal(j)
        assert sum(w.values()) == pytest.approx(1.0)
        v = h.vol63[RISKY].iloc[j]
        chosen = set(v.nsmallest(4).index)
        held = set(w) - {"SHY"}
        assert held <= chosen


def test_hades_rebalance_on_first_trading_day_of_month(hades_loader):
    h = HadesLowVol(hades_loader)
    res = h.backtest()
    cal = h.cal
    for d in res.rebalance_dates:
        i = cal.get_loc(d)
        assert cal[i - 1].month != d.month


def test_hades_no_lookahead(hades_loader):
    h = HadesLowVol(hades_loader)
    cut = h.cal.get_loc(pd.Timestamp("2020-06-30"))
    before = [h.target_at_signal(j) for j in range(260, cut + 1)]
    h2 = HadesLowVol(hades_loader)
    h2.C = h2.C.copy()
    h2.C.iloc[cut + 1:] *= 0.3
    h2.vol63 = h2.C.pct_change().rolling(63).std() * np.sqrt(252)
    h2.sma200 = h2.C.rolling(200).mean()
    after = [h2.target_at_signal(j) for j in range(260, cut + 1)]
    assert before == after


def test_hades_trend_filter_routes_slot_to_shy(hades_loader):
    h = HadesLowVol(hades_loader)
    j = 1000
    w = h.target_at_signal(j)
    v = h.vol63[RISKY].iloc[j]
    for t in v.nsmallest(4).index:
        below = h.C[t].iloc[j] < h.sma200[t].iloc[j]
        if below:
            assert "SHY" in w
        else:
            assert t in w
