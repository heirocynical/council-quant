"""Dashboard artifacts for the results UI: chart series, manifest and failed-strategy export.

Research only - not investment advice.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parents[1]
FAILED_README = ROOT / "strategies" / "failed" / "README.md"


def chart_points(returns: pd.Series, start: str | None = None, digits: int = 4) -> list[dict]:
    """Weekly chart points: last session of each week, plus the first and last day.

    equity starts at 1.0 on the first included day. drawdown is the daily drawdown on
    that date. drawdown_min is the worst daily drawdown inside that week, so a
    weekly sample does not hide an intra-week low.
    """
    r = returns.dropna()
    if start is not None:
        r = r.loc[start:]
    if r.empty:
        return []
    equity = (1.0 + r).cumprod()
    drawdown = equity / equity.cummax() - 1.0
    weeks = equity.index.to_period("W")
    week_min = drawdown.groupby(weeks).transform("min")
    week_ends = equity.groupby(weeks).tail(1).index
    keep = week_ends.union(pd.DatetimeIndex([equity.index[0], equity.index[-1]]))
    out = []
    for dt in keep:
        out.append({
            "date": str(pd.Timestamp(dt).date()),
            "equity": round(float(equity.loc[dt]), digits),
            "drawdown": round(float(drawdown.loc[dt]), digits),
            "drawdown_min": round(float(week_min.loc[dt]), digits),
        })
    return out


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_sep(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c) and any(cells)


def parse_failed_readme(text: str) -> dict:
    """Parse strategies/failed/README.md into structured sections."""
    sections: list[dict] = []
    current: dict | None = None
    lines = text.splitlines()
    i = 0
    para: list[str] = []

    def flush_para():
        nonlocal para
        if current is not None and para:
            current["notes"].append(" ".join(para).strip())
        para = []

    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            flush_para()
            current = {"title": line[3:].strip(), "entries": [], "notes": []}
            sections.append(current)
            i += 1
            continue
        if current is None:
            i += 1
            continue
        if line.startswith("|"):
            flush_para()
            header = _split_row(line)
            i += 1
            if i < len(lines) and lines[i].startswith("|") and _is_sep(_split_row(lines[i])):
                i += 1
            while i < len(lines) and lines[i].startswith("|"):
                cells = _split_row(lines[i])
                row = dict(zip(header, cells))
                current["entries"].append(_entry_from_row(current["title"], row))
                i += 1
            continue
        if line.startswith("- "):
            flush_para()
            item = [line[2:].strip()]
            i += 1
            while i < len(lines) and lines[i].startswith("  "):
                item.append(lines[i].strip())
                i += 1
            current["entries"].append(_entry_from_bullet(current["title"], " ".join(item)))
            continue
        if line.strip() == "":
            flush_para()
        else:
            para.append(line.strip())
        i += 1
    flush_para()
    return {
        "schema_version": SCHEMA_VERSION,
        "source": "strategies/failed/README.md",
        "sections": sections,
    }


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:80]


def _entry_from_row(section: str, row: dict) -> dict:
    ident = row.get("ID")
    name = row.get("Strategy", "")
    reason = row.get("Why it failed") or row.get("Why") or row.get("Why it is not validated") or ""
    researcher_verdict = row.get("Verdict")
    reproduced_not_validated = "not validated" in section.lower()
    status = "research" if reproduced_not_validated else "failed"
    if ident and reproduced_not_validated:
        key = _slug(ident)
    elif ident:
        key = _slug(section.split("(")[0].strip() + "_" + ident)
    else:
        key = _slug(section.split("(")[0].strip() + "_" + name)
    entry = {
        "key": key,
        "id": ident,
        "name": name,
        "section": section,
        "status": status,
        "reason": reason,
        "metrics": {},
    }
    if researcher_verdict:
        entry["researcher_verdict"] = researcher_verdict
    for col, val in row.items():
        if col in {"ID", "Strategy", "Why it failed", "Why", "Why it is not validated", "Verdict"}:
            continue
        entry["metrics"][col] = val
    return entry


def _entry_from_bullet(section: str, text: str) -> dict:
    if ":" in text:
        name, reason = text.split(":", 1)
    else:
        name, reason = text, ""
    return {
        "key": _slug(section.split("(")[0].strip() + "_" + name),
        "id": None,
        "name": name.strip(),
        "section": section,
        "status": "failed",
        "reason": reason.strip(),
        "metrics": {},
    }


def load_failed_catalog(path: Path | None = None) -> dict:
    p = path or FAILED_README
    return parse_failed_readme(p.read_text())


def dump_json(path: Path, payload: dict, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    else:
        text = json.dumps(payload, indent=2, ensure_ascii=False)
    path.write_text(text + "\n")
