#!/usr/bin/env python3
"""Build the static council-quant results dashboard.

Reads only files under ``results/`` (reproduction JSON and daily return series), the
signals CLI (``python -m council_quant.signals --json``) and the vendored
failed-strategy record in ``ui/failed_strategies.md``. Exports typed JSON to
``ui/src/generated/dashboard.json`` and builds the React + TypeScript app into ``ui/dist/``.

    /workspace/quant-env/bin/python ui/build.py                 # build
    /workspace/quant-env/bin/python ui/build.py --screenshots   # build + capture previews
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent
ROOT = UI_DIR.parent
DATA_OUT = UI_DIR / "src" / "generated" / "dashboard.json"
DIST_DIR = UI_DIR / "dist"
PREVIEW_DIR = Path("/workspace/council-quant-preview")

DISPLAY_NAMES = {
    "s4": "S4 Multi-factor stocks",
    "s8": "S8 Walk-forward LightGBM ETFs",
    "spy": "SPY buy & hold",
}
SHORT_NAMES = {"s4": "S4 Multi-factor", "s8": "S8 LightGBM ETFs", "spy": "SPY buy & hold"}
PALETTE = ["#5eead4", "#a78bfa", "#fbbf24", "#f472b6", "#60a5fa", "#34d399", "#fb923c", "#e879f9"]
SPY_COLOR = "#94a3b8"
PERIODS = [("IS", "In-sample"), ("OOS", "Out-of-sample"), ("REC", "Recent")]
METRIC_KEYS = [
    "start", "end", "n_days", "total_return", "cagr", "ann_vol", "sharpe", "sortino",
    "max_drawdown", "psr", "dsr", "dsr_trial_variance", "n_trials", "trades", "win_rate",
    "profit_factor", "turnover_one_way_annual", "expectancy",
]
SIGNAL_FIELDS = [
    "strategy", "signal_date", "regime", "weights", "ranking", "last_scheduled_rebalance",
    "held_since_last_rebalance", "next_scheduled_rebalance", "is_scheduled_rebalance_signal",
]


def log(msg: str) -> None:
    print(f"[ui] {msg}", file=sys.stderr)


def pretty(key: str) -> str:
    return DISPLAY_NAMES.get(key, key.replace("_", " ").replace("-", " ").strip().title())


def worktree_roots() -> list[Path]:
    """Repo root, plus the main worktree root when running inside a linked git worktree."""
    roots = [ROOT]
    gitfile = ROOT / ".git"
    if gitfile.is_file():
        text = gitfile.read_text().strip()
        if text.startswith("gitdir:"):
            gitdir = Path(text.split(":", 1)[1].strip())
            for parent in gitdir.parents:  # <main>/.git/worktrees/<name> -> <main>
                if parent.name == ".git":
                    if parent.parent not in roots:
                        roots.append(parent.parent)
                    break
    return roots


def find_series_dir(label: str, explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        return p if p.is_dir() else None
    for root in worktree_roots():
        cand = root / "results" / "series"
        if cand.is_dir() and any(cand.glob(f"*_{label}*.csv")):
            return cand
    return None


def find_cache_dir(explicit: str | None) -> Path | None:
    if explicit:
        return Path(explicit)
    if os.environ.get("COUNCIL_QUANT_CACHE"):
        return Path(os.environ["COUNCIL_QUANT_CACHE"])
    for root in worktree_roots():
        cand = root / ".cache" / "prices"
        if cand.is_dir() and any(cand.iterdir()):
            return cand
    return None


def choose_label(requested: str) -> str:
    if requested != "auto":
        return requested
    labels = sorted(
        p.stem.replace("reproduction_", "") for p in (ROOT / "results").glob("reproduction_*.json")
    )
    if not labels:
        raise DataError("No results/reproduction_*.json found. Run the reproduction step first.")
    # Prefer the frozen-snapshot run (exact reproduction of the published numbers).
    return "snapshot" if "snapshot" in labels else labels[0]


def load_series(path: Path) -> tuple[list[str], list[float]]:
    dates: list[str] = []
    vals: list[float] = []
    with path.open(newline="") as fh:
        reader = csv.reader(fh)
        next(reader, None)
        for row in reader:
            if len(row) < 2:
                continue
            try:
                v = float(row[1])
            except ValueError:
                v = 0.0
            if math.isnan(v):
                v = 0.0
            dates.append(row[0][:10])
            vals.append(v)
    return dates, vals


def curves_from_returns(dates: list[str], rets: list[float]) -> dict:
    eq, dd = [], []
    level, peak = 1.0, 1.0
    for r in rets:
        level *= 1.0 + r
        peak = max(peak, level)
        eq.append(round(level, 5))
        dd.append(round(level / peak - 1.0, 5))
    return {"dates": dates, "equity": eq, "drawdown": dd}


def pick_metrics(m) -> dict:
    if not isinstance(m, dict):
        return {}
    return {k: m.get(k) for k in METRIC_KEYS if k in m}


def run_signals(args) -> tuple[list | None, str]:
    if args.signals_json:
        try:
            return json.loads(Path(args.signals_json).read_text()), "saved signals file"
        except Exception as exc:  # noqa: BLE001
            log(f"could not read --signals-json: {exc}")
    if args.no_signals:
        return None, "results JSON (latest_signal)"
    cmd = [args.python, "-m", "council_quant.signals", "--json", "--offline"]
    cache = find_cache_dir(args.cache_dir)
    if cache:
        cmd += ["--cache-dir", str(cache)]
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    try:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
        if proc.returncode == 0:
            return json.loads(proc.stdout), "signals CLI"
        log("signals CLI failed; falling back to latest_signal stored in the results JSON")
        tail = (proc.stderr or "").strip().splitlines()[-1:]
        if tail:
            log("  " + tail[0])
    except Exception as exc:  # noqa: BLE001
        log(f"signals CLI error ({exc}); falling back to results JSON")
    return None, "results JSON (latest_signal)"


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_failed(path: Path) -> dict:
    """Parse the vendored failed-strategy markdown into sections of tables and notes."""
    if not path.exists():
        return {"intro": "", "sections": []}
    sections: list[dict] = []
    intro: list[dict] = []
    cur: dict | None = None
    lines = path.read_text().splitlines()
    i = 0

    def close_paragraphs() -> None:
        for b in (cur["notes"] if cur is not None else intro):
            b["cont"] = False

    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            cur = {"title": line[3:].strip(), "tables": [], "notes": []}
            sections.append(cur)
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) >= 2 and cur is not None:
                header = split_row(block[0])
                align = ["num" if a.endswith(":") else "text" for a in split_row(block[1])]
                rows = [split_row(b) for b in block[2:]]
                cur["tables"].append({"header": header, "align": align, "rows": rows})
            continue
        text = line.strip()
        if text and not text.startswith("# ") and not text.startswith("*Research"):
            bucket = cur["notes"] if cur is not None else intro
            if bucket and not text.startswith("- ") and bucket[-1]["cont"]:
                bucket[-1]["text"] += " " + text
            else:
                bucket.append({"text": text[2:].strip() if text.startswith("- ") else text,
                               "bullet": text.startswith("- "), "cont": True})
        else:
            close_paragraphs()
        i += 1
    clean = lambda items: [{"text": b["text"], "bullet": b["bullet"]} for b in items]  # noqa: E731
    for s in sections:
        s["notes"] = clean(s["notes"])
    return {"intro": " ".join(b["text"] for b in intro), "sections": sections}


class DataError(ValueError):
    """Required dashboard input is missing or invalid."""


@dataclass
class ReturnSeries:
    dates: list[str]
    values: list[float]


@dataclass
class DashboardData:
    """Normalized input to the dashboard. Every source loader must return this shape."""

    label: str
    data_source: str
    strategies: dict[str, dict]          # id -> name, fixed, drift, passed, failed_criteria
    benchmark_spy: dict[str, dict]       # period -> metrics
    returns: dict[str, dict[str, ReturnSeries]]  # convention -> series id (incl. "spy") -> series
    signals: list[dict]                  # research fields only
    signal_source: str
    failed: dict                         # {"intro": str, "sections": [...]}


def load_dashboard_data(args: argparse.Namespace) -> DashboardData:
    """Single entry point for dashboard input.

    Artemis's upcoming results/manifest.json, dashboard.json (or per-strategy CSVs),
    failed_strategies.json and signals.json can be supported by adding another loader
    that returns DashboardData and selecting it here.
    """
    try:
        data = load_current_results(args)
    except DataError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise DataError(f"could not load dashboard data: {exc}") from exc
    validate_data(data)
    return data


def validate_data(data: DashboardData) -> None:
    if not data.strategies:
        raise DataError("no strategies in results")
    reference: list[str] | None = None
    for conv, series in data.returns.items():
        for key, s in series.items():
            if len(s.dates) != len(s.values):
                raise DataError(f"{conv} series {key}: dates and values differ in length")
            if not s.dates:
                raise DataError(f"{conv} series {key} is empty")
            if reference is None:
                reference = s.dates
            elif s.dates != reference:
                raise DataError(f"{conv} series {key}: dates do not match the other chart series")
            if any(not math.isfinite(v) for v in s.values):
                raise DataError(f"{conv} series {key}: non-finite return")


def load_current_results(args: argparse.Namespace) -> DashboardData:
    """Read the current reproduction JSON, series CSVs, signals CLI and failed-strategy copy."""
    label = choose_label(args.label)
    results = json.loads((ROOT / "results" / f"reproduction_{label}.json").read_text())
    raw = results.get("strategies", {})
    keys = list(raw)

    series_dir = find_series_dir(label, args.series_dir)
    if series_dir is None:
        log(f"WARNING: no results/series/*_{label}*.csv found; charts will be empty. "
            "Run scripts/reproduce.py to generate the series.")
    else:
        log(f"series: {series_dir}")

    returns: dict[str, dict[str, ReturnSeries]] = {"fixed": {}, "drift": {}}
    missing = []
    if series_dir:
        for k in keys + ["spy"]:
            for conv, suffix in (("fixed", ""), ("drift", "_drift")):
                p = series_dir / f"{k}_{label}{suffix}.csv"
                if not p.exists() and conv == "drift":
                    p = series_dir / f"{k}_{label}.csv"  # benchmark has no drift variant
                if p.exists():
                    returns[conv][k] = ReturnSeries(*load_series(p))
                elif conv == "fixed":
                    missing.append(k)
    if missing:
        log("WARNING: missing series for: " + ", ".join(missing))

    def periods(src: dict) -> dict:
        return {p: pick_metrics(src.get(p)) for p, _ in PERIODS}

    strategies = {}
    for k in keys:
        s = raw[k]
        fixed = s.get("fixed_weight_convention") or {}
        strategies[k] = {
            "name": s.get("name"),
            "fixed": periods(fixed),
            "drift": periods(s.get("drift_weight_convention") or fixed),
            "passed": s.get("zeus_pass_criteria_met"),
            "failed_criteria": s.get("zeus_pass_criteria_failed") or [],
        }

    signals, signal_source = run_signals(args)
    if signals is None:
        signals = [raw[k]["latest_signal"] for k in keys if isinstance(raw[k].get("latest_signal"), dict)]
    clean_signals = [
        {f: sig[f] for f in SIGNAL_FIELDS if f in sig}
        for sig in (signals if isinstance(signals, list) else [])
        if isinstance(sig, dict)
    ]
    return DashboardData(
        label=label,
        data_source=results.get("data_source", label),
        strategies=strategies,
        benchmark_spy=periods(results.get("benchmark_spy", {})),
        returns=returns,
        signals=clean_signals,
        signal_source=signal_source,
        failed=parse_failed(UI_DIR / "failed_strategies.md"),
    )


def build_payload(data: DashboardData) -> dict:
    """Add presentation details and compute chart curves. Does not read input files."""
    keys = list(data.strategies)
    colors = {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(keys)}
    colors["spy"] = SPY_COLOR

    def name_of(k: str) -> str:
        return (data.strategies.get(k) or {}).get("name") or pretty(k)

    curves = {
        conv: {k: curves_from_returns(s.dates, s.values) for k, s in series.items()}
        for conv, series in data.returns.items()
    }
    rows = [
        {
            "key": k,
            "name": name_of(k),
            "short": SHORT_NAMES.get(k, name_of(k)),
            "color": colors[k],
            "passed": data.strategies[k]["passed"],
            "failed_criteria": data.strategies[k]["failed_criteria"],
            "metrics": {conv: data.strategies[k][conv] for conv in ("fixed", "drift")},
        }
        for k in keys
    ]
    signals = []
    for sig in data.signals:
        k = str(sig.get("strategy", ""))
        signals.append({**sig, "name": name_of(k), "color": colors.get(k, PALETTE[0])})

    failed = data.failed
    n_failed = sum(len(t["rows"]) for s in failed["sections"] for t in s["tables"])
    oos = data.benchmark_spy.get("OOS", {})
    return {
        "meta": {
            "label": data.label,
            "data_source": data.data_source,
            "built_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "signal_source": data.signal_source,
            "series_found": bool(curves["fixed"]),
            "n_strategies": len(keys),
            "n_failed": n_failed,
            "oos_start": oos.get("start"),
            "oos_end": oos.get("end"),
        },
        "periods": [{"key": p, "label": n} for p, n in PERIODS],
        "strategies": rows,
        "benchmark": {"key": "spy", "name": "SPY buy & hold", "short": "SPY buy & hold",
                      "color": SPY_COLOR, "metrics": data.benchmark_spy},
        "curves": curves,
        "signals": signals,
        "failed": failed,
    }


def compact_payload(payload: dict) -> dict:
    """Remove duplicated chart data; app.js restores dates and calculates drawdowns."""
    dates: list[str] = []
    unique: list[list[float]] = []
    curves: dict = {}
    for conv, series in payload["curves"].items():
        curves[conv] = {}
        for key, curve in series.items():
            dates = dates or curve["dates"]
            values = curve["equity"]
            if values not in unique:
                unique.append(values)
            curves[conv][key] = next(i for i, v in enumerate(unique) if v == values)
    return {**payload, "curves": {"dates": dates, "equity": unique, "series": curves}}


def write_data_json(payload: dict, out: Path) -> None:
    """Write the compact dashboard JSON matching ui/src/types/dashboard.ts."""
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(compact_payload(payload), separators=(",", ":"), allow_nan=False)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(text)
    tmp.replace(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", default="auto", help="results label: snapshot, yfinance, or auto (default)")
    ap.add_argument("--series-dir", default=None, help="directory with daily return CSVs (default results/series)")
    ap.add_argument("--cache-dir", default=None, help="price cache for the signals CLI")
    ap.add_argument("--signals-json", default=None, help="saved signals JSON instead of running the CLI")
    ap.add_argument("--no-signals", action="store_true", help="skip the signals CLI; use latest_signal in results")
    ap.add_argument("--python", default=sys.executable, help="interpreter used to run the signals CLI")
    ap.add_argument("--data-out", default=str(DATA_OUT), help="output typed JSON path (default ui/src/generated/dashboard.json)")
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
        f"wrote {data_out} ({data_out.stat().st_size / 1024:.0f} KB): label={payload['meta']['label']}, "
        f"{len(payload['strategies'])} strategies, {len(payload['curves']['fixed'])} chart series, "
        f"{len(payload['signals'])} signals ({payload['meta']['signal_source']}), "
        f"{payload['meta']['n_failed']} failed-strategy rows"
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
