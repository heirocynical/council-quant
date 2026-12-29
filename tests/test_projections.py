import copy
import importlib.util
import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from council_quant.projections import build_projections, markdown_table, monthly_rate, simulate

ROOT = Path(__file__).resolve().parents[1]


def load(name: str) -> dict:
    return json.loads((ROOT / "results" / name).read_text())


def load_ui():
    spec = importlib.util.spec_from_file_location("cq_ui_build", ROOT / "ui" / "build.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("cagr", [-1.0, -0.2, 0.0, 0.12])
def test_lump_sum_compounds_to_annual_cagr(cagr):
    result = simulate(cagr, 1000)
    assert len(result["monthly"]) == 13
    assert result["final_value"] == pytest.approx(1000 * (1 + cagr), abs=0.01)
    assert result["profit"] == pytest.approx(1000 * cagr, abs=0.01)
    assert (1 + monthly_rate(cagr)) ** 12 == pytest.approx(1 + cagr)


def test_contributions_are_added_monthly_and_excluded_from_profit():
    flat = simulate(0.0, 40, 325)
    assert flat["total_deposited"] == 3940
    assert flat["final_value"] == 3940
    assert flat["profit"] == 0

    cagr = 0.12
    r = (1 + cagr) ** (1 / 12) - 1
    result = simulate(cagr, 40, 325)
    expected = 40 * (1 + r) ** 12 + sum(325 * (1 + r) ** (11 - m) for m in range(12))
    assert result["monthly"][1]["value"] == pytest.approx(40 * (1 + r) + 325, abs=0.01)
    assert result["final_value"] == pytest.approx(expected, abs=0.01)
    assert result["profit"] == pytest.approx(expected - 3940, abs=0.01)


def test_scenarios_use_manifest_out_of_sample_metrics():
    manifest = load("manifest.json")
    s4 = next(s for s in manifest["strategies"] if s["key"] == "s4")
    s4["metrics"]["OOS"]["cagr"] = -0.10
    s4["metrics"]["OOS"]["max_drawdown"] = -0.25
    row = next(r for r in build_projections(manifest)["strategies"] if r["key"] == "s4")
    assert row["lump_sum"]["profit"] == pytest.approx(-100)
    assert row["worst_drawdown"] == -250
    assert row["contributions"]["total_deposited"] == 3940
    assert row["contributions"]["profit"] < 0


@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), -1.5, True, "0.1"])
def test_invalid_cagr_is_rejected(bad):
    with pytest.raises(ValueError):
        simulate(bad, 1000)


def test_committed_projections_and_readme_are_current():
    expected = build_projections(load("manifest.json"))
    assert load("projections_2027.json") == expected
    assert [r["key"] for r in expected["strategies"]] == ["poseidon_s3", "s4", "s8", "hades_lowvol", "spy"]
    readme = (ROOT / "README.md").read_text()
    assert "## 2027 Projections" in readme
    assert markdown_table(expected) in readme


def test_ui_loader_exports_projections():
    ui = load_ui()
    payload = ui.build_payload(ui.load_dashboard_data(Namespace(results_dir=str(ROOT / "results"))))
    exported = payload["projections"]
    stored = load("projections_2027.json")
    assert exported["year"] == stored["year"]
    assert exported["disclaimer"] == stored["disclaimer"]
    for got, want in zip(exported["strategies"], stored["strategies"], strict=True):
        for field, value in got.items():
            assert value == want[field]
    assert len(exported["strategies"]) == len(stored["strategies"])


@pytest.mark.parametrize("change", ["schema", "missing", "nan", "profit", "months", "stale"])
def test_ui_loader_rejects_invalid_projections(change):
    ui = load_ui()
    raw = copy.deepcopy(load("projections_2027.json"))
    row = raw["strategies"][0]
    if change == "schema":
        raw["schema_version"] = 99
    elif change == "missing":
        del row["lump_sum"]
    elif change == "nan":
        row["worst_drawdown"] = float("nan")
    elif change == "profit":
        row["contributions"]["profit"] += 100
    elif change == "months":
        row["lump_sum"]["monthly"].pop()
    elif change == "stale":
        row["oos_cagr"] += 0.01
    with pytest.raises(ui.DataError):
        ui.validate_projections(raw, load("manifest.json"))
