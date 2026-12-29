"""Hypothetical 2027 projections from historical out-of-sample results.

    python -m council_quant.projections
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YEAR = 2027
ORDER = ("poseidon_s3", "s4", "s8", "hades_lowvol", "spy")
LABELS = {
    "poseidon_s3": "Poseidon S3 sector momentum",
    "s4": "Zeus S4 multi-factor stocks",
    "s8": "Zeus S8 machine-learning ETFs",
    "hades_lowvol": "Hades low-volatility rotation",
    "spy": "SPY buy and hold (benchmark)",
}
LUMP_SUM = 1000.0
INITIAL = 40.0
WEEKLY = 75.0
WEEKS = 52
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
DISCLAIMER = (
    "These are hypothetical averages from past out-of-sample results, not promises. "
    "A bad year can lose money. Research only, not financial advice."
)


def finite(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def monthly_rate(cagr: float) -> float:
    cagr = finite(cagr, "cagr")
    if cagr < -1:
        raise ValueError("cagr cannot be below -100%")
    return (1.0 + cagr) ** (1.0 / 12.0) - 1.0


def simulate(cagr: float, initial: float, monthly_contribution: float = 0.0) -> dict:
    """Compound for 12 months; add contributions at the end of each month."""
    rate = monthly_rate(cagr)
    initial = finite(initial, "initial")
    monthly_contribution = finite(monthly_contribution, "monthly_contribution")
    if initial < 0 or monthly_contribution < 0:
        raise ValueError("investment amounts cannot be negative")
    value = initial
    deposited = initial
    series = [{"month": "Start", "value": round(value, 2), "deposited": round(deposited, 2), "profit": 0.0}]
    for month in MONTHS:
        value = value * (1.0 + rate) + monthly_contribution
        deposited += monthly_contribution
        series.append({
            "month": month,
            "value": round(value, 2),
            "deposited": round(deposited, 2),
            "profit": round(value - deposited, 2),
        })
    return {
        "initial": round(initial, 2),
        "total_deposited": round(deposited, 2),
        "final_value": round(value, 2),
        "profit": round(value - deposited, 2),
        "monthly": series,
    }


def build_projections(manifest: dict) -> dict:
    by_key = {s["key"]: s for s in manifest["strategies"]}
    rows = []
    for key in ORDER:
        if key not in by_key:
            raise ValueError(f"manifest is missing strategy {key!r}")
        s = by_key[key]
        oos = (s.get("metrics") or {}).get("OOS")
        if not isinstance(oos, dict):
            raise ValueError(f"{key}: missing out-of-sample metrics")
        cagr = finite(oos.get("cagr"), f"{key} OOS cagr")
        dd = finite(oos.get("max_drawdown"), f"{key} OOS max_drawdown")
        if not -1.0 <= dd <= 0.0:
            raise ValueError(f"{key}: out-of-sample max_drawdown must be between -1 and 0")
        rows.append({
            "key": key,
            "label": LABELS[key],
            "benchmark": key == "spy",
            "oos_start": oos.get("start"),
            "oos_end": oos.get("end"),
            "oos_cagr": cagr,
            "monthly_rate": round(monthly_rate(cagr), 8),
            "oos_max_drawdown": dd,
            "lump_sum": simulate(cagr, LUMP_SUM),
            "contributions": simulate(cagr, INITIAL, WEEKLY * WEEKS / 12.0),
            "worst_drawdown": round(LUMP_SUM * dd, 2),
        })
    return {
        "schema_version": 1,
        "year": YEAR,
        "source": "results/manifest.json",
        "data_source": manifest.get("data_source", "yfinance"),
        "assumptions": {
            "months": 12,
            "lump_sum": LUMP_SUM,
            "initial": INITIAL,
            "weekly_contribution": WEEKLY,
            "weeks": WEEKS,
            "annual_contributions": WEEKLY * WEEKS,
            "monthly_contribution": WEEKLY * WEEKS / 12.0,
            "contribution_timing": "end of each month",
        },
        "disclaimer": DISCLAIMER,
        "strategies": rows,
    }


def signed_dollars(value: float) -> str:
    n = int(math.floor(abs(value) + 0.5))
    if n == 0:
        return "$0"
    sign = "−" if value < 0 else "+"
    return sign + "$" + format(n, ",")


def markdown_table(payload: dict) -> str:
    a = payload["assumptions"]

    def money(v: float) -> str:
        return "$" + format(v, ",.0f")

    lines = [
        f"| Strategy | {money(a['lump_sum'])} invested | {money(a['initial'])} start + "
        f"{money(a['weekly_contribution'])}/week | Worst drop on {money(a['lump_sum'])} |",
        "|---|---:|---:|---:|",
    ]
    for r in payload["strategies"]:
        vals = [signed_dollars(r["lump_sum"]["profit"]), signed_dollars(r["contributions"]["profit"]),
                signed_dollars(r["worst_drawdown"])]
        lines.append(f"| {r['label']} | " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_projections(manifest: dict, out: Path) -> dict:
    payload = build_projections(manifest)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, default=ROOT / "results" / "manifest.json")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "projections_2027.json")
    ap.add_argument("--markdown", action="store_true", help="also print the projection table as Markdown")
    args = ap.parse_args()
    payload = write_projections(json.loads(args.manifest.read_text()), args.out)
    print(f"wrote {args.out.name}")
    if args.markdown:
        print(markdown_table(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
