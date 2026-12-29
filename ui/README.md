# council-quant dashboard

See [SPEC.md](SPEC.md) for the purpose, sections and data contract.

A static, single-file results dashboard for the council-quant research repo. It shows the
strategy leaderboard, equity curves and drawdowns against SPY buy-and-hold, the record of
failed strategies, and the latest model signals.

> Research only. Not financial advice. Backtested results are hypothetical and do not predict future returns.

## Build

From the repository root, using the quant environment:

```bash
/workspace/quant-env/bin/python ui/build.py
```

This writes `ui/site/index.html`. The page is self-contained (CSS, JavaScript and data are
inlined, charts are drawn as SVG, no CDN), so it works when opened directly from disk and
can be served as-is by GitHub Pages later.

To rebuild and refresh the preview screenshots in one step:

```bash
/workspace/quant-env/bin/python ui/build.py --screenshots
```

Screenshots go to `/workspace/council-quant-preview/dashboard-*.png` (outside the repo):
overview, leaderboard, equity vs SPY, drawdowns, failed strategies, today's signals, the full
desktop page (1440 px wide) and a full mobile-width page (390 px). Capture uses headless
Google Chrome over the DevTools protocol and needs the `websockets` package, which is in
`/workspace/quant-env`. Only files starting with `dashboard-` are written.

## View

Open `ui/site/index.html` in a browser, or serve the folder:

```bash
python -m http.server --directory ui/site 8000
```

## Options

| Flag | Meaning |
|---|---|
| `--label snapshot\|yfinance\|auto` | Which `results/reproduction_<label>.json` to use. `auto` prefers `snapshot`. |
| `--series-dir PATH` | Directory of daily return CSVs. Default: `results/series/`. |
| `--signals-json PATH` | Use a saved signals JSON file instead of running the signals CLI. |
| `--no-signals` | Skip the signals CLI and use `latest_signal` stored in the results JSON. |
| `--cache-dir PATH` | Price cache passed to the signals CLI. |
| `--out PATH` | Output HTML path (default `ui/site/index.html`). |
| `--preview-dir PATH` | Screenshot output directory (default `/workspace/council-quant-preview`). |

## Data sources

- `results/reproduction_<label>.json`: per-period metrics for each strategy (fixed and
  drifting weight conventions) and for SPY, plus pass/fail flags.
- `results/series/<strategy>_<label>.csv` and `<strategy>_<label>_drift.csv`: daily net
  returns, compounded into equity and drawdown curves. This folder is git-ignored, so it
  exists only after `scripts/reproduce.py` has run. When building from a linked git worktree
  that lacks it, the build falls back to the main worktree's `results/series/`. If no series
  are found the charts show an empty-state message and the rest of the page still builds.
- `python -m council_quant.signals --json --offline`: latest signals. If the CLI cannot run
  (for example no price cache), the build falls back to `latest_signal` in the results JSON.
  The price cache is looked up in `.cache/prices`, then in the main worktree's cache.
- `ui/failed_strategies.md`: a copy of `strategies/failed/README.md`, kept here so the
  dashboard's inputs stay within `results/` and the signals output. Refresh the copy if the
  failed-strategy record changes.

Strategies are discovered from the results JSON, so newly added strategies appear in the
leaderboard, charts and hero automatically, as long as their series follow the
`<key>_<label>.csv` naming.

## Files

```
ui/
  SPEC.md                requirements and data contract
  build.py               reads results and signals, writes site/index.html
  capture.py             headless-Chrome screenshots of each section
  template.html          page structure
  styles.css             dark theme, responsive layout
  app.js                 tables, sorting, SVG charts, signals rendering
  failed_strategies.md   vendored failed-strategy record
  site/index.html        generated dashboard
```

The dashboard never reads account data and contains no broker or order code. Signal fields
are whitelisted to research outputs (tickers, target weights, rankings, dates).

All sources are read by `load_dashboard_data()` in `ui/build.py`, which returns and validates a
normalized `DashboardData` object. Supporting the upcoming `results/manifest.json`,
`dashboard.json`, `failed_strategies.json` and `signals.json` only requires a new loader that
returns the same object.
