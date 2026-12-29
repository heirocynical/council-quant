import numpy as np
import pandas as pd
import pytest

from council_quant.splits import assert_no_leakage, train_test_split, walk_forward_splits

CAL = pd.bdate_range("2010-01-04", "2026-12-28")


def test_train_test_split_no_overlap_and_purge():
    s = train_test_split(CAL, "2020-01-01", purge=25)
    assert CAL[s.train_idx].max() < CAL[s.test_idx].min()
    assert s.test_idx.min() - s.train_idx.max() - 1 == 25
    assert CAL[s.test_idx].min() >= pd.Timestamp("2020-01-01")
    # the purged bars are in neither set
    assert len(set(s.train_idx) & set(s.test_idx)) == 0


def test_walk_forward_expanding_is_causal_and_purged():
    splits = walk_forward_splits(CAL, "2015-01-01", purge=25, train_start="2011-01-01")
    assert len(splits) == 12
    prev_train_len = 0
    for s in splits:
        assert_no_leakage(s, CAL, purge=25)
        assert s.test_idx.min() - s.train_idx.max() - 1 >= 25
        assert len(s.train_idx) > prev_train_len  # expanding
        prev_train_len = len(s.train_idx)
        assert CAL[s.train_idx].min() >= pd.Timestamp("2011-01-01")
    # test windows tile without overlap
    all_test = np.concatenate([s.test_idx for s in splits])
    assert len(all_test) == len(set(all_test))


def test_walk_forward_rolling_window_length():
    splits = walk_forward_splits(CAL, "2015-01-01", purge=5, expanding=False, train_bars=500)
    for s in splits:
        assert len(s.train_idx) <= 500
        assert_no_leakage(s, CAL, purge=5)


def test_leakage_detector_catches_overlap():
    from council_quant.splits import Split
    bad = Split(np.arange(0, 100), np.arange(90, 120))
    with pytest.raises(AssertionError):
        assert_no_leakage(bad, CAL)
    unpurged = Split(np.arange(0, 100), np.arange(100, 120))
    with pytest.raises(AssertionError):
        assert_no_leakage(unpurged, CAL, purge=10)


def test_label_horizon_does_not_cross_into_test():
    """A 21-day forward label computed at the last training bar must end before the test window."""
    horizon = 22  # S8 label uses open[t+22]
    s = train_test_split(CAL, "2020-01-01", purge=horizon + 1)
    assert s.train_idx.max() + horizon < s.test_idx.min()
