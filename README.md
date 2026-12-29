# council-quant

Shared quantitative-research tooling for a small trading-research council: a cached market-data loader,
a cost-aware backtest harness with out-of-sample and walk-forward evaluation, performance metrics
(including the Probabilistic and Deflated Sharpe ratios), and a signal runner for the strategies that
survived out-of-sample testing.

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
  strategies/      s4_multifactor.py, s8_lgbm_etf.py (ports of Zeus's passing strategies)
scripts/
  download_data.py data download (or seed from frozen CSV snapshots); no raw data is committed
  reproduce.py     re-runs S4/S8 and compares with Zeus's reported numbers
  make_charts.py   equity-curve, drawdown and rolling-Sharpe PNGs
  make_results_table.py  results table vs SPY
strategies/
  s4_multifactor/README.md, s8_lgbm_etf/README.md   per-strategy write-ups
  failed/README.md                                  strategies that failed, and why
results/           generated tables, comparison and figures
tests/             pytest suite
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
```

## Usage

```bash
make data          # download daily OHLCV from yfinance into .cache/prices (git-ignored)
make test          # pytest
make reproduce     # re-run S4 and S8, write results/reproduction_yfinance.json and comparison
make charts        # results/figures/*.png
make table         # results/results_table.md
make signals       # latest model picks
```

Exact reproduction of Zeus's published numbers requires Zeus's frozen CSV snapshots, because a fresh
yfinance download differs from them at about 1e-6 relative and that is enough to flip a few of S8's
near-tied training labels (see `strategies/s8_lgbm_etf/README.md`):

```bash
python scripts/download_data.py --snapshot-dir /path/to/zeus/data --snapshot-dir /path/to/other/data
python scripts/reproduce.py --offline --label snapshot
python scripts/make_charts.py --label snapshot && python scripts/make_results_table.py --label snapshot
```

Signal runner:

```bash
python -m council_quant.signals                 # both strategies
python -m council_quant.signals --strategy s8 --json
```

## Methodology

- **Timing.** Signals are computed on the close of day *t-1* and executed at the open of day *t*. On an
  execution day the old holdings earn the overnight move, costs are charged on traded turnover, and the new
  holdings earn the open-to-close move.
- **Costs.** One-way turnover = 0.5 * sum |w_new - w_old|. Cost = one-way turnover * 2 * cost_per_side, so a
  full portfolio switch pays a round trip. S4: 10 bps/side (stocks). S8: 5 bps/side (ETFs).
- **Splits.** Warmup 2010; in-sample 2011-2019 (S8 walk-forward starts trading 2015); out-of-sample
  2020-01-01 to 2026-12-28; recent check 2024-2026.
- **Deflated Sharpe.** `DSR = PSR(SR0)` with `SR0` the expected maximum Sharpe of `n_trials` independent
  trials. The implementation is checked against the numerical example in Bailey & Lopez de Prado (2014)
  (DSR 0.9004 for N=100, 0.9505 for N=46). Zeus approximated the cross-trial variance by the sampling
  variance 1/(T-1); we report that convention for comparability **and** a version that uses the observed
  dispersion of the OOS Sharpes across the variants Zeus tested, which deflates much more.
- **Weight convention.** Zeus's engine holds target weights constant between rebalances (daily returns are
  weighted averages of asset returns). The harness also offers `weight_mode="drift"` (buy-and-hold weights
  drift between rebalances). Both are reported.

## Results

See [results/results_table.md](results/results_table.md) and the per-strategy write-ups:
[S4](strategies/s4_multifactor/README.md), [S8](strategies/s8_lgbm_etf/README.md),
[failed strategies](strategies/failed/README.md).

![Equity curves](results/figures/equity_curves.png)
![Drawdowns](results/figures/drawdowns.png)
![Rolling Sharpe](results/figures/rolling_sharpe.png)

## Caveats

- The S4 universe is 99 large caps selected with today's knowledge (survivorship bias).
- Neither passing strategy beats SPY buy-and-hold on Sharpe out of sample, and neither has a deflated
  Sharpe near the conventional 95% confidence level once multiple testing is accounted for.
- Data: Yahoo Finance daily bars, split- and dividend-adjusted.

## License

MIT - see [LICENSE](LICENSE).
