import json
from pathlib import Path

import pandas as pd

from council_quant.dashboard import chart_points, load_failed_catalog, parse_failed_readme
from council_quant.signals import future_sessions

ROOT = Path(__file__).resolve().parents[1]


def test_chart_points_are_weekly_and_keep_intraweek_drawdown():
    idx = pd.bdate_range("2020-01-01", periods=15)
    # Drop on the Wednesday of the second week, recover by Friday.
    rets = pd.Series(0.0, index=idx)
    rets.iloc[7] = -0.10
    rets.iloc[8] = 0.10 / 0.90
    pts = chart_points(rets)
    assert pts[0]["date"] == str(idx[0].date())
    assert pts[-1]["date"] == str(idx[-1].date())
    assert len(pts) < len(idx)
    worst = min(p["drawdown_min"] for p in pts)
    assert worst <= -0.099
    assert all(p["drawdown_min"] <= p["drawdown"] + 1e-12 for p in pts)


def test_failed_json_matches_readme():
    catalog = load_failed_catalog()
    committed = json.loads((ROOT / "results" / "failed_strategies.json").read_text())
    assert committed == catalog
    keys = [e["key"] for s in catalog["sections"] for e in s["entries"]]
    assert len(keys) == len(set(keys))
    assert "poseidon_s3" in keys and "hades_lowvol" in keys


def test_parser_reads_a_small_table():
    text = """# Failed

## Zeus (IS 2011-2019)

| ID | Strategy | Why it failed |
|---|---|---|
| S1 | Example | Weak |
"""
    parsed = parse_failed_readme(text)
    entry = parsed["sections"][0]["entries"][0]
    assert entry["key"] == "zeus_s1"
    assert entry["status"] == "failed"
    assert entry["reason"] == "Weak"


def test_manifest_covers_ported_and_failed_strategies():
    manifest = json.loads((ROOT / "results" / "manifest.json").read_text())
    by_key = {s["key"]: s for s in manifest["strategies"]}
    for key in ("s4", "s8", "poseidon_s3", "hades_lowvol", "spy"):
        assert by_key[key]["status"] == "research"
        assert by_key[key]["series_file"] == "results/dashboard.json"
        assert by_key[key]["series_key"] == key
        assert "OOS" in by_key[key]["metrics"]
    assert by_key["zeus_s1"]["status"] == "failed"
    assert by_key["zeus_s1"]["series_file"] is None
    assert set(manifest["status_values"]) == {"validated", "research", "failed"}


def test_dashboard_series_are_small_and_aligned_with_manifest():
    dash = json.loads((ROOT / "results" / "dashboard.json").read_text())
    assert (ROOT / "results" / "dashboard.json").stat().st_size < 500_000
    assert dash["frequency"] == "weekly"
    for key in ("s4", "s8", "poseidon_s3", "hades_lowvol", "spy"):
        pts = dash["series"][key]
        assert pts[0]["equity"] > 0
        assert {"date", "equity", "drawdown", "drawdown_min"} <= set(pts[0])


def test_signals_file_has_four_strategies_and_jan4_schedule():
    payload = json.loads((ROOT / "results" / "signals.json").read_text())
    keys = [s["strategy"] for s in payload["signals"]]
    assert keys == ["s4", "s8", "poseidon_s3", "hades_lowvol"]
    assert payload["as_of"] == "2026-12-28"
    for s in payload["signals"]:
        assert s["next_scheduled_rebalance"] == "2027-01-04"
        assert s["is_scheduled_rebalance_signal"] is False


def test_future_sessions_skip_new_years_day():
    sessions = future_sessions(pd.Timestamp("2026-12-28"), 4)
    assert [str(d.date()) for d in sessions] == ["2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04"]
