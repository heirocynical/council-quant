#!/usr/bin/env python3
"""Build the council-quant React + TypeScript results dashboard.

Reads the committed results schema under results/ (manifest.json,
dashboard.json, failed_strategies.json, signals.json, projections_2027.json, asset_presets.json
and reproduction results) through the
single load_dashboard_data interface, writes typed JSON to
ui/src/generated/dashboard.json, and runs npm run build in ui/.

Works from a fresh clone with no price cache or generated results/series/.

    /workspace/quant-env/bin/python ui/build.py                 # export + build
    /workspace/quant-env/bin/python ui/build.py --screenshots   # export + build + capture previews
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent
ROOT = UI_DIR.parent
RESULTS_DIR = ROOT / "results"
DATA_OUT = UI_DIR / "src" / "generated" / "dashboard.json"
DIST_DIR = UI_DIR / "dist"
PREVIEW_DIR = Path("/workspace/council-quant-preview")

PALETTE = ["#5eead4", "#a78bfa", "#fbbf24", "#60a5fa", "#f472b6", "#34d399", "#fb923c", "#e879f9"]
SPY_COLOR = "#94a3b8"
PERIODS = [("IS", "In-sample"), ("OOS", "Out-of-sample"), ("REC", "Recent")]
METRIC_KEYS = [
    "start", "end", "n_days", "total_return", "cagr", "ann_vol", "sharpe", "sortino",
    "max_drawdown", "psr", "dsr", "dsr_trial_variance", "dsr_realistic_trials",
    "n_trials", "n_trials_realistic", "trades", "win_rate", "profit_factor",
    "turnover_one_way_annual", "expectancy",
]
SIGNAL_FIELDS = [
    "strategy", "display_name", "signal_date", "regime", "weights", "ranking",
    "last_scheduled_rebalance", "held_since_last_rebalance", "next_scheduled_rebalance",
    "is_scheduled_rebalance_signal", "schedule_note",
]


def log(msg: str) -> None:
    print(f"[ui] {msg}", file=sys.stderr)


class DataError(ValueError):
    """Required dashboard input is missing or invalid."""


@dataclass
class SeriesPoints:
    dates: list[str]
    equity: list[float]
    drawdown: list[float]
    drawdown_min: list[float]


@dataclass
class DashboardData:
    """Normalized input to the dashboard. Every source loader returns this shape."""

    data_source: str
    frequency: str
    series_notes: str
    strategies: list[dict]
    benchmark: dict
    series: dict[str, SeriesPoints]
    signals_as_of: str | None
    signals: list[dict]
    failed: dict
    status_counts: dict[str, int]
    projections: dict
    calculator: dict


def pick_metrics(raw: object) -> dict:
    if not isinstance(raw, dict):
        return {}
    return {k: raw[k] for k in METRIC_KEYS if k in raw}


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise DataError(f"required file not found: {path}")
    return json.loads(path.read_text())


def load_dashboard_data(args: argparse.Namespace) -> DashboardData:
    """Single entry point for dashboard input from results/manifest.json et al."""
    try:
        data = load_from_manifest(Path(args.results_dir))
    except DataError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise DataError(f"could not load dashboard data: {exc}") from exc
    validate_data(data)
    return data


def validate_data(data: DashboardData) -> None:
    if not data.strategies:
        raise DataError("no active strategies found in manifest.json")
    if not data.benchmark:
        raise DataError("benchmark (spy) not found in manifest.json")
    for key, sp in data.series.items():
        n = len(sp.dates)
        if n == 0:
            raise DataError(f"series {key} is empty")
        if not (len(sp.equity) == len(sp.drawdown) == len(sp.drawdown_min) == n):
            raise DataError(f"series {key}: mismatched array lengths")
        for arr_name, arr in (("equity", sp.equity), ("drawdown", sp.drawdown), ("drawdown_min", sp.drawdown_min)):
            if any(not math.isfinite(v) for v in arr):
                raise DataError(f"series {key}: non-finite value in {arr_name}")


def projection_number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise DataError(f"projections: {name} must be a finite number")
    return float(value)


def validate_projections(raw: object, manifest: dict) -> dict:
    """Validate hypothetical projections and check they match the manifest's out-of-sample metrics."""

    def require(obj: object, name: str) -> dict:
        if not isinstance(obj, dict):
            raise DataError(f"projections: {name} must be an object")
        return obj

    def close(a: float, b: float, name: str) -> None:
        if abs(a - b) > 0.02:
            raise DataError(f"projections: inconsistent {name}")

    p = require(raw, "root")
    if p.get("schema_version") != 1 or p.get("year") != 2027:
        raise DataError("projections: unsupported schema_version or year")
    if not isinstance(p.get("disclaimer"), str) or not p["disclaimer"]:
        raise DataError("projections: missing disclaimer")
    assumptions = require(p.get("assumptions"), "assumptions")
    clean_assumptions = {}
    for field in ("months", "lump_sum", "initial", "weekly_contribution", "weeks",
                  "annual_contributions", "monthly_contribution"):
        v = projection_number(assumptions.get(field), field)
        if v < 0:
            raise DataError(f"projections: {field} cannot be negative")
        clean_assumptions[field] = assumptions[field]
    if assumptions["months"] != 12:
        raise DataError("projections: expected 12 months")

    source = {s["key"]: s for s in manifest["strategies"]}
    rows = p.get("strategies")
    expected = ["poseidon_s3", "s4", "s8", "hades_lowvol", "spy"]
    if not isinstance(rows, list) or [require(r, "strategy").get("key") for r in rows] != expected:
        raise DataError("projections: expected the four strategies and SPY")

    clean_rows = []
    for row in rows:
        key = row["key"]
        if key not in source:
            raise DataError(f"projections: {key} not in manifest")
        oos = source[key]["metrics"]["OOS"]
        label = row.get("label")
        if not isinstance(label, str) or not label:
            raise DataError(f"projections: {key} missing label")
        cagr = projection_number(row.get("oos_cagr"), f"{key} oos_cagr")
        dd = projection_number(row.get("oos_max_drawdown"), f"{key} oos_max_drawdown")
        if cagr != oos.get("cagr") or dd != oos.get("max_drawdown"):
            raise DataError(f"projections: {key} is stale; run python -m council_quant.projections")
        if cagr < -1 or not -1 <= dd <= 0:
            raise DataError(f"projections: {key} metrics out of range")
        worst = projection_number(row.get("worst_drawdown"), f"{key} worst_drawdown")
        close(worst, assumptions["lump_sum"] * dd, f"{key} worst_drawdown")
        out = {"key": key, "label": label, "benchmark": key == "spy", "oos_cagr": cagr,
               "oos_max_drawdown": dd, "worst_drawdown": worst}
        rate = (1 + cagr) ** (1 / 12) - 1

        for scenario in ("lump_sum", "contributions"):
            sc = require(row.get(scenario), f"{key} {scenario}")
            initial = assumptions["lump_sum"] if scenario == "lump_sum" else assumptions["initial"]
            add = 0.0 if scenario == "lump_sum" else assumptions["monthly_contribution"]
            monthly = sc.get("monthly")
            if not isinstance(monthly, list) or len(monthly) != 13:
                raise DataError(f"projections: {key} {scenario} must contain a start and 12 months")
            value = initial
            deposited = initial
            clean_monthly = []
            for i, point in enumerate(monthly):
                point = require(point, f"{key} {scenario} point")
                if i:
                    value = value * (1 + rate) + add
                    deposited += add
                if not isinstance(point.get("month"), str):
                    raise DataError(f"projections: {key} missing month label")
                cp = {"month": point["month"]}
                for field, want in (("value", value), ("deposited", deposited), ("profit", value - deposited)):
                    got = projection_number(point.get(field), f"{key} {scenario} {field}")
                    close(got, want, f"{key} {scenario} month {i} {field}")
                    cp[field] = got
                clean_monthly.append(cp)
            cs = {"monthly": clean_monthly}
            for field, want in (("initial", initial), ("total_deposited", deposited),
                                ("final_value", value), ("profit", value - deposited)):
                got = projection_number(sc.get(field), f"{key} {scenario} {field}")
                close(got, want, f"{key} {scenario} {field}")
                cs[field] = got
            out[scenario] = cs
        clean_rows.append(out)

    return {"year": 2027, "assumptions": clean_assumptions, "disclaimer": p["disclaimer"],
            "strategies": clean_rows}


