import copy
import importlib.util
import json
import math
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from council_quant.calculator import PRESET_TICKERS, VOLATILITY_SOURCES, build_calculator_data
from council_quant.data import CachedLoader

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gen = load_script("cq_asset_presets", "scripts/make_asset_presets.py")
ui = load_script("cq_asset_ui_build", "ui/build.py")


def read(name: str) -> dict:
    return json.loads((ROOT / "results" / name).read_text())


def fixture_data():
    names = {v[0] for v in VOLATILITY_SOURCES.values()}
    return read("manifest.json"), read("asset_presets.json"), {n: read(n) for n in names}


def test_statistics_match_known_prices():
    prices = pd.Series(
        [100.0, 100.0, 120.0, 90.0, 110.0, 10.0],
        index=pd.to_datetime(["2019-12-31", "2020-01-01", "2020-06-01", "2020-09-01", "2020-12-31", "2021-01-01"]),
    )
    prices.iloc[0] = 10000.0
    s = gen.calculate_stats("SPY", prices.iloc[::-1], "2020-01-01", "2020-12-31")
    values = prices.iloc[1:5]
    returns = values.pct_change().dropna().to_numpy()
    assert s["cagr"] == pytest.approx(1.1 ** (365.25 / 365) - 1, abs=1e-6)
    assert s["max_drawdown"] == pytest.approx(90 / 120 - 1)
    assert s["ann_vol"] == pytest.approx(np.std(returns, ddof=1) * math.sqrt(252), abs=1e-6)
    assert (s["start"], s["end"], s["n_observations"]) == ("2020-01-01", "2020-12-31", 4)
    crypto = gen.calculate_stats("BTC-USD", prices, "2020-01-01", "2020-12-31")
    assert crypto["ann_vol"] == pytest.approx(np.std(returns, ddof=1) * math.sqrt(365), abs=1e-6)


@pytest.mark.parametrize("bad", [0.0, -1.0, float("inf")])
def test_invalid_prices_are_rejected(bad):
    prices = pd.Series([100.0, bad, 110.0], index=pd.date_range("2020-01-01", periods=3))
    with pytest.raises(ValueError, match="positive"):
        gen.calculate_stats("SPY", prices, "2020-01-01", "2020-01-03")


def test_missing_and_duplicate_prices():
    idx = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-02", "2020-01-03", "2020-01-04"])
    prices = pd.Series([100.0, 50.0, 100.0, np.nan, 100.0], index=idx)
    s = gen.calculate_stats("SPY", prices, "2020-01-01", "2020-01-04")
    assert s["n_observations"] == 3
    assert s["cagr"] == 0 and s["ann_vol"] == 0 and s["max_drawdown"] == 0
    with pytest.raises(ValueError, match="at least 3"):
        gen.calculate_stats("SPY", prices.iloc[:1], "2020-01-01", "2020-01-04")


def fake_download(ticker, start, end, auto_adjust):
    assert auto_adjust is True
    idx = pd.date_range(start, end, freq="D")
    values = 100 * np.power(0.999 if ticker == "EURUSD=X" else 1.001, np.arange(len(idx)))
    return pd.DataFrame({"Close": values}, index=idx)


def test_generator_uses_cache_and_writes_all_assets(tmp_path):
    start, end = "2024-01-01", "2024-12-31"
    loader = CachedLoader(cache_dir=tmp_path / "cache", downloader=fake_download)
    payload = gen.build_presets(loader, start, end)
    assert [a["ticker"] for a in payload["assets"]] == list(PRESET_TICKERS) == list(gen.PRESETS)
    assert payload["requested_start"] == start and payload["requested_end"] == end
    assert payload["assets"][-1]["cagr"] < 0
    out = tmp_path / "out" / "assets.json"
    gen.write_presets(payload, out)
    assert json.loads(out.read_text()) == payload
    offline = CachedLoader(cache_dir=tmp_path / "cache", offline=True)
    assert gen.build_presets(offline, start, end) == payload
    manifest, _, reproductions = fixture_data()
    assert len(build_calculator_data(manifest, payload, reproductions)["assets"]) == 14


def test_generator_rejects_bad_range_and_incomplete_download(tmp_path):
    loader = CachedLoader(cache_dir=tmp_path, downloader=fake_download)
    with pytest.raises(ValueError, match="after start"):
        gen.build_presets(loader, "2024-02-01", "2024-01-01")

    def truncated(ticker, start, end, auto_adjust):
        return fake_download(ticker, start, end - pd.Timedelta(days=30), auto_adjust)

    loader = CachedLoader(cache_dir=tmp_path, downloader=truncated)
    with pytest.raises(ValueError, match="data ends"):
        gen.build_presets(loader, "2024-01-01", "2024-12-31")

    def missing(ticker, start, end, auto_adjust):
        return pd.DataFrame()

    loader = CachedLoader(cache_dir=tmp_path / "empty", downloader=missing)
    with pytest.raises(RuntimeError, match="no data"):
        gen.build_presets(loader, "2024-01-01", "2024-12-31")


def test_dashboard_exports_matching_out_of_sample_strategy_data():
    manifest, presets, reproductions = fixture_data()
    payload = ui.build_payload(ui.load_dashboard_data(Namespace(results_dir=str(ROOT / "results"))))
    calc = payload["calculator"]
    assert calc == build_calculator_data(manifest, presets, reproductions)
    assert [s["id"] for s in calc["strategies"]] == [
        "strategy:poseidon_s3", "strategy:s4", "strategy:s8", "strategy:hades_lowvol", "strategy:spy",
    ]
    by_key = {s["key"]: s for s in manifest["strategies"]}
    for s in calc["strategies"]:
        oos = by_key[s["id"].split(":")[1]]["metrics"]["OOS"]
        assert (s["cagr"], s["max_drawdown"]) == (oos["cagr"], oos["max_drawdown"])
        assert s["ann_vol"] > 0
    assert calc["strategies"][1]["ann_vol"] == reproductions["reproduction_yfinance.json"]["strategies"]["s4"][
        "fixed_weight_convention"]["OOS"]["ann_vol"]
    for got, want in zip(calc["assets"], presets["assets"], strict=True):
        for field in ("cagr", "ann_vol", "max_drawdown", "start", "end"):
            assert got[field] == want[field]


@pytest.mark.parametrize(
    "change", ["schema", "missing", "duplicate", "nan", "volatility", "drawdown", "date", "stale", "label"]
)
def test_calculator_data_validation(change):
    manifest, presets, reproductions = copy.deepcopy(fixture_data())
    row = presets["assets"][0]
    if change == "schema":
        presets["schema_version"] = 2
    elif change == "missing":
        presets["assets"].pop()
    elif change == "duplicate":
        presets["assets"][1] = dict(row)
    elif change == "nan":
        row["cagr"] = float("nan")
    elif change == "volatility":
        row["ann_vol"] = -0.1
    elif change == "drawdown":
        row["max_drawdown"] = 0.1
    elif change == "date":
        row["end"] = "2030-01-01"
    elif change == "stale":
        manifest["strategies"][0]["metrics"]["OOS"]["cagr"] += 0.01
    elif change == "label":
        row["label"] = ""
    with pytest.raises(ValueError):
        build_calculator_data(manifest, presets, reproductions)
