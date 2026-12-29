"""Validated inputs for the interactive earnings calculator."""
from __future__ import annotations

from datetime import date

from council_quant.projections import LABELS, ORDER, finite

VOLATILITY_SOURCES = {
    "poseidon_s3": ("reproduction_poseidon_hades.json", ("strategies", "poseidon_s3", "periods", "OOS")),
    "s4": ("reproduction_yfinance.json", ("strategies", "s4", "fixed_weight_convention", "OOS")),
    "s8": ("reproduction_yfinance.json", ("strategies", "s8", "fixed_weight_convention", "OOS")),
    "hades_lowvol": ("reproduction_poseidon_hades.json", ("strategies", "hades_lowvol", "periods", "OOS")),
    "spy": ("reproduction_yfinance.json", ("benchmark_spy", "OOS")),
}
PRESET_TICKERS = (
    "SPY", "QQQ", "VOO", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "TSLA",
    "GLD", "SLV", "BTC-USD", "ETH-USD", "EURUSD=X",
)


def _period(item: dict, name: str) -> tuple[str, str]:
    start, end = item.get("start"), item.get("end")
    if not isinstance(start, str) or not isinstance(end, str):
        raise ValueError(f"calculator: {name} missing data period")
    if date.fromisoformat(end) <= date.fromisoformat(start):
        raise ValueError(f"calculator: {name} has an invalid data period")
    return start, end


def _metrics(cagr: object, vol: object, dd: object, name: str) -> dict:
    c, v, d = finite(cagr, f"{name} cagr"), finite(vol, f"{name} volatility"), finite(dd, f"{name} drawdown")
    if c < -1 or v < 0 or not -1 <= d <= 0:
        raise ValueError(f"calculator: {name} metrics out of range")
    return {"cagr": c, "ann_vol": v, "max_drawdown": d}


def build_calculator_data(manifest: dict, presets: dict, reproductions: dict[str, dict]) -> dict:
    """Combine out-of-sample council results with precomputed asset statistics."""
    if not isinstance(presets, dict) or presets.get("schema_version") != 1:
        raise ValueError("calculator: unsupported asset preset schema")
    requested_start = presets.get("requested_start")
    requested_end = presets.get("requested_end")
    rs, re = _period({"start": requested_start, "end": requested_end}, "requested range")
    if presets.get("data_source") != "yfinance":
        raise ValueError("calculator: expected yfinance preset data")
    rows = presets.get("assets")
    if (not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows)
            or [r.get("ticker") for r in rows] != list(PRESET_TICKERS)):
        raise ValueError("calculator: asset presets are missing, duplicated or out of order")

    assets = []
    for row in rows:
        ticker = row["ticker"]
        start, end = _period(row, ticker)
        if start < rs or end > re:
            raise ValueError(f"calculator: {ticker} data is outside the requested range")
        label = row.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"calculator: {ticker} missing label")
        assets.append({
            "id": f"asset:{ticker}",
            "label": label,
            "start": start,
            "end": end,
            "source": "yfinance adjusted close",
            **_metrics(row.get("cagr"), row.get("ann_vol"), row.get("max_drawdown"), ticker),
        })

    by_key = {s["key"]: s for s in manifest["strategies"]}
    strategies = []
    for key in ORDER:
        if key not in by_key:
            raise ValueError(f"calculator: manifest is missing {key}")
        oos = by_key[key]["metrics"]["OOS"]
        filename, path = VOLATILITY_SOURCES[key]
        source = reproductions[filename]
        for part in path:
            source = source[part]
        start, end = _period(oos, key)
        cagr = finite(oos.get("cagr"), f"{key} cagr")
        dd = finite(oos.get("max_drawdown"), f"{key} drawdown")
        matching = (
            source.get("start") == start and source.get("end") == end
            and abs(finite(source.get("cagr"), f"{key} reproduction cagr") - cagr) <= 1e-6
            and abs(finite(source.get("max_drawdown"), f"{key} reproduction drawdown") - dd) <= 1e-6
        )
        if not matching:
            raise ValueError(f"calculator: {key} volatility source {filename} does not match the manifest")
        strategies.append({
            "id": f"strategy:{key}",
            "label": LABELS[key],
            "start": start,
            "end": end,
            "source": f"Out-of-sample results; volatility from results/{filename}",
            **_metrics(cagr, source.get("ann_vol"), dd, key),
        })

    return {
        "requested_start": rs,
        "requested_end": re,
        "strategies": strategies,
        "assets": assets,
    }
