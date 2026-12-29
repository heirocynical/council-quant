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
- **Build & UI:** Vite 6, React 19, TypeScript (strict), Tailwind CSS v4.
- **Data & Charts:** TanStack Table v8 (headless sortable leaderboard), Recharts v3 (SVG equity & drawdown charts), Lucide React (tree-shaken icons).
- **Quality & Testing:** Oxlint, TypeScript (tsc -b), Vitest (unit tests), Playwright (browser smoke test), Ruff (Python scripts).
- **Data pipeline:** Python ui/build.py reads the committed results/ schema through load_dashboard_data(args) and exports typed JSON to ui/src/generated/dashboard.json. Works from a fresh clone with no price cache or results/series/.

## Sections
1. **Top bar:** brand mark, sticky section navigation (accessible at all viewport widths), and Research only badge.
2. **Overview / Hero:** pitch for quant researchers, traders and students; four value pillars; headline out-of-sample snapshot card for all strategies and SPY with researcher & status badges; four-step methodology strip (next-open execution, transaction costs, purged splits, deflated Sharpe).
3. **Strategy leaderboard:** TanStack Table sortable metrics for In-sample, Out-of-sample and Recent periods, showing researcher, status (validated / research), CAGR, Sharpe, Sortino, Max DD, PSR, DSR, DSR*, Trades, Win rate and Profit factor alongside SPY.
4. **Equity curves vs SPY:** Recharts interactive SVG chart of weekly net-of-cost equity curves for all manifest strategies and SPY, with Out-of-sample (2020+), Common window (2015+) and Full history range toggles, Log / Linear scale, series toggles, shaded OOS band, keyboard date scrubbing, live summary, and accessible data table.
5. **Drawdowns:** Recharts area/line drawdown chart (using weekly worst daily drawdown drawdown_min), range and series toggles, keyboard date scrubbing, live summary, and max-drawdown trough cards relative to SPY.
6. **2027 Projections:** hypothetical profit table and monthly profit chart from results/projections_2027.json, with risk disclosures.
7. **Project your own earnings:** interactive calculator from strategy out-of-sample results, preset historical assets or custom assumptions, with seeded client-side Monte Carlo.
8. **Failed strategies:** honest record from results/failed_strategies.json grouped by researcher and council round, showing verdict/status badges, reported metrics, failure reasons, and researcher notes.
9. **Today's signals:** latest target weights from results/signals.json with as-of date, next scheduled rebalance date, schedule note, regime, current holdings vs target diff, and top-ranked scores.
10. **Footer:** prominent research-only / not-financial-advice disclaimer and build metadata.

## Data contract
All input passes through load_dashboard_data(args) in ui/build.py, reading the committed files
documented in results/SCHEMA.md:
- results/manifest.json: drives strategy list, display names, status, researcher, summary, and per-period metrics.
- results/dashboard.json: weekly equity, drawdown, and weekly-worst drawdown (drawdown_min) series.
- results/failed_strategies.json: structured failed/unvalidated strategy sections and notes.
- results/signals.json: latest research signals, as-of date, next scheduled rebalance, and schedule notes.
- results/asset_presets.json: historical statistics for calculator preset assets. Strategy volatility comes from results/reproduction_yfinance.json and results/reproduction_poseidon_hades.json.
- results/projections_2027.json: hypothetical 2027 projections and contribution scenarios.

Returns, drawdowns and rates are fractions (0.12 = 12%). Dates are ISO YYYY-MM-DD.
Invalid required input raises DataError and exits non-zero without overwriting the previous JSON.

## Commands
- Export data + build app: /workspace/quant-env/bin/python ui/build.py
- Export data + build + capture screenshots: /workspace/quant-env/bin/python ui/build.py --screenshots
- Dev server: cd ui && npm run dev
- Type-check + production build: cd ui && npm run build
- Lint: cd ui && npm run lint and /workspace/quant-env/bin/ruff check ui
- Unit tests: cd ui && npm test
- Browser smoke test: cd ui && npm run test:e2e

