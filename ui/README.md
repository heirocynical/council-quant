# council-quant Dashboard (React + TypeScript)

Static portfolio-grade React + TypeScript dashboard for `council-quant` backtest results, equity curves, drawdowns, failed strategies, and paper-trade signals.

## Stack

- **React 19 + TypeScript 5.8** bundled with **Vite 6** (`base: "./"` for portable static hosting)
- **Tailwind CSS v4** + semantic CSS custom-property design tokens (`src/index.css`)
- **Recharts 3** for theme-aware equity and drawdown charts with OOS shading and keyboard scrubbing
- **TanStack Table v8** for the sortable strategy leaderboard
- **Vitest** (unit tests) + **Playwright** (E2E smoke test) + **Oxlint**

## Build & Preview

```bash
# 1. Regenerate typed JSON from results/ and build ui/dist/
/workspace/quant-env/bin/python ui/build.py

# 2. Or build + capture all 11 preview PNGs (9 dark + 2 light)
/workspace/quant-env/bin/python ui/build.py --screenshots

# 3. Preview locally
cd ui && npm run preview
```

## Tests & Lint

```bash
cd ui
npm test          # Vitest unit tests
npm run test:e2e  # Playwright smoke test (1440px + 320px, dark/light toggle, sorting, zero errors)
npm run lint      # Oxlint
```

See `ui/SPEC.md` for the data contract, styling architecture, and performance/accessibility budgets, and `ui/REFERENCES.md` for open-source references.
