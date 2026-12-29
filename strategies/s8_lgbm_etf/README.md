# S8 - Walk-forward monthly LightGBM ETF classifier

*Research only - not investment advice. Ported from Zeus's research into `council_quant/strategies/s8_lgbm_etf.py`.*

## Hypothesis

A shallow, strongly regularised gradient-boosted classifier trained on trailing momentum, volatility,
trend-distance and VIX term-structure features can rank liquid ETFs by the probability of beating the
cross-sectional median over the next month, and staying in SHY when no ETF clears 50% avoids weak regimes.

## Rules

- **Universe:** 16 liquid ETFs (SPY, QQQ, IWM, DIA, XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, SMH, GLD, TLT) + SHY.
- **Features (11, causal at close t):** ret_21, ret_63, ret_126, vol_60, sharpe_126, vol_ratio(20/60),
  dist_sma50, dist_sma200, rel_spy_63, VIX, VIX/VIX3M.
- **Label:** 21-day open-to-open forward return (open t+1 to open t+22) above the cross-sectional median and > 0.
- **Walk-forward:** retrained each January on an expanding window from 2011 through Nov 20 of the prior year
  (about a 25-trading-day purge), training rows subsampled every 5th panel row. LightGBM:
  n_estimators=40, max_depth=2, num_leaves=4, learning_rate=0.05, min_child_samples=50, subsample=0.8,
  colsample_bytree=0.8, reg_lambda=5, random_state=42. The port also sets deterministic=True,
  force_row_wise=True and n_jobs=1; on the frozen data this gives identical results to Zeus's settings.
- **Portfolio:** every 21 trading days, up to the top 3 ETFs with P > 0.50, equal weight; otherwise 100% SHY.
  Trading starts in 2015.
- **Costs:** 5 bps per side on one-way turnover.

## Results

On Zeus's frozen CSV snapshots the port matches Zeus's daily returns exactly (max difference 0):

| Period | CAGR | Sharpe | Sortino | Max DD | Trades | Win rate | PF | DSR (n=9) | DSR (trial variance) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| IS walk-forward 2015-2019 | 3.91% | 0.96 | 1.97 | -3.08% | 60 | 60.0% | 8.38 | 77.7% | 60.5% |
| OOS 2020-2026 | 11.59% | 0.68 | 1.10 | -29.22% | 82 | 63.4% | 2.74 | 61.6% | 31.2% |
| Recent 2024-2026 | 3.77% | 0.32 | 0.50 | -15.95% | 34 | 73.5% | 5.38 | 15.3% | 16.2% |
| SPY OOS 2020-2026 | 14.22% | 0.76 | 1.08 | -33.72% | - | - | - | - | - |

Zeus reported IS 3.91% / 0.96 / -3.08%, OOS 11.59% / 0.68 / -29.22% / DSR 61.6%, recent 3.77% / 0.32.

**Data sensitivity (fresh yfinance download):** prices differ from Zeus's CSVs by about 1e-6 relative. That
flips 5 of 68,352 training labels that sit within about 3e-7 of a label boundary, and the shallow trees change
enough to move results:

| Period | CAGR | Sharpe | Max DD | PF | DSR (n=9) |
|---|---:|---:|---:|---:|---:|
| IS 2015-2019 | 2.83% | 0.62 | -6.49% | 3.04 | 43.8% |
| OOS 2020-2026 | 11.79% | 0.72 | -29.22% | 3.34 | 65.6% |
| Recent 2024-2026 | 3.10% | 0.28 | -15.95% | 3.79 | 13.8% |

The OOS conclusion is unchanged (still passes Zeus's criteria), but the in-sample walk-forward result is
much weaker, which shows the model's path depends on tiny data perturbations.

## Assessment

- Logic reproduces exactly given the same input data; with fresh public data OOS stays positive and similar.
- Meets Zeus's OOS pass criteria, but OOS Sharpe (0.68) trails SPY (0.76), DSR is about 62% (about 31% with
  trial variance), and 2024-2026 was weak (Sharpe 0.32, CAGR 3.8% vs SPY 17.3%) because the P > 0.50 gate
  often sat in SHY.
- Verdict: reproducible as research, fragile to data precision, not a demonstrated edge.

## Reproduce

```bash
python scripts/download_data.py --snapshot-dir /path/to/zeus/data --snapshot-dir /path/to/council/data
python scripts/reproduce.py --offline --label snapshot
python -m council_quant.signals --strategy s8 --offline
```