## Performance & Quality Budgets
- **Gzipped JS + CSS bundle budget:** <= 250 KB total (excluding embedded chart data, or <= 280 KB including weekly data).
- **Runtime network requests:** zero external requests (system font stack, no CDN, no analytics).
- **Accessibility (WCAG 2.2 AA target):** semantic landmarks, ordered headings, keyboard-accessible controls and chart scrubbing, aria-sort, >= 4.5:1 text contrast, prefers-reduced-motion, and forced-colors support.
- **Responsive:** zero horizontal page overflow at 320, 390, 768, 1024 and 1440 px.
- **Console:** zero errors and zero warnings.

## Boundaries and Non-Goals
- Only edit ui/. Never touch the main checkout, add a remote, push, or deploy without approval.
- Never include account numbers, balances, credentials, broker code or order code.
- ui/node_modules/ and ui/dist/ are gitignored; ui/package-lock.json is committed.
- Non-goals: live market feeds, backend server, authentication, order placement, running backtests in the browser.

## HTML & CSS Craft and Styling Architecture

### Why Tailwind CSS v4 + Semantic CSS Custom-Property Tokens

We paired **Tailwind CSS v4** (for layout, spacing, responsive breakpoints, and flex/grid composition) with a **plain-CSS design-token layer** in `src/index.css` (`:root` / `[data-theme="light"]` custom properties, `@container` queries, fluid `clamp()` typography, `prefers-reduced-motion`, `forced-colors`, and `:focus-visible` rules):

- **Why not Tailwind utilities alone?** Dark/light theme switching without duplicating `dark:` utilities across every component, CSS `@container` queries on cards and chart frames, and high-contrast `forced-colors` rules are cleaner and easier to audit as semantic CSS tokens (`--bg`, `--card`, `--text`, `--muted`, `--accent`, `--good`, `--bad`, `--research`).
- **Why not plain CSS alone?** Tailwind v4 compiles to `5.68 KiB` gzipped while keeping grid/flexbox layout, spacing, and responsive breakpoints consistent without a large hand-maintained stylesheet.

### Techniques Applied

- **Semantic HTML5 landmarks & heading hierarchy:** `<header>`, `<nav aria-label="Sections">`, `<main id="main" tabIndex={-1}>`, `<section aria-labelledby>`, `<article>`, `<footer>`, skip link, single `<h1>`, strict `h1 -> h2 -> h3` order.
- **Design tokens:** color, surface, border, status, spacing (`--space-section`), radius (`--radius-sm/md/lg`), and fluid type scale (`--text-hero`, `--text-section`, `--text-lede` via `clamp()`).
- **Container queries:** `container-type: inline-size` (`.cq-container`) adapts snapshot stat rows (`.cq-stat-head`, `.cq-stat-metrics`), chart frame heights (`.cq-chart-frame`), and drawdown trough cards (`.cq-dd-grid`) to each card's own width.
- **Dark & light themes with zero FOUC:** inline pre-paint script in `index.html` resolves `localStorage["cq-theme"]` or `prefers-color-scheme`, sets `data-theme` before first paint, and `useTheme()` + `seriesColorForTheme()` keep both UI and Recharts series at WCAG AA contrast in both themes.
- **Accessibility & responsiveness:** visible `:focus-visible` outlines, `prefers-reduced-motion: reduce`, `forced-colors: active`, keyboard chart date scrubbing with `aria-live="polite"`, and zero horizontal overflow verified down to `320px`.

### Measured Production Bundle (gzipped)

- Code-only JS + CSS: **228.2 KiB** (`index.css` 5.68 KiB, `table.js` 16.89 KiB, `charts.js` 130.68 KiB, `index.js` excl. data 80.7 KiB) — within the `<= 250 KB` budget.
- Embedded `dashboard.json` (168 KB raw): **44.3 KiB** gzipped; total build assets **272.6 KiB** gzipped.
