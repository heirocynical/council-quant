#!/usr/bin/env python3
"""Build results/results_table.md: S4, S8 and SPY side by side for IS / OOS / recent periods."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = {"s4": "S4 Multi-factor stocks", "s8": "S8 Walk-forward LightGBM ETFs", "spy": "SPY buy & hold"}
PERIOD_NAMES = {"IS": "In-sample", "OOS": "Out-of-sample 2020-2026", "REC": "Recent 2024-2026"}


def f_pct(x):
    return "-" if x is None else f"{x * 100:.2f}%"


def f_num(x):
    return "-" if x is None else f"{x:.2f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="snapshot", help="reproduction label (snapshot = frozen Zeus CSVs)")
    a = ap.parse_args()
    d = json.loads((ROOT / "results" / f"reproduction_{a.label}.json").read_text())
    lines = [f"# Results vs SPY benchmark (data: {a.label})", "",
             "Net of transaction costs. Sharpe/Sortino annualised (252), risk-free rate 0. DSR = deflated Sharpe ratio "
             "with n_trials = 9 using the sampling-variance convention; DSR* uses the cross-trial variance of the "
             "OOS Sharpes of the 10 Zeus variants instead.", ""]
    for p in ("IS", "OOS", "REC"):
        lines += [f"## {PERIOD_NAMES[p]}", "",
                  "| Strategy | CAGR | Sharpe | Sortino | Max DD | PSR | DSR | DSR* | Trades | Win rate | Profit factor |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for k in ("s4", "s8"):
            m = d["strategies"][k]["fixed_weight_convention"][p]
            lines.append(f"| {NAMES[k]} | {f_pct(m['cagr'])} | {f_num(m['sharpe'])} | {f_num(m['sortino'])} | "
                         f"{f_pct(m['max_drawdown'])} | {f_pct(m['psr'])} | {f_pct(m['dsr'])} | "
                         f"{f_pct(m.get('dsr_trial_variance'))} | {m['trades']} | {f_pct(m['win_rate'])} | "
                         f"{f_num(m['profit_factor'])} |")
        m = d["benchmark_spy"][p]
        lines.append(f"| {NAMES['spy']} | {f_pct(m['cagr'])} | {f_num(m['sharpe'])} | {f_num(m['sortino'])} | "
                     f"{f_pct(m['max_drawdown'])} | {f_pct(m['psr'])} | - | - | - | - | - |")
        lines.append("")
    (ROOT / "results" / "results_table.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
