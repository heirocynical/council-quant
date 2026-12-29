# Frontend References & Credits

Research conducted before porting the `council-quant` dashboard to React + TypeScript.
Only permissive licenses (MIT, Apache-2.0, ISC) were selected for dependencies or design patterns.
No third-party source code was copied verbatim.

## Libraries Used

| Project | Stars (checked) | License | Role in `council-quant` |
|---|---:|---|---|
| [shadcn-ui/ui](https://github.com/shadcn-ui/ui) | 131,935 | MIT | Design-system pattern: semantic CSS custom properties (`--bg`, `--card`, `--border`, `--accent`), composable `Card`, `Badge`, `SegmentedControl` primitives, and consistent focus-ring conventions. |
| [tailwindlabs/tailwindcss](https://github.com/tailwindlabs/tailwindcss) | 99,343 | MIT | Utility-first styling, responsive grid breakpoints, `tabular-nums`, and `forced-colors` / `motion-reduce` variants. |
| [TanStack/table](https://github.com/TanStack/table) | 28,920 | MIT | Headless typed sorting state for the Strategy Leaderboard, keeping full control over semantic `<table>`, `<th scope>`, and `aria-sort`. |
| [recharts/recharts](https://github.com/recharts/recharts) | 27,991 | MIT | Declarative SVG equity and drawdown charts (`LineChart`, `AreaChart`, `ReferenceArea` for the out-of-sample band, log/linear scales, custom dark tooltip). |
| [lucide-icons/lucide](https://github.com/lucide-icons/lucide) | 26,840 | ISC | Crisp, tree-shaken 16–18px vector icons for methodology cards, sort indicators, and status badges. |

## Design & Layout References

| Project | Stars (checked) | License | What was borrowed |
|---|---:|---|---|
| [tremorlabs/tremor](https://github.com/tremorlabs/tremor) / [tremor-npm](https://github.com/tremorlabs/tremor-npm) | 3,807 / 16,463 | Apache-2.0 | Financial KPI card hierarchy (label, tabular primary figure, muted comparison delta), compact pill badges, and chart cards pairing top-bar series toggles with range controls. |
| [OpenBB-finance/design-system](https://github.com/OpenBB-finance/design-system) | 30 | MIT | Dark financial-terminal contrast discipline: deep slate canvas, subtle 1px borders instead of heavy drop shadows, muted benchmark styling (dashed slate SPY line) so active strategies stand out without visual noise. |
| [simonro/edge-scanner](https://github.com/simonro/edge-scanner) | 210 | MIT | Dense, scannable equity-research layout with monospace tickers, right-aligned numeric columns, and clear regime / rebalance metadata. |
| [theBigGavin/marketingdashboard](https://github.com/theBigGavin/marketingdashboard) | 765 | MIT | Single-screen market-research cockpit pacing: headline snapshot beside value proposition, followed by tabular comparison and time-series drilldowns. |

## Considered & Not Used

- **[tradingview/lightweight-charts](https://github.com/tradingview/lightweight-charts)** (18,546 stars, Apache-2.0): Excellent canvas financial charts, but requires TradingView attribution in the UI and offers less direct DOM/ARIA integration than Recharts SVG for multi-strategy equity and drawdown comparisons.
- **[ghostfolio/ghostfolio](https://github.com/ghostfolio/ghostfolio)** (9,918 stars, AGPL-3.0): Reviewed only conceptually; AGPL-3.0 is incompatible with this repo's MIT license, so no code or assets were reused.
