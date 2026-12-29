# Spec: council-quant results dashboard — V2 (React + TypeScript)

## Purpose
Publish the council's backtest results as a polished, static React + TypeScript portfolio web app
ready for GitHub Pages or local preview. Visitors should see how each strategy performed net of
costs, how it compares with SPY buy-and-hold, which ideas failed, and what the models currently
select. Everything is research only, not financial advice.

## Audience
- Employers reviewing the author's quantitative engineering and frontend portfolio.
- Quant researchers and systematic traders comparing cost-aware strategy results.
- Students learning how to evaluate backtests honestly (including failed trials).

## Stack
- **Build & UI:** Vite 8, React 19, TypeScript (strict), Tailwind CSS v4.
- **Data & Charts:** TanStack Table v8 (headless sortable leaderboard), Recharts v3 (SVG equity & drawdown charts), Lucide React (tree-shaken icons).
- **Quality & Testing:** Oxlint, TypeScript (`tsc -b`), Vitest (unit tests), Playwright (browser smoke test), Ruff (Python scripts).
- **Data pipeline:** Python `ui/build.py` keeps the single `load_dashboard_data(args)` interface and exports typed JSON to `ui/src/generated/dashboard.json`.

## Sections
1. **Top bar:** brand mark, sticky section navigation (accessible at all viewport widths), and `Research only` badge.
2. **Overview / Hero:** clear pitch for quant researchers, traders and students; four value pillars; headline out-of-sample snapshot card against SPY; four-step methodology strip (next-open execution, transaction costs, purged splits, deflated Sharpe).
3. **Strategy leaderboard:** TanStack Table sortable metrics for In-sample, Out-of-sample and Recent periods, toggling Fixed vs Drifting weight conventions, with SPY benchmark row clearly distinguished.
4. **Equity curves vs SPY:** Recharts interactive SVG chart with Full-history / Out-of-sample range, Log / Linear scale, Fixed / Drifting weights, series toggles, shaded OOS band, keyboard date scrubbing, live summary, and accessible data table.
5. **Drawdowns:** Recharts area/line drawdown chart with range and weight toggles, series toggles, keyboard date scrubbing, live summary, and max-drawdown trough cards relative to SPY.
6. **Failed strategies:** honest record of rejected strategies by researcher (Zeus, Poseidon, Hades, earlier rounds) with verdict badges and failure reasons.
7. **Today's signals:** latest target weights, current holdings vs target diff, regime, rebalance schedule, and top-ranked scores with as-of date.
8. **Footer:** prominent research-only / not-financial-advice disclaimer and build metadata.

## Data contract
All input passes through `load_dashboard_data(args)` in `ui/build.py`, returning one validated
`DashboardData` object. `build.py` serializes the compact payload to `ui/src/generated/dashboard.json`,
matching the TypeScript contract in `ui/src/types/dashboard.ts`.

- **Current sources:** `results/reproduction_<label>.json`, `results/series/<id>_<label>[_drift].csv`, `python -m council_quant.signals --json --offline`, and `ui/failed_strategies.md`.
- **Upcoming sources:** Artemis is adding `results/manifest.json`, `dashboard.json` or per-strategy CSVs, `failed_strategies.json` and `signals.json`. Switching to them will only require adding one loader function in `ui/build.py` returning `DashboardData`.
- Returns, drawdowns and rates are fractions (`0.12` = 12%). Dates are ISO `YYYY-MM-DD`.
- Invalid required input raises `DataError` and exits non-zero without overwriting the previous JSON.

## Commands
- Export data + build app: `/workspace/quant-env/bin/python ui/build.py`
- Export data + build + capture screenshots: `/workspace/quant-env/bin/python ui/build.py --screenshots`
- Dev server: `cd ui && npm run dev`
- Type-check + production build: `cd ui && npm run build`
- Lint: `cd ui && npm run lint` and `/workspace/quant-env/bin/ruff check ui`
- Unit tests: `cd ui && npm test`
- Browser smoke test: `cd ui && npm run test:e2e`

## Performance & Quality Budgets
- **Gzipped JS + CSS bundle budget:** <= 250 KB total (excluding embedded historical price series data, or <= 320 KB including data).
- **Runtime network requests:** zero external requests (system font stack, no CDN, no analytics).
- **Accessibility (WCAG 2.2 AA target):** semantic landmarks, ordered headings, keyboard-accessible controls and chart scrubbing, `aria-sort`, >= 4.5:1 text contrast, `prefers-reduced-motion`, and `forced-colors` support.
- **Responsive:** zero horizontal page overflow at 320, 390, 768, 1024 and 1440 px.
- **Console:** zero errors and zero warnings.

## Boundaries and Non-Goals
- Only edit `ui/`. Never touch the main checkout, add a remote, push, or deploy without approval.
- Never include account numbers, balances, credentials, broker code or order code.
- `ui/node_modules/` and `ui/dist/` are gitignored; `ui/package-lock.json` is committed.
- Non-goals: live market feeds, backend server, authentication, order placement, running backtests in the browser.
