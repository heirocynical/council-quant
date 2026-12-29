# Hades: low-volatility ETF rotation

*Research only - not investment advice.*

**Status: research.** The backtest reproduces, but the result is not treated as a validated edge.

## Rule

Selected variant: PureLowVol_Top4_Trend, the best in-sample Sharpe among 6 variants.

Universe: SPY, QQQ, IWM, XLK, XLF, XLV, XLE, XLI, XLP, XLU, XLY, XLB, GLD, plus SHY.

At the close of the last trading day of each month, rank the 13 ETFs by lowest 63-day volatility, take the top 4, and weight them by inverse volatility. A selected ETF that closes below its 200-day SMA is replaced by SHY. Execute at the next open. Cost: 5 bps per side.

Port: `council_quant/strategies/hades_lowvol_etf.py`.

## Reproduction

Run `python scripts/reproduce_poseidon_hades.py --offline`. Output: `results/reproduction_poseidon_hades.json`.

Frozen Hades data and fresh yfinance gave the same figures.

| Window | CAGR | Sharpe | Max DD | SPY CAGR | SPY Sharpe | SPY max DD |
|---|---:|---:|---:|---:|---:|---:|
| IS 2008-2018 | 7.82% | 0.811 | -14.11% | 7.20% | 0.447 | -52.30% |
| OOS 2019-2026 | 7.30% | 0.802 | -15.95% | 16.22% | 0.876 | -33.72% |
| 2024-2026 | 8.93% | 0.959 | -8.51% | 17.28% | 1.068 | -18.76% |
| Last 2 years (from 2024-12-29) | 6.23% | 0.681 | -8.51% | 12.73% | 0.766 | -18.76% |

These match Hades' reported IS, OOS and last-two-year figures. Daily returns differ by at most about 1e-5 because Hades subtracts costs additively and the harness compounds them. OOS monthly trades under Hades' trade definition: 95 trades, win rate 64.21%, profit factor 1.881, matching the report.

## Multiple testing

| Window | PSR | DSR, n=6 (Hades) | DSR, n=29 (broader Hades search) |
|---|---:|---:|---:|
| IS | 99.6% | 91.5% | 73.2% |
| OOS | 98.7% | 82.9% | 58.0% |
| 2024-2026 | 94.9% | 63.7% | 34.4% |
| Last 2 years | 83.0% | 36.7% | 13.7% |

The broader count adds the other families in Hades' files (factor, ML, pairs, IBS, turn-of-month, FX, options), about 29 configurations.

## Checks

- Perturbing later prices did not change earlier target weights.
- Liquid ETFs, so single-stock survivorship is not the issue.
- 10 bps per side, OOS: CAGR 6.92%, Sharpe 0.764, max DD -16.51%, matching Hades' stress test.
- Drift weights, OOS: CAGR 7.21%, Sharpe 0.794.

## Why not validated

The strategy reproduces, has a shallow drawdown, and beats SPY in sample. Out of sample it trails SPY on both CAGR and Sharpe, and the deflated Sharpe is below 95% under Hades' trial count and further below it under the broader count. The last two years are weaker still.

## January 4, 2027

Same month-end rule as Poseidon S3. Last execution: 2026-12-01, holding XLP 24.3%, XLF 24.4%, XLV 22.7% and SHY 28.6%. The December 28 close is not a month-end signal. The target computed from that close is XLU 28.8%, XLP 24.3%, XLF 24.3% and XLV 22.7%. The trade at the January 4, 2027 open is decided by the December 31, 2026 close.
