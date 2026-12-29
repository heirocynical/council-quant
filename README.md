# council-quant

Shared quantitative-research tooling for a small trading-research council: a cached market-data loader,
a cost-aware backtest harness with out-of-sample and walk-forward evaluation, performance metrics
(including the Probabilistic and Deflated Sharpe ratios), and a signal runner for four research strategies.
All four are **research, not validated**: each trails SPY buy-and-hold out of sample.

> **Research only - not investment advice.** Everything in this repository is historical simulation and
> educational material. Backtested results are hypothetical, depend on data and modelling choices, and do
> not predict future returns. Nothing here is a recommendation to buy or sell any security. The code does
> not connect to any broker and cannot place orders.

## What's inside

```
council_quant/
  data.py          cached yfinance loader (parquet cache, explicit inclusive date ranges, offline mode)
  backtest.py      scheduled-rebalance harness: next-open execution, turnover costs, fixed/drift weights
  metrics.py       CAGR, Sharpe, Sortino, max drawdown, turnover, PSR, Deflated Sharpe (Bailey & LdP 2014)
  splits.py        train/test and walk-forward splits with purge gaps + leakage assertions
  evaluation.py    IS / OOS / recent-period summaries and Zeus's PASS criteria
  signals.py       signal-runner CLI (python -m council_quant.signals)
  seeds.py         global seed control
  dashboard.py     exports dashboard data
  projections.py   hypothetical 2027 projections from out-of-sample results
  strategies/      s4_multifactor.py, s8_lgbm_etf.py, poseidon_s3_sector_dm.py, hades_lowvol_etf.py
scripts/
  download_data.py data download (or seed from frozen CSV snapshots); no raw data is committed
  reproduce.py     re-runs S4/S8 and compares with Zeus's reported numbers
  reproduce_poseidon_hades.py  re-runs Poseidon S3 and Hades low-vol against SPY
  make_charts.py   S4/S8 equity-curve, drawdown and rolling-Sharpe PNGs
  make_results_table.py  S4/S8 results table vs SPY
  make_dashboard.py  exports data for all four strategies to the dashboard files
strategies/
  s4_multifactor/, s8_lgbm_etf/                 S4 and S8 write-ups (README.md)
  poseidon_s3_sector_dm/, hades_lowvol_etf/     Poseidon and Hades write-ups (README.md)
  failed/README.md                                  strategies that failed, and why
results/           generated tables, comparisons, figures and dashboard data
tests/             pytest suite (63 tests)
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
```

## Usage

```bash
make data          # download daily OHLCV from yfinance into .cache/prices (git-ignored)
make test          # pytest (63 tests)
make lint          # ruff check .
make reproduce     # re-run S4 and S8, write results/reproduction_yfinance.json and comparison
make charts        # results/figures/*.png
make table         # results/results_table.md
make signals       # latest model picks for all four strategies -> results/signals.json
make asset-presets # historical asset statistics -> results/asset_presets.json
make projections   # hypothetical 2027 projections -> results/projections_2027.json
make dashboard     # reproduce Poseidon/Hades and regenerate dashboard data (offline)
```

Exact reproduction of Zeus's published numbers requires Zeus's frozen CSV snapshots, because a fresh
yfinance download differs from them at about 1e-6 relative and that is enough to flip a few of S8's
near-tied training labels (see `strategies/s8_lgbm_etf/README.md`):

```bash
python scripts/download_data.py --snapshot-dir /path/to/zeus/data --snapshot-dir /path/to/other/data
python scripts/reproduce.py --offline --label snapshot
python scripts/make_charts.py --label snapshot && python scripts/make_results_table.py --label snapshot
```

Poseidon S3 and Hades low-vol fetch their own earlier price history unless run offline. After that initial
fetch, both can run from the cache:

```bash
python scripts/reproduce_poseidon_hades.py --offline
```

Signal runner:

```bash
python -m council_quant.signals                 # all four strategies
python -m council_quant.signals --strategy s8 --json
python -m council_quant.signals --strategy poseidon_s3 --json
python -m council_quant.signals --strategy hades_lowvol --json
```

## Strategies

- [S4: multi-factor stocks](strategies/s4_multifactor/README.md) (Zeus): every 21 trading days, holds the
  five highest-scoring stocks by momentum, low volatility and short-term pullback. Moves to SHY when SPY
  is at or below its 200-day moving average.
- [S8: walk-forward LightGBM ETFs](strategies/s8_lgbm_etf/README.md) (Zeus): retrains a classifier each year
  and holds up to three ETFs with a predicted probability above 50% of beating the median and rising;
  otherwise holds SHY.
- [Poseidon S3: sector dual momentum](strategies/poseidon_s3_sector_dm/README.md): at each month-end,
  selects the three sectors with the best average 63-, 126- and 252-day returns. A sector that does not beat
  SHY is replaced by SHY.