def load_from_manifest(results_dir: Path) -> DashboardData:
    """Read results/manifest.json, dashboard.json, failed_strategies.json and signals.json."""
    manifest = read_json(results_dir / "manifest.json")
    dash_path = ROOT / manifest.get("series_file", "results/dashboard.json")
    failed_path = ROOT / manifest.get("failed_strategies_file", "results/failed_strategies.json")
    signals_path = ROOT / manifest.get("signals_file", "results/signals.json")

    dash = read_json(dash_path)
    failed_raw = read_json(failed_path)
    signals_raw = read_json(signals_path)
    projections = validate_projections(read_json(results_dir / "projections_2027.json"), manifest)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from council_quant.calculator import VOLATILITY_SOURCES, build_calculator_data

    calculator = build_calculator_data(
        manifest,
        read_json(results_dir / "asset_presets.json"),
        {name: read_json(results_dir / name) for name in sorted({v[0] for v in VOLATILITY_SOURCES.values()})},
    )

    status_counts = {"validated": 0, "research": 0, "failed": 0}
    active_strategies: list[dict] = []
    benchmark: dict | None = None

    for item in manifest.get("strategies", []):
        status = str(item.get("status", "failed"))
        if status in status_counts:
            status_counts[status] += 1
        key = str(item["key"])
        metrics = {p: pick_metrics((item.get("metrics") or {}).get(p)) for p, _ in PERIODS}
        record = {
            "key": key,
            "display_name": str(item.get("display_name") or key),
            "status": status,
            "researcher": str(item.get("researcher") or ""),
            "summary": str(item.get("summary") or ""),
            "series_key": item.get("series_key"),
            "metrics": metrics,
        }
        if key == "spy" or record["researcher"].lower() == "benchmark":
            benchmark = record
        elif status != "failed" and record["series_key"]:
            active_strategies.append(record)

    if benchmark is None:
        raise DataError("manifest.json does not contain a benchmark (spy) record")

    raw_series = dash.get("series") or {}
    series: dict[str, SeriesPoints] = {}
    wanted_keys = [s["series_key"] for s in active_strategies if s.get("series_key")]
    if benchmark.get("series_key"):
        wanted_keys.append(benchmark["series_key"])

    for sk in wanted_keys:
        pts = raw_series.get(sk)
        if not isinstance(pts, list) or not pts:
            log(f"WARNING: missing series {sk!r} in {dash_path.name}")
            continue
        series[sk] = SeriesPoints(
            dates=[str(p["date"])[:10] for p in pts],
            equity=[round(float(p["equity"]), 4) for p in pts],
            drawdown=[round(float(p["drawdown"]), 4) for p in pts],
            drawdown_min=[round(float(p.get("drawdown_min", p["drawdown"])), 4) for p in pts],
        )

    clean_signals = [
        {f: sig[f] for f in SIGNAL_FIELDS if f in sig}
        for sig in (signals_raw.get("signals") or [])
        if isinstance(sig, dict)
    ]

    failed = {
        "source": failed_raw.get("source", "strategies/failed/README.md"),
        "sections": [
            {
                "title": str(sec.get("title", "")),
                "entries": [
                    {
                        "key": str(e.get("key", "")),
                        "id": e.get("id"),
                        "name": str(e.get("name", "")),
                        "status": str(e.get("status", "failed")),
                        "reason": str(e.get("reason", "")),
                        "metrics": e.get("metrics") or {},
                        "researcher_verdict": e.get("researcher_verdict"),
                    }
                    for e in (sec.get("entries") or [])
                ],
                "notes": [str(n) for n in (sec.get("notes") or [])],
            }
            for sec in (failed_raw.get("sections") or [])
        ],
    }

    return DashboardData(
        data_source=str(manifest.get("data_source") or dash.get("data_source") or "yfinance"),
        frequency=str(dash.get("frequency") or "weekly"),
        series_notes=str(dash.get("notes") or ""),
        strategies=active_strategies,
        benchmark=benchmark,
        series=series,
        signals_as_of=signals_raw.get("as_of"),
        signals=clean_signals,
        failed=failed,
        status_counts=status_counts,
        projections=projections,
        calculator=calculator,
    )


