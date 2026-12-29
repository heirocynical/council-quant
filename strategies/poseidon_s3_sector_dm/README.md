# Poseidon S3: sector ETF dual momentum

*Research only - not investment advice.*

**Status: research.** The backtest reproduces, but the result is not treated as a validated edge.

## Rule

Universe: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, plus SHY.

At the close of the last trading day of each month, score each sector by the average of its 63-, 126- and 252-day returns. Hold the top 3 at equal weight. A slot whose sector score does not beat SHY's score goes to SHY. Execute at the next trading day's open. Cost: 10 bps per side. Weights are held fixed between rebalances, matching Poseidon.

Port: `council_quant/strategies/poseidon_s3_sector_dm.py`.

## Reproduction

Run `python scripts/reproduce_poseidon_hades.py --offline`. Output: `results/reproduction_poseidon_hades.json`.

Frozen Poseidon data and fresh yfinance gave the same figures.

| Window | CAGR | Sharpe | Max DD | SPY CAGR | SPY Sharpe | SPY max DD |
|---|---:|---:|---:|---:|---:|---:|
| IS 2006-2017 | 7.14% | 0.531 | -23.16% | 8.77% | 0.532 | -55.19% |
| OOS 2018-2026 | 11.39% | 0.724 | -25.34% | 13.70% | 0.770 | -33.72% |
| 2024-2026 | 14.33% | 0.991 | -17.81% | 17.28% | 1.068 | -18.76% |

Poseidon reported IS CAGR 7.12%, Sharpe 0.53, max DD -23.16%, and OOS CAGR 11.39%, Sharpe 0.724, max DD -25.34%. OOS daily returns match exactly. IS CAGR differs by 0.02 percentage points because this harness is in cash before the first rebalance, while Poseidon holds SHY from the start.

Out-of-sample trades under Poseidon's trade definition: 107 trades, win rate 62.62%, profit factor 1.801, matching the report. The harness trade window excludes both the entry and exit rebalance days, so its win rate and profit factor differ slightly (63.55% and 1.69).

## Multiple testing

| Window | PSR | DSR, n=6 (Poseidon) | DSR, n=30 (broader Poseidon search) |
|---|---:|---:|---:|
| IS | 96.6% | 70.3% | 40.8% |
| OOS | 98.4% | 80.4% | 53.7% |
| 2024-2026 | 95.2% | 65.5% | 36.1% |

Poseidon used n_trials = 6. S3 itself was compared across 5 configurations. Across Poseidon's files the search is on the order of 30 configurations. Neither deflated Sharpe reaches 95%.

## Checks

- Perturbing prices after 2020-06-30 did not change any earlier target weights.
- Sector ETFs, so single-stock survivorship is not the issue. XLRE and XLC are outside the universe.
- Cost sensitivity, OOS: 5 bps CAGR 11.73% / Sharpe 0.742; 20 bps CAGR 10.69% / Sharpe 0.687.
- Letting weights drift between rebalances: OOS CAGR 11.29%, Sharpe 0.724.

## Why not validated

The strategy reproduces and is profitable out of sample, with a smaller drawdown than SPY. It trails SPY on OOS CAGR and Sharpe, and the deflated Sharpe is below 95% even under Poseidon's own trial count.

## January 4, 2027

Rebalances execute at the open of the first trading day of the month, using the prior month-end close. The last execution was 2026-12-01. December 28, 2026 is not a month-end close. The signal that trades at the January 4, 2027 open is the December 31, 2026 close, which is not in the data ending December 28.

As of the December 28 close the model target is XLE, XLV and XLP at one third each, the same as the position held since December 1. That ranking can still change before the December 31 close.