- [Hades: low-volatility ETF rotation](strategies/hades_lowvol_etf/README.md): at each month-end, selects the
  four ETFs with the lowest 63-day volatility and weights them by inverse volatility. An ETF below its
  200-day moving average is replaced by SHY.

Rejected and marginal strategies are documented in [failed strategies](strategies/failed/README.md).

## Methodology

- **Timing.** Signals are computed on the close of day *t-1* and executed at the open of day *t*. On an
  execution day the old holdings earn the overnight move, costs are charged on traded turnover, and the new
  holdings earn the open-to-close move.
- **Costs.** One-way turnover = 0.5 * sum |w_new - w_old|. Cost = one-way turnover * 2 * cost_per_side, so a
  full portfolio switch pays a round trip. S4 and Poseidon S3: 10 bps/side. S8 and Hades low-vol: 5 bps/side.
- **Splits.** S4 and S8: warmup 2010; in-sample 2011-2019 (S8 walk-forward starts trading 2015);
  out-of-sample 2020-01-01 to 2026-12-28. Poseidon S3: in-sample 2006-2017; out-of-sample 2018 to
  2026-12-28. Hades low-vol: in-sample 2008-2018; out-of-sample 2019 to 2026-12-28. All four also have a
  recent check for 2024-2026.
- **Deflated Sharpe.** `DSR = PSR(SR0)` with `SR0` the expected maximum Sharpe of `n_trials` independent
  trials. The implementation is checked against the numerical example in Bailey & Lopez de Prado (2014)
  (DSR 0.9004 for N=100, 0.9505 for N=46). Zeus approximated the cross-trial variance by the sampling
  variance 1/(T-1); we report that convention for comparability **and** a version that uses the observed
  dispersion of the OOS Sharpes across the variants Zeus tested, which deflates much more. For Poseidon
  and Hades, a second value uses a broader estimate of the configurations each researcher searched.
- **Weight convention.** By default, the harness holds target weights constant between rebalances (daily returns are
  weighted averages of asset returns). The harness also offers `weight_mode="drift"` (buy-and-hold weights
  drift between rebalances). Both are reported.

## Results

**All four strategies trail SPY buy-and-hold on CAGR and Sharpe out of sample. All four are labeled
`research`, not `validated`.** Reproducing a backtest shows that the calculation is repeatable; it does not
establish a reliable trading edge.

Out-of-sample results below come from [results/manifest.json](results/manifest.json), which uses yfinance
data, and are net of transaction costs. Each SPY comparison covers the same period as the strategy.
All periods end on 2026-12-28.

| Strategy | OOS | CAGR | Sharpe | Max DD | SPY CAGR | SPY Sharpe |
|---|---|---:|---:|---:|---:|---:|
| [S4](strategies/s4_multifactor/README.md) | 2020-2026 | 11.61% | 0.68 | -28.74% | 14.22% | 0.76 |
| [S8](strategies/s8_lgbm_etf/README.md) | 2020-2026 | 11.79% | 0.72 | -29.22% | 14.22% | 0.76 |
| [Poseidon S3](strategies/poseidon_s3_sector_dm/README.md) | 2018-2026 | 11.39% | 0.72 | -25.34% | 13.70% | 0.77 |
| [Hades low-vol](strategies/hades_lowvol_etf/README.md) | 2019-2026 | 7.30% | 0.80 | -15.95% | 16.22% | 0.88 |

Poseidon S3 and Hades low-vol had smaller out-of-sample maximum drawdowns than SPY (-33.72% in their
respective periods), but none of the four reaches the conventional 95% deflated Sharpe threshold.

| Strategy | Status | OOS deflated Sharpe | Stricter deflated Sharpe |
|---|---|---:|---|
| [S4](strategies/s4_multifactor/README.md) | research | 60.9% (9 trials) | 32.0% using cross-trial Sharpe variance |
| [S8](strategies/s8_lgbm_etf/README.md) | research | 65.6% (9 trials) | 34.8% using cross-trial Sharpe variance |
| [Poseidon S3](strategies/poseidon_s3_sector_dm/README.md) | research | 80.4% (6 trials) | 53.7% (30 trials) |
| [Hades low-vol](strategies/hades_lowvol_etf/README.md) | research | 82.9% (6 trials) | 58.0% (29 trials) |

S4 and S8 reproduce Zeus's numbers exactly on his frozen snapshots. The S4/S8
[results table](results/results_table.md) uses those snapshots, so S8's figures there differ from the
yfinance results above. The charts below show S4 and S8 against SPY. Poseidon's and Hades' reproduction details are in
[results/reproduction_poseidon_hades.json](results/reproduction_poseidon_hades.json).

![S4 and S8 equity curves](results/figures/equity_curves.png)
![S4 and S8 drawdowns](results/figures/drawdowns.png)
![S4 and S8 rolling Sharpe](results/figures/rolling_sharpe.png)

## 2027 Projections