def build_payload(data: DashboardData) -> dict:
    """Attach presentation colors and build the JSON payload consumed by React."""
    colors = {s["key"]: PALETTE[i % len(PALETTE)] for i, s in enumerate(data.strategies)}
    colors[data.benchmark["key"]] = SPY_COLOR
    names = {s["key"]: s["display_name"] for s in data.strategies}
    names[data.benchmark["key"]] = data.benchmark["display_name"]

    strategies = [
        {
            "key": s["key"],
            "name": s["display_name"],
            "status": s["status"],
            "researcher": s["researcher"],
            "summary": s["summary"],
            "color": colors[s["key"]],
            "series_key": s["series_key"],
            "metrics": s["metrics"],
        }
        for s in data.strategies
    ]

    benchmark = {
        "key": data.benchmark["key"],
        "name": data.benchmark["display_name"],
        "status": data.benchmark["status"],
        "researcher": data.benchmark["researcher"],
        "summary": data.benchmark["summary"],
        "color": SPY_COLOR,
        "series_key": data.benchmark["series_key"],
        "metrics": data.benchmark["metrics"],
    }

    series_out = {
        sk: {
            "dates": sp.dates,
            "equity": sp.equity,
            "drawdown": sp.drawdown,
            "drawdown_min": sp.drawdown_min,
        }
        for sk, sp in data.series.items()
    }

    signals = []
    for sig in data.signals:
        k = str(sig.get("strategy", ""))
        signals.append(
            {
                **sig,
                "name": str(sig.get("display_name") or names.get(k) or k),
                "color": colors.get(k, PALETTE[0]),
            }
        )

    n_failed = sum(
        1
        for sec in data.failed["sections"]
        for e in sec["entries"]
        if e.get("status") == "failed"
    )
    oos = data.benchmark["metrics"].get("OOS", {})
    return {
        "meta": {
            "data_source": data.data_source,
            "frequency": data.frequency,
            "series_notes": data.series_notes,
            "built_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "signals_as_of": data.signals_as_of,
            "n_strategies": len(strategies),
            "n_failed": n_failed,
            "status_counts": data.status_counts,
            "oos_start": oos.get("start"),
            "oos_end": oos.get("end"),
        },
        "periods": [{"key": p, "label": label} for p, label in PERIODS],
        "strategies": strategies,
        "benchmark": benchmark,
        "series": series_out,
        "signals": signals,
        "failed": data.failed,
        "projections": data.projections,
        "calculator": data.calculator,
    }


