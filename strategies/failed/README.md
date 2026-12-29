# Failed and rejected strategies

*Research only - not investment advice.*

These are strategies the council's researchers tested and rejected. The numbers below are **as reported by
the researcher who ran them**; they were not re-run through this repository's harness. They are kept so the
record shows what was tried, which matters for judging multiple-testing risk on the strategies that passed.
Each researcher used their own split dates and pass rules, noted per section.

## Zeus (IS 2011-2019, OOS 2020-2026)

| ID | Strategy | OOS CAGR | OOS Sharpe | OOS max DD | OOS DSR | Why it failed |
|---|---|---:|---:|---:|---:|---|
| S1 | Turn-of-month drift (QQQ/SPY) | 3.82% | 0.39 | -17.18% | 36.4% | Weak OOS Sharpe; negative expectancy in 2024-2026 |
| S2a | SPY bull put spread, $5 wide, 100% allocation | -17.96% | 0.28 | -96.53% | 25.9% | Positive per-trade edge but full-collateral sizing compounds to ruin |
| S2b | SPY bull put spread, $1 wide | -83.28% | -1.26 | -100% | 0.0% | Bid-ask and fees exceed the credit |
| S2c | SPY bull put spread, $5 wide, 25% sizing + SHY | 5.32% | 0.34 | -45.95% | 26.9% | Drawdown beyond -35% and Sharpe below 0.40; needs large collateral |
| S3 | Cointegrated pairs, long-only | -0.26% | 0.11 | -44.83% | 13.4% | Pairs cointegrated in-sample drifted apart out of sample |
| S5 | Broad-ETF mean reversion (IBS, RSI2, VIX filter) | 1.10% | 0.15 | -26.47% | 16.0% | Thin edge, fails Sharpe bar |
| S6 | Weekly walk-forward logistic regression, 16 ETFs | -0.43% | 0.09 | -33.67% | 12.6% | Weekly noise swamps the signal after costs |
| S7 | ETF multi-factor risk-parity rotation | 4.14% | 0.34 | -26.45% | 26.5% | Sharpe below 0.40, trails SPY |

## Poseidon (IS 2006-2017, OOS 2018-2026)

| ID | Strategy | Verdict | OOS CAGR | OOS Sharpe | Why |
|---|---|---|---:|---:|---|
| S1 | ETF RSI(2)+IBS mean reversion | Marginal | 1.26% | 0.24 | Low return and Sharpe |
| S2a | Turn-of-month seasonality | Fail | 2.36% | 0.30 | Lost money in sample |
| S2b | SPY overnight drift | Fail | -33.05% | -3.21 | Destroyed by per-side costs |
| S4a | Stat-arb pairs, long-only laggard | Fail | 2.56% | 0.43 | Failed in-sample cointegration check |
| S4b | Stat-arb pairs, long/short | Fail | 0.09% | 0.05 | No edge after costs |
| S6a-U | SPY put credit spread, unfiltered, 100% risk | Fail | 18.42% | 0.64 | -85.65% drawdown |
| S6b | SPY $1-wide bull call debit spread | Fail | -90.90% | -1.68 | Costs and theta |
| S7a | FX time-series momentum | Fail | -1.14% | -0.18 | Negative OOS |
| S7b | FX cross-sectional momentum | Fail | -1.16% | -0.31 | Negative OOS |
| S7c | FX cross-pair z-score mean reversion | Watchlist | 1.69% | 0.80 | Failed in sample |

Poseidon also reported passes for sector dual momentum (S3), purged walk-forward ML (S5) and a filtered,
sized put spread (S6a-F, conditional). S3 has since been reproduced here; see the section below. S5 and S6a-F
have **not** been reproduced and are not treated as validated.

## Hades (IS 2008-2018, OOS 2019-2026)

| Strategy | Why it failed |
|---|---|
| SPY $1-wide bull put credit spread | Left-tail losses: OOS PF 0.80; collateral requirement too large for very small position sizes |
| SPY $1-wide bull call debit spread | About 30% friction per trade on a small debit; PF 0.23 |
| Index ETF IBS mean reversion | Positive at 5 bps but wiped out at 10 bps; negative in 2025-2026 |
| Turn-of-month seasonality | Positive OOS but lost money in sample (2008-2018) |
| FX multi-horizon vol-targeted trend | OOS -3.47% CAGR, Sharpe -0.34 |

Hades reported passes for low-vol + trend ETF rotation, long-only pairs, walk-forward LightGBM on index ETFs,
and an FX carry/trend basket. The low-vol rotation has since been reproduced here; see the section below.
The others have **not** been reproduced and are not treated as validated.

## Earlier council rounds

- Long gap-down fade: negative OOS expectancy (about -0.31% per trade, PF 0.80).
- Post-earnings drift proxy (gap > 8% + volume): negative OOS expectancy (about -0.87%, PF 0.69).
- Raschke Holy Grail (ADX > 30) and Larry Williams volatility breakout: negative OOS expectancy in the
  rule-based round; costs swamp the small moves.
- Several classic trend/mean-reversion families passed loose per-trade filters in early rounds but none beat
  SPY buy-and-hold on Sharpe out of sample, and some portfolio versions lost money.

## Reproduced here but not validated

These two were reported as passes by their researchers and reproduce in this harness, on both the
researcher's frozen data and fresh yfinance. They are recorded here because they are **not validated**:
both trail SPY out of sample, and neither deflated Sharpe reaches 95%. They are research results, not
rejected strategies. Details: `strategies/poseidon_s3_sector_dm/README.md` and
`strategies/hades_lowvol_etf/README.md`.

| ID | Strategy | OOS window | OOS CAGR | OOS Sharpe | OOS max DD | Why it is not validated |
|---|---|---|---:|---:|---:|---|
| Poseidon S3 | Sector ETF dual momentum, top 3 + SHY | 2018-2026 | 11.39% | 0.724 | -25.34% | Trails SPY (13.70% CAGR, Sharpe 0.770); OOS DSR 80.4% at n=6 and 53.7% at n=30 |
| Hades low-vol | Low-vol + trend ETF rotation, top 4 | 2019-2026 | 7.30% | 0.802 | -15.95% | Trails SPY (16.22% CAGR, Sharpe 0.876); OOS DSR 82.9% at n=6 and 58.0% at n=29 |
