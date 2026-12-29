#!/usr/bin/env python3
"""Reproduce S4 and S8 through the shared harness and compare with Zeus's reported numbers.

Writes results/reproduction.json, results/results_table.md and (optionally) daily return CSVs
under results/series/ (git-ignored) for the chart script.

    python scripts/reproduce.py                 # uses the local cache (downloads if missing)
    python scripts/reproduce.py --offline       # cached data only
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from council_quant.data import CachedLoader  # noqa: E402
from council_quant.evaluation import run_all, zeus_pass_check  # noqa: E402
from council_quant.seeds import set_seeds  # noqa: E402

# Zeus's reported figures (README.md + results/*.json). DSR as reported by Zeus.
ZEUS = {
    "s4": {
        "IS": {"cagr": 0.1267, "max_drawdown": -0.2152, "sharpe": 0.91, "trades": 108, "win_rate": 0.704, "profit_factor": 2.32},
        "OOS": {"cagr": 0.1161, "max_drawdown": -0.2874, "sharpe": 0.68, "trades": 82, "win_rate": 0.598,
                "profit_factor": 1.77, "dsr_readme": 0.618, "dsr_json_n7": 0.6593},
        "REC": {"cagr": 0.0843, "max_drawdown": -0.1984, "sharpe": 0.63, "trades": 34, "win_rate": 0.588, "profit_factor": 1.47},
    },
    "s8": {
        "IS": {"cagr": 0.0391, "max_drawdown": -0.0308, "sharpe": 0.96, "trades": 60, "win_rate": 0.600, "profit_factor": 8.38},
        "OOS": {"cagr": 0.1159, "max_drawdown": -0.2922, "sharpe": 0.68, "trades": 82, "win_rate": 0.634,
                "profit_factor": 2.74, "dsr_readme": 0.616},
        "REC": {"cagr": 0.0377, "max_drawdown": -0.1595, "sharpe": 0.32, "trades": 34, "win_rate": 0.735, "profit_factor": 5.38},
    },
    "spy": {
        "IS": {"cagr": 0.1327, "max_drawdown": -0.1935, "sharpe": 0.94},
        "OOS": {"cagr": 0.1422, "max_drawdown": -0.3372, "sharpe": 0.76},
        "REC": {"cagr": 0.1728, "sharpe": 1.07},
    },
}
# OOS Sharpe of the 10 Zeus variants (results/summary_table.csv), used for a trial-variance DSR.
ZEUS_TRIAL_SHARPES_OOS = [0.68, 0.68, 0.39, 0.28, -1.26, 0.34, 0.11, 0.15, 0.09, 0.34]


def pct(x):
    return "n/a" if x is None else f"{x * 100:.2f}%"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--label", default="yfinance", help="label for the data source in outputs")
    a = ap.parse_args()
    set_seeds()
    loader = CachedLoader(cache_dir=a.cache_dir, offline=a.offline)
    runs = run_all(loader, trial_sharpes_annual=ZEUS_TRIAL_SHARPES_OOS)

    report = {"data_source": a.label, "strategies": {}, "benchmark_spy": runs["spy"]}
    rows = ["| Strategy | Period | Metric | Zeus reported | Reproduced (harness) | Difference |",
            "|---|---|---|---:|---:|---:|"]
    for k in ("s4", "s8"):
        m = runs[k]["metrics"]
        ok, failed = zeus_pass_check(m["OOS"], m["REC"])
        report["strategies"][k] = {"fixed_weight_convention": m, "drift_weight_convention": runs[k]["drift_metrics"],
                                   "zeus_pass_criteria_met": ok, "zeus_pass_criteria_failed": failed,
                                   "latest_signal": runs[k]["model"].latest_signal()}
        for p in ("IS", "OOS", "REC"):
            for metric in ("cagr", "max_drawdown", "sharpe", "trades", "win_rate", "profit_factor"):
                z = ZEUS[k][p].get(metric)
                v = m[p][metric]
                if metric in ("cagr", "max_drawdown", "win_rate"):
                    zs, vs, ds = pct(z), pct(v), ("n/a" if z is None else f"{(v - z) * 100:+.2f} pp")
                elif metric == "trades":
                    zs, vs, ds = str(z), str(v), f"{v - z:+d}"
                else:
                    zs, vs, ds = f"{z:.2f}", f"{v:.2f}", f"{v - z:+.2f}"
                rows.append(f"| {k.upper()} | {p} | {metric} | {zs} | {vs} | {ds} |")
            if p == "OOS":
                rows.append(f"| {k.upper()} | OOS | DSR (n=9, sampling-variance convention) | "
                            f"{pct(ZEUS[k][p]['dsr_readme'])} (README) | {pct(m[p]['dsr'])} | |")
                rows.append(f"| {k.upper()} | OOS | DSR (trial-variance across 10 Zeus variants) | | "
                            f"{pct(m[p]['dsr_trial_variance'])} | |")
                rows.append(f"| {k.upper()} | OOS | PSR (vs 0) | | {pct(m[p]['psr'])} | |")
    for p in ("IS", "OOS", "REC"):
        for metric in ("cagr", "max_drawdown", "sharpe"):
            z = ZEUS["spy"][p].get(metric)
            v = runs["spy"][p][metric]
            if z is None:
                continue
            if metric == "sharpe":
                rows.append(f"| SPY | {p} | {metric} | {z:.2f} | {v:.2f} | {v - z:+.2f} |")
            else:
                rows.append(f"| SPY | {p} | {metric} | {pct(z)} | {pct(v)} | {(v - z) * 100:+.2f} pp |")

    outdir = ROOT / "results"
    outdir.mkdir(exist_ok=True)
    (outdir / f"reproduction_{a.label}.json").write_text(json.dumps(report, indent=2, default=str))
    (outdir / f"comparison_{a.label}.md").write_text("\n".join(rows) + "\n")
    series = outdir / "series"
    series.mkdir(exist_ok=True)
    for k in ("s4", "s8"):
        runs[k]["result"].daily_returns.loc["2011":].to_csv(series / f"{k}_{a.label}.csv")
        runs[k]["drift_result"].daily_returns.loc["2011":].to_csv(series / f"{k}_{a.label}_drift.csv")
    runs["spy_returns"].loc["2011":].to_csv(series / f"spy_{a.label}.csv")
    print("\n".join(rows))
    for k in ("s4", "s8"):
        s = report["strategies"][k]
        print(f"\n{k.upper()} Zeus PASS criteria met: {s['zeus_pass_criteria_met']} {s['zeus_pass_criteria_failed']}")
        print("  drift-weight OOS:", {x: round(s["drift_weight_convention"]["OOS"][x], 4)
                                     for x in ("cagr", "sharpe", "max_drawdown", "dsr")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
