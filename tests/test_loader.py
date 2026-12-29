import numpy as np
import pandas as pd
import pytest

from council_quant.data import CachedLoader


def _fake_download_factory(counter):
    def dl(ticker, start, end, auto_adjust):
        counter.append((ticker, str(start.date()), str(end.date())))
        idx = pd.bdate_range(start, end)
        base = np.arange(len(idx), dtype=float) + 100
        return pd.DataFrame({"Open": base, "High": base + 1, "Low": base - 1, "Close": base + 0.5,
                             "Volume": 1000.0}, index=idx)
    return dl


def test_cache_hit_avoids_second_download(tmp_path):
    calls = []
    ld = CachedLoader(cache_dir=tmp_path, downloader=_fake_download_factory(calls))
    a = ld.load("SPY", "2020-01-01", "2020-03-31")
    b = ld.load("SPY", "2020-01-01", "2020-03-31")
    assert len(calls) == 1
    assert ld.n_cache_hits == 1
    pd.testing.assert_frame_equal(a, b, check_freq=False)
    assert list(tmp_path.glob("*.parquet"))


def test_cache_key_depends_on_date_range(tmp_path):
    calls = []
    ld = CachedLoader(cache_dir=tmp_path, downloader=_fake_download_factory(calls))
    ld.load("SPY", "2020-01-01", "2020-03-31")
    ld.load("SPY", "2020-01-01", "2020-04-30")
    assert len(calls) == 2
    assert ld.cache_path("SPY", "2020-01-01", "2020-03-31") != ld.cache_path("SPY", "2020-01-01", "2020-04-30")


def test_inclusive_end_date_and_sorted_index(tmp_path):
    ld = CachedLoader(cache_dir=tmp_path, downloader=_fake_download_factory([]))
    df = ld.load("SPY", "2020-01-01", "2020-01-10")
    assert df.index.min() >= pd.Timestamp("2020-01-01")
    assert df.index.max() <= pd.Timestamp("2020-01-10")
    assert df.index.is_monotonic_increasing
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]


def test_offline_without_cache_raises(tmp_path):
    ld = CachedLoader(cache_dir=tmp_path, downloader=_fake_download_factory([]), offline=True)
    with pytest.raises(FileNotFoundError):
        ld.load("SPY", "2020-01-01", "2020-01-10")


def test_refresh_redownloads(tmp_path):
    calls = []
    ld = CachedLoader(cache_dir=tmp_path, downloader=_fake_download_factory(calls))
    ld.load("QQQ", "2020-01-01", "2020-01-31")
    ld.load("QQQ", "2020-01-01", "2020-01-31", refresh=True)
    assert len(calls) == 2


def test_invalid_range(tmp_path):
    ld = CachedLoader(cache_dir=tmp_path, downloader=_fake_download_factory([]))
    with pytest.raises(ValueError):
        ld.load("SPY", "2020-02-01", "2020-01-01")


def test_seed_from_csv(tmp_path):
    csv = tmp_path / "spy.csv"
    pd.DataFrame({"date": ["2020-01-02", "2020-01-03"], "open": [1.0, 2.0], "high": [1, 2], "low": [1, 2],
                  "close": [1.5, 2.5], "volume": [10, 20]}).to_csv(csv, index=False)
    ld = CachedLoader(cache_dir=tmp_path / "c", downloader=_fake_download_factory([]), offline=True)
    ld.seed_from_csv("SPY", csv, "2020-01-01", "2020-01-31")
    df = ld.load("SPY", "2020-01-01", "2020-01-31")
    assert len(df) == 2 and df["Close"].iloc[1] == 2.5
