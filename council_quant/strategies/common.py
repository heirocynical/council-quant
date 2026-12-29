"""Shared data assembly for the Zeus strategies (fixed research windows)."""
from __future__ import annotations

import pandas as pd

from ..data import CachedLoader, align_to_calendar

DATA_START = "2008-01-02"
CAL_START = "2010-01-04"
DATA_END = "2026-12-28"   # frozen research end date used by Zeus

IS_START, IS_END = "2011-01-01", "2019-12-31"
OOS_START, OOS_END = "2020-01-01", "2026-12-28"
REC_START = "2024-01-01"


def load_market(loader: CachedLoader, tickers, start=DATA_START, end=DATA_END) -> dict[str, pd.DataFrame]:
    return loader.load_many(list(dict.fromkeys(tickers)), start, end)


def spy_calendar(spy: pd.DataFrame, start=CAL_START, end=DATA_END) -> pd.DatetimeIndex:
    return spy.loc[start:end].index


def aligned(data: dict[str, pd.DataFrame], cal: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    return {t: align_to_calendar(df, cal) for t, df in data.items()}
