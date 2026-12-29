"""Signal runner CLI: print the latest model picks for the ported strategies.

    python -m council_quant.signals                 # both strategies, frozen research end date
    python -m council_quant.signals --strategy s4
    python -m council_quant.signals --end 2026-12-28 --json

Research only - not investment advice. This tool never places orders.
"""
from __future__ import annotations

import argparse
import json

from .data import CachedLoader
from .seeds import set_seeds
from .strategies.common import DATA_END
from .strategies.s4_multifactor import S4Model
from .strategies.s8_lgbm_etf import S8Model


def _fmt_w(w: dict) -> str:
    return ", ".join(f"{k} {v * 100:.1f}%" for k, v in w.items()) if w else "(none)"


def format_signal(sig: dict) -> str:
    lines = []
    if sig["strategy"] == "s4":
        lines.append(f"S4 Multi-Factor Equity Model - signal close {sig['signal_date']}")
        lines.append(f"  Regime: {sig['regime']} (SPY {sig['spy_close']:.2f} vs SMA200 {sig['spy_sma200']:.2f})")
        lines.append(f"  Model target from this close (execute next open): {_fmt_w(sig['weights'])}")
        lines.append("  Top scores: " + ", ".join(f"{k} {v:.3f}" for k, v in sig["ranking"][:7]))
    else:
        lines.append(f"S8 Walk-Forward LightGBM ETF Classifier - signal close {sig['signal_date']}")
        lines.append(f"  Model target from this close (execute next open): {_fmt_w(sig['weights'])}")
        lines.append("  Probabilities: " + ", ".join(f"{k} {v:.3f}" for k, v in sig["ranking"][:6]))
    lines.append(f"  Last scheduled rebalance (execution date): {sig['last_scheduled_rebalance']}"
                 f" -> held since then: {_fmt_w(sig['held_since_last_rebalance'] or {})}")
    lines.append(f"  Next scheduled rebalance (execution date): {sig['next_scheduled_rebalance']}"
                 f" | this close is a scheduled rebalance signal: {sig['is_scheduled_rebalance_signal']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print latest research signals (no orders are placed).")
    ap.add_argument("--strategy", choices=["s4", "s8", "all"], default="all")
    ap.add_argument("--end", default=DATA_END, help="inclusive last data date (default frozen research end)")
    ap.add_argument("--asof", default=None, help="signal close date (default: last available date <= --end)")
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--offline", action="store_true", help="use cached data only")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    set_seeds()
    loader = CachedLoader(cache_dir=a.cache_dir, offline=a.offline)
    sigs = []
    if a.strategy in ("s4", "all"):
        sigs.append(S4Model(loader, end=a.end).latest_signal(a.asof))
    if a.strategy in ("s8", "all"):
        sigs.append(S8Model(loader, end=a.end).latest_signal(a.asof))
    if a.json:
        print(json.dumps(sigs, indent=2, default=str))
    else:
        print("Research only - not investment advice. No orders are placed.\n")
        print("\n\n".join(format_signal(s) for s in sigs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
