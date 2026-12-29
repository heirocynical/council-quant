# Spec: council-quant results dashboard — V1

## Purpose
Publish the council's backtest results as one static page that opens from disk or any static host.
Visitors should see how each strategy performed after costs, how it compares with SPY, which ideas
failed, and what the models currently select. Everything is research only, not financial advice.

## Audience
- Employers reviewing the author's portfolio.
- Quant researchers and systematic traders comparing strategies.
- Students learning how to evaluate backtests honestly.

## Sections
1. **Overview:** project benefits, cost-aware next-open execution, purged splits, deflated Sharpe, and headline out-of-sample results.
2. **Leaderboard:** sortable metrics for in-sample, out-of-sample and recent periods, with fixed or drifting weights.
3. **Equity curves vs SPY** and 4. **Drawdowns:** interactive SVG charts with series toggles and text alternatives.
5. **Failed strategies:** rejected ideas and the reasons they were rejected.
6. **Today's signals:** model target weights with an as-of date.
7. **Footer:** research-only disclaimer.

## Data contract
All input passes through `load_dashboard_data(args)` in `ui/build.py` and returns one normalized
`DashboardData` object. Assembly and rendering never read input files.

| Field | Content |
|---|---|
| `label`, `data_source` | Results run label and data source |
| `strategies` | Keyed by strategy id: optional `name`, `fixed` and `drift` metrics per period (`IS`, `OOS`, `REC`), `passed`, `failed_criteria` |
| `benchmark_spy` | SPY metrics per period |
| `returns` | Daily net returns per convention (`fixed`, `drift`) and series id, including `spy`: dates plus values |
| `signals`, `signal_source` | Whitelisted research fields: strategy, as-of date, weights, rankings, rebalance dates |
| `failed` | Intro and sections containing notes and tables |

Returns, drawdowns and rates are fractions (0.12 = 12%). Dates are ISO `YYYY-MM-DD`.
Invalid required input raises `DataError` and leaves the previous page untouched. Optional missing
series produce a logged warning and an empty state.

**Current sources:** `results/reproduction_<label>.json`, `results/series/<id>_<label>[_drift].csv`,
`python -m council_quant.signals --json --offline`, and `ui/failed_strategies.md`.

**Upcoming sources:** Artemis is adding `results/manifest.json`, `dashboard.json` or per-strategy
CSVs, `failed_strategies.json` and `signals.json`. Once those files exist and their format is known,
add a loader that maps them to `DashboardData`. Do not switch to them before then.

## Acceptance
- `/workspace/quant-env/bin/python ui/build.py --screenshots` builds the page and captures `dashboard-*.png`.
- The page has no network dependencies and no console errors or warnings.
- WCAG 2.2 AA target: landmarks, ordered headings, keyboard access, visible focus, sufficient contrast, chart text alternatives, reduced motion.
- Usable at 320, 768, 1024 and 1440 px widths.
- Page weight budget: 400 KB or less uncompressed.

## Boundaries and non-goals
- Only edit `ui/`. Never push, add a remote, or deploy without approval.
- Never include account data, balances, credentials, broker code or order code.
- Non-goals: live data, a backend server, user accounts, trading or order placement, running backtests from the browser, frontend frameworks.
