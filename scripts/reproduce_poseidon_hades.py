#!/usr/bin/env python3
"""Reproduce Poseidon S3 and Hades low-vol ETF rotation through the shared harness.

Writes results/reproduction_poseidon_hades.json.

    python scripts/reproduce_poseidon_hades.py --offline
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from council_quant import metrics as M  # noqa: E402
from council_quant.backtest import slice_trades  # noqa: E402
from council_quant.data import CachedLoader  # noqa: E402
from council_quant.seeds import set_seeds  # noqa: E402
from council_quant.strategies.hades_lowvol_etf import HadesLowVol  # noqa: E402
from council_quant.strategies.poseidon_s3_sector_dm import PoseidonS3  # noqa: E402

SPECS = {
    "poseidon_s3": {
        "model": PoseidonS3,
        "periods": {"IS": ("2006-01-01", "2017-12-31"), "OOS": ("2018-01-01", "2026-12-28"),
                    "REC": ("2024-01-01", "2026-12-28")},
        "n_trials_researcher": 6,
        "n_trials_realistic": 30,
        "spy_start": "2005-01-03",
    },
    "hades_lowvol": {
        "model": HadesLowVol,
        "periods": {"IS": ("2008-01-01", "2018-12-31"), "OOS": ("2019-01-01", "2026-12-28"),
                    "REC": ("2024-01-01", "2026-12-28"), "L2Y": ("2024-12-29", "2026-12-28")},
        "n_trials_researcher": 6,
        "n_trials_realistic": 29,
        "spy_start": "2006-01-03",
    },
}


def period_metrics(returns, trades, turnover, start, end, n_trials):
    r = returns.loc[start:end]
    m = M.summary_metrics(r, n_trials=n_trials, turnover=turnover)
    ts = M.trade_stats(slice_trades(trades, start, end))
    m.update({"trades": ts["n"], "win_rate": ts["win_rate"], "expectancy": ts["expectancy"],
              "profit_factor": ts["profit_factor"]})
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--label", default="yfinance")
    a = ap.parse_args()
    set_seeds()
    loader = CachedLoader(cache_dir=a.cache_dir, offline=a.offline)
    report = {"data_source": a.label, "strategies": {}}
    for key, spec in SPECS.items():
        model = spec["model"](loader)
        res = model.backtest()
        drift = model.backtest(weight_mode="drift")
        periods = {}
        spy = loader.load("SPY", spec["spy_start"], "2026-12-28")["Close"].pct_change().fillna(0.0)
        bench = {}
        for p, (s, e) in spec["periods"].items():
            m = period_metrics(res.daily_returns, res.trades, res.turnover, s, e, spec["n_trials_researcher"])
            r = res.daily_returns.loc[s:e]
            m["dsr_realistic_trials"] = M.deflated_sharpe_ratio(r, n_trials=spec["n_trials_realistic"])["dsr"]
            m["n_trials_realistic"] = spec["n_trials_realistic"]
            dm = period_metrics(drift.daily_returns, drift.trades, drift.turnover, s, e, spec["n_trials_researcher"])
            m["drift_cagr"] = dm["cagr"]
            m["drift_sharpe"] = dm["sharpe"]
            periods[p] = m
            bench[p] = M.summary_metrics(spy.loc[s:e])
        report["strategies"][key] = {
            "periods": periods,
            "benchmark_spy": bench,
            "n_trials_researcher": spec["n_trials_researcher"],
            "n_trials_realistic": spec["n_trials_realistic"],
            "signal": model.signal_asof(),
            "last_rebalance": str(res.rebalance_dates[-1].date()),
        }
        print(key)
        for p, m in periods.items():
            b = bench[p]
            print(f"  {p}: CAGR {m['cagr']:.2%} Sharpe {m['sharpe']:.3f} MDD {m['max_drawdown']:.2%} "
                  f"PSR {m['psr']:.3f} DSR {m['dsr']:.3f} DSR-real {m['dsr_realistic_trials']:.3f} "
                  f"| SPY {b['cagr']:.2%} {b['sharpe']:.3f} {b['max_drawdown']:.2%}")
    out = ROOT / "results" / "reproduction_poseidon_hades.json"
    out.write_text(json.dumps(report, indent=2, default=str) + "\n")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