def write_data_json(payload: dict, out: Path) -> None:
    """Write typed dashboard JSON atomically so failed loads never clobber existing output."""
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(text)
    tmp.replace(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results-dir", default=str(RESULTS_DIR), help="directory containing manifest.json et al.")
    ap.add_argument("--data-out", default=str(DATA_OUT), help="output typed JSON path")
    ap.add_argument("--data-only", action="store_true", help="only export dashboard JSON; skip npm run build")
    ap.add_argument("--screenshots", action="store_true", help="after building, capture previews with ui/capture.py")
    ap.add_argument("--preview-dir", default=str(PREVIEW_DIR), help="where --screenshots writes dashboard-*.png")
    args = ap.parse_args()

    try:
        payload = build_payload(load_dashboard_data(args))
    except DataError as exc:
        log(f"ERROR: {exc}")
        return 1

    data_out = Path(args.data_out)
    write_data_json(payload, data_out)
    log(
        f"wrote {data_out} ({data_out.stat().st_size / 1024:.0f} KB): source={payload['meta']['data_source']}, "
        f"{len(payload['strategies'])} strategies + benchmark, {len(payload['series'])} weekly series, "
        f"{len(payload['signals'])} signals (as of {payload['meta']['signals_as_of']}), "
        f"{payload['meta']['n_failed']} failed strategies"
    )

    if not args.data_only:
        build = subprocess.run(["npm", "run", "build"], cwd=UI_DIR)
        if build.returncode != 0:
            return build.returncode

    if args.screenshots:
        cap = subprocess.run(
            [sys.executable, str(UI_DIR / "capture.py"), "--dist", str(DIST_DIR), "--out", args.preview_dir]
        )
        return cap.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
