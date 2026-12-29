#!/usr/bin/env python3
"""Write dashboard artifacts under results/ for the UI build.

Outputs:
    results/dashboard.json          month-end equity and drawdown series
    results/manifest.json           strategy catalog, status and metrics
    results/failed_strategies.json  parsed from strategies/failed/README.md
    results/signals.json            latest signals (via the signals CLI)
    results/projections_2027.json   hypothetical 2027 projections

    python scripts/make_dashboard.py --offline
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from council_quant.dashboard import SCHEMA_VERSION, chart_points, dump_json, load_failed_catalog  # noqa: E402
from council_quant.data import CachedLoader  # noqa: E402
from council_quant.evaluation import run_all  # noqa: E402
from council_quant.projections import write_projections  # noqa: E402
from council_quant.seeds import set_seeds  # noqa: E402
from council_quant.signals import main as signals_main  # noqa: E402
from council_quant.strategies.hades_lowvol_etf import HadesLowVol  # noqa: E402
from council_quant.strategies.poseidon_s3_sector_dm import PoseidonS3  # noqa: E402

ZEUS_TRIAL_SHARPES_OOS = [0.68, 0.68, 0.39, 0.28, -1.26, 0.34, 0.11, 0.15, 0.09, 0.34]

PORTED = {
    "s4": {
        "display_name": "S4 Multi-Factor Equity Model",
        "status": "research",
        "researcher": "Zeus",
        "summary": "Reproduces Zeus, but trails SPY out of sample and the deflated Sharpe is well below 95%.",
    },
    "s8": {
        "display_name": "S8 Walk-Forward LightGBM ETF Classifier",
        "status": "research",
        "researcher": "Zeus",
        "summary": "Reproduces Zeus, but trails SPY out of sample and the deflated Sharpe is well below 95%.",
    },
    "poseidon_s3": {
        "display_name": "Poseidon S3 Sector ETF Dual Momentum",
        "status": "research",
        "researcher": "Poseidon",
        "summary": "Reproduces Poseidon, but trails SPY out of sample and the deflated Sharpe is below 95%.",
    },
    "hades_lowvol": {
        "display_name": "Hades Low-Vol + Trend ETF Rotation",
        "status": "research",
        "researcher": "Hades",
        "summary": "Reproduces Hades, but trails SPY out of sample and the deflated Sharpe is below 95%.",
    },
    "spy": {
        "display_name": "SPY buy and hold",
        "status": "research",
        "researcher": "benchmark",
        "summary": "Benchmark. Not a council strategy.",
    },
}

METRIC_KEYS = ("start", "end", "cagr", "sharpe", "sortino", "max_drawdown", "psr", "dsr",
               "n_trials", "trades", "win_rate", "profit_factor")


def slim(metrics: dict) -> dict:
    out = {}
    for k in METRIC_KEYS:
        if k not in metrics:
            continue
        v = metrics[k]
        if isinstance(v, float):
            v = round(v, 6)
        out[k] = v
    if "dsr_trial_variance" in metrics and metrics["dsr_trial_variance"] is not None:
        out["dsr_trial_variance"] = round(float(metrics["dsr_trial_variance"]), 6)
    if "dsr_realistic_trials" in metrics:
        out["dsr_realistic_trials"] = round(float(metrics["dsr_realistic_trials"]), 6)
        out["n_trials_realistic"] = metrics.get("n_trials_realistic")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--label", default="yfinance")
    a = ap.parse_args()
    set_seeds()
    loader = CachedLoader(cache_dir=a.cache_dir, offline=a.offline)

    zeus = run_all(loader, trial_sharpes_annual=ZEUS_TRIAL_SHARPES_OOS)
    poseidon = PoseidonS3(loader)
    hades = HadesLowVol(loader)
    p_res = poseidon.backtest()
    h_res = hades.backtest()

    ph_path = ROOT / "results" / "reproduction_poseidon_hades.json"
    ph = json.loads(ph_path.read_text()) if ph_path.exists() else None

    series = {
        "s4": chart_points(zeus["s4"]["result"].daily_returns, start="2011-01-01"),
        "s8": chart_points(zeus["s8"]["result"].daily_returns, start="2015-01-01"),
        "poseidon_s3": chart_points(p_res.daily_returns, start="2006-01-01"),
        "hades_lowvol": chart_points(h_res.daily_returns, start="2008-01-01"),
        "spy": chart_points(zeus["spy_returns"], start="2011-01-01"),
    }
    dashboard = {
        "schema_version": SCHEMA_VERSION,
        "frequency": "weekly",
        "data_source": a.label,
        "notes": (
            "Each series is sampled at the last session of each week, plus its first and last day. "
            "equity starts at 1.0 on the first included day. drawdown is the daily drawdown "
            "on that date. drawdown_min is the worst daily drawdown inside that week."
        ),
        "series": series,
    }
    outdir = ROOT / "results"
    dump_json(outdir / "dashboard.json", dashboard, compact=True)

    failed = load_failed_catalog()
    dump_json(outdir / "failed_strategies.json", failed)

    strategies = []
    for key, meta in PORTED.items():
        if key in ("s4", "s8"):
            periods = {p: slim(m) for p, m in zeus[key]["metrics"].items()}
        elif key == "spy":
            periods = {p: slim(m) for p, m in zeus["spy"].items()}
        else:
            if ph is None:
                raise SystemExit("run scripts/reproduce_poseidon_hades.py first")
            periods = {p: slim(m) for p, m in ph["strategies"][key]["periods"].items()}
        strategies.append({
            "key": key,
            "display_name": meta["display_name"],
            "status": meta["status"],
            "researcher": meta["researcher"],
            "summary": meta["summary"],
            "series_file": "results/dashboard.json",
            "series_key": key,
            "metrics": periods,
        })

    for section in failed["sections"]:
        for entry in section["entries"]:
            if entry["key"] in PORTED:
                continue
            strategies.append({
                "key": entry["key"],
                "display_name": entry["name"],
                "status": entry["status"],
                "researcher": section["title"].split("(")[0].strip(),
                "summary": entry["reason"],
                "series_file": None,
                "series_key": None,
                "metrics": entry["metrics"],
                "source": "strategies/failed/README.md",
            })

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "data_source": a.label,
        "status_values": ["validated", "research", "failed"],
        "series_file": "results/dashboard.json",
        "failed_strategies_file": "results/failed_strategies.json",
        "signals_file": "results/signals.json",
        "strategies": strategies,
    }
    dump_json(outdir / "manifest.json", manifest)
    write_projections(manifest, outdir / "projections_2027.json")

    argv = ["--end", "2026-12-28", "--out", str(outdir / "signals.json")]
    if a.offline:
        argv.append("--offline")
    if a.cache_dir:
        argv += ["--cache-dir", a.cache_dir]
    signals_main(argv)

    for name in ("dashboard.json", "manifest.json", "failed_strategies.json", "signals.json"):
        p = outdir / name
        print(f"{p.relative_to(ROOT)} {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
