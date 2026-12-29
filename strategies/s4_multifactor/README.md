# S4 - Multi-factor cross-sectional equity model

*Research only - not investment advice. Ported from Zeus's research into `council_quant/strategies/s4_multifactor.py`.*

## Hypothesis

Among liquid US large caps, a blend of risk-adjusted medium-term momentum, low volatility and short-term
pullback identifies stocks with better subsequent monthly returns, and a simple market-trend filter
(SPY vs its 200-day average) avoids the worst equity drawdowns by parking in short-term Treasuries (SHY).

## Rules

- **Universe:** 99 liquid US large-cap stocks (today's constituents; survivorship bias).
- **Schedule:** every 21 trading days, starting at calendar index 201 (2010-10-20). Signal on the close,
  trade at the next open.
- **Regime switch:** if SPY close <= SMA200(SPY) at the signal close, hold 100% SHY.
- **Score** (each factor cross-sectionally z-scored and clipped to [-3, 3]):
  - 45% risk-adjusted 6-month momentum: `(C / C[t-126] - 1) / vol_126d`
  - 35% low volatility: `-vol_60d`
  - 20% short-term pullback: `-(C / C[t-5] - 1)`
- **Portfolio:** top 5 scores, equal weight.
- **Costs:** 10 bps per side on one-way turnover.

## Data

Daily split/dividend-adjusted OHLCV from Yahoo Finance, 2010-01-04 to 2026-12-28 (plus SHY). Downloaded by
`scripts/download_data.py`; nothing is committed.

## Backtest and out-of-sample results

Reproduced with the shared harness on Zeus's frozen CSV snapshots (identical to Zeus's code output):

| Period | CAGR | Sharpe | Sortino | Max DD | Trades | Win rate | PF | DSR (n=9) | DSR (trial variance) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| IS 2011-2019 | 12.67% | 0.91 | 1.27 | -21.52% | 108 | 70.4% | 2.32 | 88.0% | 55.5% |
| OOS 2020-2026 | 11.61% | 0.68 | 0.98 | -28.74% | 82 | 59.8% | 1.77 | 60.9% | 32.0% |
| Recent 2024-2026 | 8.43% | 0.63 | 0.91 | -19.84% | 34 | 58.8% | 1.47 | 33.5% | 34.8% |
| SPY OOS 2020-2026 | 14.22% | 0.76 | 1.08 | -33.72% | - | - | - | - | - |

Zeus reported IS 12.67% / 0.91 / -21.52%, OOS 11.61% / 0.68 / -28.74%, recent 8.43% / 0.63 / -19.84%:
all reproduced to the reported precision. Fresh yfinance data gives the same S4 numbers.

**DSR discrepancy:** Zeus's README and summary table list S4 OOS DSR = 61.8% (n=9). Recomputing with Zeus's
own formula and n=9 gives 60.9%. Zeus's saved JSON has 65.9%, which is the n=7 value. So 61.8% appears to be
a reporting slip; 60.9% is the reproducible figure.

With realistic drifting weights between rebalances, OOS CAGR is 11.28%, Sharpe 0.666, max DD -28.84%.

## Assessment

- Reproduces exactly and meets Zeus's OOS pass criteria (positive expectancy, PF > 1.05, Sharpe >= 0.40,
  max DD better than -35%, positive recent expectancy).
- But OOS Sharpe (0.68) is below SPY (0.76), OOS CAGR is below SPY, the deflated Sharpe is far from 95%
  (about 61% on Zeus's convention, about 32% using the dispersion across the variants Zeus tried), the
  universe is survivorship-biased, and 2024-2026 weakened (Sharpe 0.63, PSR 86%).
- Verdict: a reproducible research result worth publishing **as research**, not evidence of a statistically
  reliable edge.

## Reproduce

```bash
python scripts/download_data.py
python scripts/reproduce.py --label yfinance
python -m council_quant.signals --strategy s4
```
