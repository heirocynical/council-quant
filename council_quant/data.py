"""Cached, deterministic daily OHLCV loader backed by yfinance.

* ``start`` and ``end`` are explicit and *inclusive*; yfinance's ``end`` is exclusive,
  so the downloader requests ``end + 1 day``. Explicit dates keep results reproducible.
* Each (ticker, start, end, auto_adjust) request is cached as parquet under a
  git-ignored cache directory (default ``<repo>/.cache/prices`` or ``$COUNCIL_QUANT_CACHE``).
* ``offline=True`` never touches the network (raises if the cache entry is missing).
* ``seed_from_csv`` can populate the cache from a frozen CSV snapshot.
"""
from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
OHLCV = ["Open", "High", "Low", "Close", "Volume"]


def default_cache_dir() -> Path:
    env = os.environ.get("COUNCIL_QUANT_CACHE")
    return Path(env) if env else REPO_ROOT / ".cache" / "prices"


def _norm_date(d) -> pd.Timestamp:
    return pd.Timestamp(d).normalize()


def _cache_name(ticker: str, start: pd.Timestamp, end: pd.Timestamp, auto_adjust: bool) -> str:
    safe = ticker.replace("^", "IDX_").replace("/", "_").replace("=", "_")
    key = f"{ticker}|{start.date()}|{end.date()}|{int(auto_adjust)}"
    h = hashlib.sha1(key.encode()).hexdigest()[:10]
    return f"{safe}_{start.date()}_{end.date()}_{'adj' if auto_adjust else 'raw'}_{h}.parquet"


def _yf_download(ticker: str, start: pd.Timestamp, end: pd.Timestamp, auto_adjust: bool) -> pd.DataFrame:
    import yfinance as yf

    return yf.download(
        ticker,
        start=str(start.date()),
        end=str((end + pd.Timedelta(days=1)).date()),
        auto_adjust=auto_adjust,
        progress=False,
        multi_level_index=False,
    )


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        lvls = [i for i in range(df.columns.nlevels)
                if df.columns.get_level_values(i).isin(OHLCV + ["Adj Close"]).any()]
        df = df.copy()
        df.columns = df.columns.get_level_values(lvls[0] if lvls else 0)
    df = df.rename(columns={c: str(c).strip().title() for c in df.columns})
    cols = [c for c in OHLCV if c in df.columns]
    out = df[cols].astype(float).copy()
    idx = pd.to_datetime(out.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    out.index = idx.normalize()
    out.index.name = "Date"
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


class CachedLoader:
    def __init__(
        self,
        cache_dir: str | Path | None = None,
        downloader: Callable[[str, pd.Timestamp, pd.Timestamp, bool], pd.DataFrame] | None = None,
        offline: bool = False,
    ):
        self.cache_dir = Path(cache_dir) if cache_dir else default_cache_dir()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.downloader = downloader or _yf_download
        self.offline = offline
        self.n_downloads = 0
        self.n_cache_hits = 0

    def cache_path(self, ticker: str, start, end, auto_adjust: bool = True) -> Path:
        return self.cache_dir / _cache_name(ticker, _norm_date(start), _norm_date(end), auto_adjust)

    def load(self, ticker: str, start, end, auto_adjust: bool = True, refresh: bool = False) -> pd.DataFrame:
        start, end = _norm_date(start), _norm_date(end)
        if end < start:
            raise ValueError(f"end {end.date()} is before start {start.date()}")
        path = self.cache_path(ticker, start, end, auto_adjust)
        if path.exists() and not refresh:
            df = pd.read_parquet(path)
            df.index = pd.to_datetime(df.index)
            self.n_cache_hits += 1
            return df.loc[start:end]
        if self.offline:
            raise FileNotFoundError(f"offline=True and no cache for {ticker} {start.date()}..{end.date()} at {path}")
        raw = self.downloader(ticker, start, end, auto_adjust)
        self.n_downloads += 1
        if raw is None or len(raw) == 0:
            raise RuntimeError(f"no data returned for {ticker} {start.date()}..{end.date()}")
        df = normalize_ohlcv(raw).loc[start:end]
        df.to_parquet(path)
        return df

    def load_many(self, tickers: Iterable[str], start, end, auto_adjust: bool = True,
                  refresh: bool = False) -> dict[str, pd.DataFrame]:
        return {t: self.load(t, start, end, auto_adjust=auto_adjust, refresh=refresh) for t in tickers}

    def seed_from_csv(self, ticker: str, csv_path: str | Path, start, end, auto_adjust: bool = True) -> Path:
        """Populate the cache from a local CSV snapshot (e.g. a researcher's frozen data)."""
        start, end = _norm_date(start), _norm_date(end)
        df = pd.read_csv(csv_path)
        date_col = "Date" if "Date" in df.columns else "date"
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        df = normalize_ohlcv(df).loc[start:end]
        path = self.cache_path(ticker, start, end, auto_adjust)
        df.to_parquet(path)
        return path


def align_to_calendar(df: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Reindex to a trading calendar and forward-fill (same convention as Zeus)."""
    return df.reindex(calendar).ffill()


def field_panel(data: dict[str, pd.DataFrame], field: str, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    return pd.DataFrame({t: align_to_calendar(df, calendar)[field] for t, df in data.items()}, index=calendar)
