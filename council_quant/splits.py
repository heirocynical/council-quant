"""Train/test and walk-forward split helpers with optional purge gaps.

All splits are positional ranges over a sorted DatetimeIndex and guarantee
``max(train) < min(test)`` with at least ``purge`` observations between them, so a
label that looks ``purge`` bars ahead from the end of training cannot overlap the
test window.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Split:
    train_idx: np.ndarray  # positional indices into the calendar
    test_idx: np.ndarray
    label: str = ""

    def train_dates(self, calendar: pd.DatetimeIndex) -> pd.DatetimeIndex:
        return calendar[self.train_idx]

    def test_dates(self, calendar: pd.DatetimeIndex) -> pd.DatetimeIndex:
        return calendar[self.test_idx]


def train_test_split(calendar: pd.DatetimeIndex, test_start, purge: int = 0,
                     train_start=None) -> Split:
    """Single split: train = dates < test_start (minus ``purge`` bars before test_start)."""
    calendar = pd.DatetimeIndex(calendar)
    test_start = pd.Timestamp(test_start)
    first_test = int(calendar.searchsorted(test_start, side="left"))
    train_end = first_test - purge  # exclusive
    first_train = 0 if train_start is None else int(calendar.searchsorted(pd.Timestamp(train_start), side="left"))
    train_idx = np.arange(first_train, max(train_end, first_train))
    test_idx = np.arange(first_test, len(calendar))
    s = Split(train_idx, test_idx, label=f"train<{test_start.date()}|test>={test_start.date()}")
    assert_no_leakage(s, calendar, purge)
    return s


def walk_forward_splits(calendar: pd.DatetimeIndex, first_test_start, test_periods: str = "YS",
                        purge: int = 0, expanding: bool = True, train_bars: int | None = None,
                        train_start=None, last_test_end=None) -> list[Split]:
    """Walk-forward splits with test windows starting at ``first_test_start`` and stepping
    by ``test_periods`` (pandas offset alias, default yearly 'YS').

    expanding=True: training uses everything from ``train_start`` up to the purge gap.
    expanding=False: rolling training window of ``train_bars`` bars.
    """
    calendar = pd.DatetimeIndex(calendar)
    end = pd.Timestamp(last_test_end) if last_test_end is not None else calendar[-1]
    starts = [pd.Timestamp(first_test_start)]
    starts += [d for d in pd.date_range(pd.Timestamp(first_test_start), end, freq=test_periods)
               if d > pd.Timestamp(first_test_start)]
    starts = sorted(set(starts))
    base_train = 0 if train_start is None else int(calendar.searchsorted(pd.Timestamp(train_start), side="left"))
    out: list[Split] = []
    for k, ts in enumerate(starts):
        a = int(calendar.searchsorted(ts, side="left"))
        if a >= len(calendar) or ts > end:
            break
        b = int(calendar.searchsorted(starts[k + 1], side="left")) if k + 1 < len(starts) else len(calendar)
        b = min(b, int(calendar.searchsorted(end, side="right")))
        train_end = a - purge
        if expanding:
            t0 = base_train
        else:
            if train_bars is None:
                raise ValueError("rolling walk-forward needs train_bars")
            t0 = max(base_train, train_end - train_bars)
        tr = np.arange(t0, max(train_end, t0))
        te = np.arange(a, b)
        if len(te) == 0:
            continue
        s = Split(tr, te, label=f"test_{calendar[a].date()}_{calendar[b-1].date()}")
        assert_no_leakage(s, calendar, purge)
        out.append(s)
    return out


def assert_no_leakage(split: Split, calendar: pd.DatetimeIndex, purge: int = 0) -> None:
    if len(split.train_idx) == 0 or len(split.test_idx) == 0:
        return
    if split.train_idx.max() >= split.test_idx.min():
        raise AssertionError("training indices overlap or follow test indices")
    gap = int(split.test_idx.min() - split.train_idx.max() - 1)
    if gap < purge:
        raise AssertionError(f"purge gap {gap} < required {purge}")
    if calendar[split.train_idx.max()] >= calendar[split.test_idx.min()]:
        raise AssertionError("training dates not strictly before test dates")