**These figures are hypothetical averages from past out-of-sample results, not promises.** They show the
profit for 2027 if each strategy and SPY repeated its historical out-of-sample CAGR, compounded monthly.

| Strategy | $1,000 invested | $40 start + $75/week | Worst drop on $1,000 |
|---|---:|---:|---:|
| Poseidon S3 sector momentum | +$114 | +$204 | −$253 |
| Zeus S4 multi-factor stocks | +$116 | +$208 | −$287 |
| Zeus S8 machine-learning ETFs | +$118 | +$211 | −$292 |
| Hades low-volatility rotation | +$73 | +$132 | −$159 |
| SPY buy and hold (benchmark) | +$142 | +$254 | −$337 |

- **$1,000 invested:** a single $1,000 held for all of 2027.
- **$40 start + $75/week:** starts with $40 and adds $75 per week for 52 weeks ($3,900), for a total of
  $3,940. Weekly contributions are grouped into $325 added at the end of each month. Profit is the final value
  above all $3,940 deposited.
- **Worst drop on $1,000:** the historical out-of-sample maximum drawdown applied to $1,000. This is a
  peak-to-trough decline, not necessarily a full-year loss.

A bad year can lose money, as the worst-drop column illustrates, and future losses could be larger than
those seen in the past. **None of the four strategies beat holding SPY out of sample.** The strategies'
out-of-sample periods differ, and each uses its own period's CAGR; SPY uses 2020-2026. The historical returns
are net of the backtest's transaction costs; the projections exclude taxes and any additional costs.
All amounts are hypothetical examples.

Research only, not financial advice.

Generated from [results/manifest.json](results/manifest.json) into
[results/projections_2027.json](results/projections_2027.json) by `make projections`.

## Earnings calculator

The dashboard's **Project your own earnings** panel accepts a starting amount, optional weekly or monthly
contributions, and a horizon from 1 month to 10 years. Choose one of the four council strategies, the SPY
benchmark, 14 popular assets, or a custom asset with your own annual return, volatility and worst drawdown.
It shows the final value, total deposits, profit or loss above deposits, the 10th, 50th and 90th percentiles
from 1,000 seeded lognormal simulations, the probability of losing money, drawdown impact and a fan chart.
Everything runs in the browser without external requests.

Contributions are added at the end of each week or month (52 weeks per year). The simulation uses the CAGR
as the median price growth. The worst-drawdown figures apply the selected drawdown to the starting balance
and, separately, to the expected final value. Taxes, inflation and additional fees are excluded.

Preset statistics come from adjusted closing prices downloaded with yfinance for **2016-12-28 to 2026-12-28**;
ETH-USD starts on 2017-11-09, when its data becomes available. Volatility uses 252 periods per year, or 365
for cryptocurrencies. Council strategies and the separate SPY benchmark use their out-of-sample periods.

```bash
make asset-presets    # download or reuse cached prices and write results/asset_presets.json
```

Use `python scripts/make_asset_presets.py --offline` to regenerate from the cache only.

These projections are hypothetical, based on past data, and are not a promise. The preset assets are mostly
survivorship-biased winners. Research only, not financial advice.

## Dashboard data

The dashboard reads generated files in `results/`. Their fields are documented in
[results/SCHEMA.md](results/SCHEMA.md), and tests check that the exported files stay consistent.

| File | Contents |
|---|---|
| [results/manifest.json](results/manifest.json) | Strategy names, research status, metrics and links to the other data files |
| [results/dashboard.json](results/dashboard.json) | Weekly equity and drawdown series for all four strategies and SPY |
| [results/failed_strategies.json](results/failed_strategies.json) | Rejected and marginal strategies, parsed from their write-up |
| [results/signals.json](results/signals.json) | Latest research signals and rebalancing schedules |
| [results/projections_2027.json](results/projections_2027.json) | Hypothetical 2027 profit scenarios for the four strategies and SPY |
| [results/asset_presets.json](results/asset_presets.json) | Historical statistics for the earnings calculator's preset assets |

`make dashboard` regenerates most of these files from cached data. Regenerate `results/asset_presets.json` separately with `make asset-presets`.

## Tests

The test suite contains 63 tests covering the data loader, backtest costs and timing, performance metrics,
data splits, Poseidon and Hades, dashboard exports, and 2027 projections. Run `make test` and `make lint` locally;
[GitHub Actions](.github/workflows/ci.yml) runs the same ruff and pytest checks.

## Caveats

- The S4 universe is 99 large caps selected with today's knowledge (survivorship bias).
- All four strategies trail SPY buy-and-hold on both CAGR and Sharpe out of sample, and none has a deflated
  Sharpe at the conventional 95% confidence level once multiple testing is accounted for. All are research,
  not validated.
- Poseidon S3 and Hades low-vol decide their next monthly trades at month-end. A signal computed before
  the month-end close can still change before execution.
- Data: Yahoo Finance daily bars, split- and dividend-adjusted.

## License

MIT - see [LICENSE](LICENSE).
