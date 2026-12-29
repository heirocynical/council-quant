#!/usr/bin/env python3
"""Download the daily OHLCV data used by the council strategies into the local (git-ignored) cache.

Examples
--------
    python scripts/download_data.py                      # yfinance -> .cache/prices (frozen research window)
    python scripts/download_data.py --end 2026-12-28
    python scripts/download_data.py --snapshot-dir DIR   # seed cache from frozen CSV snapshots instead

``--snapshot-dir`` expects files named ``<TICKER>.csv`` (indices as ``IDX_<NAME>.csv``), searched in
DIR and, for the Zeus layout, DIR/../ is not used: pass each directory with repeated flags.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from council_quant.data import CachedLoader  # noqa: E402
from council_quant.seeds import set_seeds  # noqa: E402
from council_quant.strategies.common import DATA_END, DATA_START  # noqa: E402
from council_quant.strategies.s4_multifactor import STOCKS  # noqa: E402
from council_quant.strategies.s8_lgbm_etf import ETFS  # noqa: E402

ALL_TICKERS = sorted(set(STOCKS + ETFS + ["SPY", "SHY", "^VIX", "^VIX3M"]))


def find_snapshot(dirs: list[str], ticker: str) -> str | None:
    fname = ticker.replace("^", "IDX_") + ".csv"
    for d in dirs:
        p = os.path.join(d, fname)
        if os.path.exists(p):
            return p
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default=DATA_START)
    ap.add_argument("--end", default=DATA_END, help="inclusive end date (default: frozen research end)")
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--refresh", action="store_true", help="re-download even if cached")
    ap.add_argument("--snapshot-dir", action="append", default=[],
                    help="seed the cache from CSV snapshots in this directory (repeatable; first match wins)")
    ap.add_argument("--tickers", nargs="*", default=None)
    a = ap.parse_args()
    set_seeds()
    loader = CachedLoader(cache_dir=a.cache_dir)
    tickers = a.tickers or ALL_TICKERS
    ok, fail = 0, []
    for t in tickers:
        try:
            if a.snapshot_dir:
                p = find_snapshot(a.snapshot_dir, t)
                if p is None:
                    raise FileNotFoundError(f"no snapshot CSV for {t}")
                loader.seed_from_csv(t, p, a.start, a.end)
                n = len(loader.load(t, a.start, a.end))
            else:
                n = len(loader.load(t, a.start, a.end, refresh=a.refresh))
            ok += 1
            print(f"OK   {t:6s} {n:5d} rows")
        except Exception as e:  # noqa: BLE001
            fail.append(t)
            print(f"FAIL {t:6s} {e}")
    print(f"\n{ok} ok, {len(fail)} failed. Cache: {loader.cache_dir}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
