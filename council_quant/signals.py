"""Signal runner CLI: print the latest model picks for the ported strategies.

    python -m council_quant.signals                 # all strategies, frozen research end date
    python -m council_quant.signals --strategy s4
    python -m council_quant.signals --end 2026-12-28 --json
    python -m council_quant.signals --offline --out results/signals.json

Research only - not investment advice. This tool never places orders.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .data import CachedLoader
from .seeds import set_seeds
from .strategies.common import DATA_END
from .strategies.hades_lowvol_etf import HadesLowVol
from .strategies.poseidon_s3_sector_dm import PoseidonS3
from .strategies.s4_multifactor import S4Model
from .strategies.s8_lgbm_etf import S8Model

DISPLAY = {
    "s4": "S4 Multi-Factor Equity Model",
    "s8": "S8 Walk-Forward LightGBM ETF Classifier",
    "poseidon_s3": "Poseidon S3 Sector ETF Dual Momentum",
    "hades_lowvol": "Hades Low-Vol + Trend ETF Rotation",
}

# NYSE full-day closures used only to project sessions past the last cached date.
NYSE_HOLIDAYS = {
    pd.Timestamp("2026-12-25"),
    pd.Timestamp("2027-01-01"),
    pd.Timestamp("2027-01-18"),
}


def _fmt_w(w: dict) -> str:
    return ", ".join(f"{k} {v * 100:.1f}%" for k, v in w.items()) if w else "(none)"


def future_sessions(after: pd.Timestamp, n: int) -> list[pd.Timestamp]:
    """Next n weekday sessions after ``after``, skipping listed NYSE holidays."""
    out: list[pd.Timestamp] = []
    d = pd.Timestamp(after)
    while len(out) < n:
        d += pd.Timedelta(days=1)
        if d.weekday() >= 5 or d in NYSE_HOLIDAYS:
            continue
        out.append(d)
    return out


def _held_weights(result, asof_date) -> tuple[str | None, dict]:
    dates = [d for d in result.rebalance_dates if d <= asof_date]
    if not dates:
        return None, {}
    d = dates[-1]
    w = result.weights.loc[d]
    held = {k: float(v) for k, v in w.items() if float(v) > 1e-12}
    return str(pd.Timestamp(d).date()), held


def monthly_signal(key: str, model, result) -> dict:
    raw = model.signal_asof()
    j = len(model.cal) - 1
    last_date, held = _held_weights(result, model.cal[j])
    is_me = bool(raw["is_month_end_close"])
    sessions = future_sessions(model.cal[j], 8)
    if is_me:
        nxt = sessions[0]
        note = "This close is the month-end signal; execute at the next session open."
    else:
        month_end_session = None
        for k, d in enumerate(sessions):
            later = sessions[k + 1] if k + 1 < len(sessions) else None
            if later is None or later.month != d.month:
                month_end_session = d
                break
        after = [d for d in sessions if month_end_session is not None and d > month_end_session]
        nxt = after[0]
        note = (f"This close is not a month-end signal. The next execution uses the "
                f"{month_end_session.date()} close and trades at the {nxt.date()} open.")
    sig = {
        "strategy": key,
        "display_name": DISPLAY[key],
        "signal_date": raw["signal_date"],
        "weights": raw["weights"],
        "last_scheduled_rebalance": last_date,
        "held_since_last_rebalance": held,
        "next_scheduled_rebalance": str(pd.Timestamp(nxt).date()),
        "is_scheduled_rebalance_signal": is_me,
        "schedule_note": note,
    }
    if key == "poseidon_s3":
        sig["shy_score"] = raw["shy_score"]
        sig["ranking"] = raw["ranking"]
    else:
        sig["vol63"] = raw["vol63"]
    return sig


def enrich_zeus_signal(sig: dict) -> dict:
    sig = dict(sig)
    sig["display_name"] = DISPLAY[sig["strategy"]]
    nxt = sig.get("next_scheduled_rebalance")
    if isinstance(nxt, str) and nxt.startswith("in "):
        days = int(nxt.split()[1])
        projected = future_sessions(pd.Timestamp(sig["signal_date"]), days)[-1]
        sig["next_scheduled_rebalance"] = str(projected.date())
        sig["schedule_note"] = (
            f"Next 21-trading-day rebalance is {days} sessions after {sig['signal_date']}, "
            f"projected as {projected.date()} (weekends and NYSE holidays skipped). "
            f"The weights that trade then are set by the close of the session before that open, "
            f"not necessarily by this close."
        )
    else:
        sig["schedule_note"] = "Next scheduled rebalance is inside the available calendar."
    return sig


def collect_signals(loader: CachedLoader, end: str, asof: str | None, which: str) -> list[dict]:
    sigs = []
    if which in ("s4", "all"):
        sigs.append(enrich_zeus_signal(S4Model(loader, end=end).latest_signal(asof)))
    if which in ("s8", "all"):
        sigs.append(enrich_zeus_signal(S8Model(loader, end=end).latest_signal(asof)))
    if which in ("poseidon_s3", "all"):
        m = PoseidonS3(loader, end=end)
        sigs.append(monthly_signal("poseidon_s3", m, m.backtest()))
    if which in ("hades_lowvol", "all"):
        m = HadesLowVol(loader, end=end)
        sigs.append(monthly_signal("hades_lowvol", m, m.backtest()))
    return sigs


def format_signal(sig: dict) -> str:
    lines = [f"{sig['display_name']} - signal close {sig['signal_date']}"]
    if sig["strategy"] == "s4":
        lines.append(f"  Regime: {sig['regime']} (SPY {sig['spy_close']:.2f} vs SMA200 {sig['spy_sma200']:.2f})")
    lines.append(f"  Model target from this close (execute next open): {_fmt_w(sig['weights'])}")
    if sig.get("ranking"):
        lines.append("  Ranking: " + ", ".join(f"{k} {v:.3f}" for k, v in sig["ranking"][:7]))
    lines.append(f"  Last scheduled rebalance (execution date): {sig['last_scheduled_rebalance']}"
                 f" -> held since then: {_fmt_w(sig['held_since_last_rebalance'] or {})}")
    lines.append(f"  Next scheduled rebalance (execution date): {sig['next_scheduled_rebalance']}"
                 f" | this close is a scheduled rebalance signal: {sig['is_scheduled_rebalance_signal']}")
    if sig.get("schedule_note"):
        lines.append(f"  {sig['schedule_note']}")
    return "\n".join(lines)


def signals_payload(sigs: list[dict]) -> dict:
    as_of = max((s["signal_date"] for s in sigs), default=None)
    return {
        "schema_version": 1,
        "as_of": as_of,
        "disclaimer": "Research only - not investment advice. No orders are placed.",
        "signals": sigs,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print latest research signals (no orders are placed).")
    ap.add_argument("--strategy", choices=["s4", "s8", "poseidon_s3", "hades_lowvol", "all"], default="all")
    ap.add_argument("--end", default=DATA_END, help="inclusive last data date (default frozen research end)")
    ap.add_argument("--asof", default=None, help="signal close date (default: last available date <= --end)")
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--offline", action="store_true", help="use cached data only")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None, help="write the JSON payload to this path")
    a = ap.parse_args(argv)
    set_seeds()
    loader = CachedLoader(cache_dir=a.cache_dir, offline=a.offline)
    sigs = collect_signals(loader, a.end, a.asof, a.strategy)
    payload = signals_payload(sigs)
    if a.out:
        path = Path(a.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, default=str) + "\n")
        print(f"wrote {path}")
    if a.json:
        print(json.dumps(payload, indent=2, default=str))
    elif not a.out:
        print("Research only - not investment advice. No orders are placed.\n")
        print("\n\n".join(format_signal(s) for s in sigs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
