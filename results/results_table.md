# Results vs SPY benchmark (data: snapshot)

Net of transaction costs. Sharpe/Sortino annualised (252), risk-free rate 0. DSR = deflated Sharpe ratio with n_trials = 9 using the sampling-variance convention; DSR* uses the cross-trial variance of the OOS Sharpes of the 10 Zeus variants instead.

## In-sample

| Strategy | CAGR | Sharpe | Sortino | Max DD | PSR | DSR | DSR* | Trades | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S4 Multi-factor stocks | 12.67% | 0.91 | 1.27 | -21.52% | 99.62% | 88.04% | 55.46% | 108 | 70.37% | 2.32 |
| S8 Walk-forward LightGBM ETFs | 3.91% | 0.96 | 1.97 | -3.08% | 99.59% | 77.74% | 60.47% | 60 | 60.00% | 8.38 |
| SPY buy & hold | 13.27% | 0.94 | 1.32 | -19.35% | 99.73% | - | - | - | - | - |

## Out-of-sample 2020-2026

| Strategy | CAGR | Sharpe | Sortino | Max DD | PSR | DSR | DSR* | Trades | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S4 Multi-factor stocks | 11.61% | 0.68 | 0.98 | -28.74% | 96.29% | 60.94% | 31.99% | 82 | 59.76% | 1.77 |
| S8 Walk-forward LightGBM ETFs | 11.59% | 0.68 | 1.10 | -29.22% | 97.04% | 61.63% | 31.18% | 82 | 63.41% | 2.74 |
| SPY buy & hold | 14.22% | 0.76 | 1.08 | -33.72% | 97.69% | - | - | - | - | - |

## Recent 2024-2026

| Strategy | CAGR | Sharpe | Sortino | Max DD | PSR | DSR | DSR* | Trades | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S4 Multi-factor stocks | 8.43% | 0.63 | 0.91 | -19.84% | 86.24% | 33.52% | 34.83% | 34 | 58.82% | 1.47 |
| S8 Walk-forward LightGBM ETFs | 3.77% | 0.32 | 0.50 | -15.95% | 71.74% | 15.33% | 16.24% | 34 | 73.53% | 5.38 |
| SPY buy & hold | 17.28% | 1.07 | 1.57 | -18.76% | 96.91% | - | - | - | - | - |
