# Our own backtests (traderito spike, 2026-10-14)

Source: throwaway vectorized daily backtests run in this project, not a third party source. Data: Binance USDT perpetual daily candles and funding for 29 currently listed coins (survivorship bias: dead or delisted coins are missing), 2020-06 to 2026-10-13; Hyperliquid and Binance funding history from stored Freqtrade data.

Method: positions set at the daily close, earning the next day. Costs 0.10% per side on every unit of turnover (taker fee plus slippage). Funding charged on perps (longs pay positive funding). Parameters chosen by walk forward (12 month train, 6 month test, chained test windows 2022-01-01 to 2026-10-13), selecting the best Sharpe on each train window. Six strategy families and 30 parameter sets were tried, so the best results carry multiple testing risk. Buy and hold here is on perps, so it pays funding (BTC spot rose more than BTC perp buy and hold earned).

Strategies:
- trend_filter: hold 100% BTC (or ETH) when the close is above its N day average, else cash; N in 50, 100, 200.
- tsmom_majors: time series momentum on BTC, ETH, SOL, XRP, DOGE, BNB; sign of the N day return (long only or long and short), each position sized to 50% annualized volatility divided by six, gross capped at 1.5x; N in 20, 60, 120.
- xsmom_universe: every 7 days rank the 29 coins by N day return, long the top K (and short the bottom K in the long short version); N in 14, 28, 56; K in 3, 5.

Earlier result in this project (trend_v1, Freqtrade, 2026-10-01): breakout trend following on 1h and 4h candles. Out of sample on Binance majors 2022 to 2026: 4h trend with 1h entries lost 87.5% chained, 1h only lost 90.3%, 4h only made 8.0% (worst window drawdown 14%). Hyperliquid holdout May to October 2026: only the conservative profile with 4h candles made money (1.77%, drawdown 2.62%). Cause: hundreds of trades per 6 months; costs and stop outs dominate.

coins loaded: 29 from 2020-06-15 to 2026-10-13

Out of sample 2022-01-01 to 2026-10-13, costs 0.10% per side, funding included
| strategy | total | CAGR | vol | Sharpe | max drawdown |
|---|---|---|---|---|---|
| BTC buy and hold | 31% | 5.9% | 51% | 0.37 | -68% |
| majors equal weight buy and hold | 31% | 5.8% | 63% | 0.41 | -68% |
| trend_filter_BTC (walk forward) | 115% | 17.2% | 32% | 0.65 | -36% |
| trend_filter_ETH (walk forward) | 97% | 15.1% | 37% | 0.56 | -47% |
| tsmom_majors_long_short (walk forward) | -5% | -1.0% | 38% | 0.17 | -50% |
| tsmom_majors_long_only (walk forward) | 102% | 15.8% | 30% | 0.64 | -32% |
| xsmom_universe_long_short (walk forward) | -7% | -1.5% | 26% | 0.07 | -37% |
| xsmom_universe_long_only (walk forward) | -69% | -21.8% | 80% | 0.09 | -83% |

Every parameter over the full period (robustness, in sample):
- trend_filter_BTC: sma50: CAGR 25% DD -60% Sh 0.75, sma100: CAGR 20% DD -43% Sh 0.66, sma200: CAGR 9% DD -68% Sh 0.41
- trend_filter_ETH: sma50: CAGR 35% DD -56% Sh 0.82, sma100: CAGR 14% DD -76% Sh 0.52, sma200: CAGR 31% DD -60% Sh 0.75
- tsmom_majors_long_short: lb20: CAGR 10% DD -58% Sh 0.43, lb60: CAGR 15% DD -57% Sh 0.56, lb120: CAGR 26% DD -43% Sh 0.79
- tsmom_majors_long_only: lb20: CAGR 31% DD -41% Sh 1.07, lb60: CAGR 32% DD -44% Sh 1.02, lb120: CAGR 38% DD -29% Sh 1.21
- xsmom_universe_long_short: lb14_k3: CAGR 20% DD -34% Sh 0.65, lb14_k5: CAGR 8% DD -55% Sh 0.42, lb28_k3: CAGR 15% DD -46% Sh 0.54, lb28_k5: CAGR 8% DD -46% Sh 0.39, lb56_k3: CAGR -11% DD -57% Sh -0.06, lb56_k5: CAGR 1% DD -43% Sh 0.19
- xsmom_universe_long_only: lb14_k3: CAGR 47% DD -84% Sh 0.87, lb14_k5: CAGR 40% DD -85% Sh 0.82, lb28_k3: CAGR 49% DD -87% Sh 0.88, lb28_k5: CAGR 31% DD -85% Sh 0.74, lb56_k3: CAGR 19% DD -89% Sh 0.66, lb56_k5: CAGR 30% DD -86% Sh 0.74

Walk forward picks:
- trend_filter_BTC: 2022-01-01 sma50, 2022-07-01 sma100, 2023-01-01 sma200, 2023-07-01 sma200, 2024-01-01 sma50, 2024-07-01 sma50, 2025-01-01 sma50, 2025-07-01 sma50, 2026-01-01 sma100, 2026-07-01 sma200
- trend_filter_ETH: 2022-01-01 sma200, 2022-07-01 sma200, 2023-01-01 sma50, 2023-07-01 sma200, 2024-01-01 sma50, 2024-07-01 sma200, 2025-01-01 sma200, 2025-07-01 sma50, 2026-01-01 sma50, 2026-07-01 sma50
- tsmom_majors_long_short: 2022-01-01 lb60, 2022-07-01 lb60, 2023-01-01 lb120, 2023-07-01 lb120, 2024-01-01 lb120, 2024-07-01 lb120, 2025-01-01 lb120, 2025-07-01 lb60, 2026-01-01 lb60, 2026-07-01 lb120
- tsmom_majors_long_only: 2022-01-01 lb20, 2022-07-01 lb60, 2023-01-01 lb120, 2023-07-01 lb120, 2024-01-01 lb120, 2024-07-01 lb20, 2025-01-01 lb20, 2025-07-01 lb60, 2026-01-01 lb60, 2026-07-01 lb120
- xsmom_universe_long_short: 2022-01-01 lb28_k3, 2022-07-01 lb28_k3, 2023-01-01 lb28_k5, 2023-07-01 lb28_k5, 2024-01-01 lb56_k5, 2024-07-01 lb56_k5, 2025-01-01 lb14_k5, 2025-07-01 lb14_k5, 2026-01-01 lb14_k5, 2026-07-01 lb28_k3
- xsmom_universe_long_only: 2022-01-01 lb28_k3, 2022-07-01 lb28_k3, 2023-01-01 lb28_k3, 2023-07-01 lb14_k3, 2024-01-01 lb56_k5, 2024-07-01 lb56_k5, 2025-01-01 lb14_k5, 2025-07-01 lb14_k3, 2026-01-01 lb14_k3, 2026-07-01 lb14_k3

hyperliquid: annualized funding paid to shorts (gross), by period
| coin | since | all | last 12m | 2026 so far | days negative (12m) |
|---|---|---|---|---|---|
| BTC | 2024-04-14 | 11.0% | 6.0% | 5.1% | 16% |
| ETH | 2024-04-14 | 10.3% | 6.3% | 5.8% | 14% |
| SOL | 2024-04-14 | 7.5% | -0.2% | -0.1% | 38% |
| HYPE | 2024-12-05 | 20.6% | 9.8% | 9.2% | 6% |
| XRP | 2024-04-14 | 7.9% | 3.0% | 1.6% | 31% |
| LINK | 2024-04-14 | 13.0% | 10.1% | 9.8% | 2% |
| AAVE | 2024-04-14 | 14.2% | 9.4% | 8.9% | 5% |
| SUI | 2024-04-14 | 7.2% | 5.2% | 5.2% | 25% |

binance: annualized funding paid to shorts (gross), by period
| coin | since | all | last 12m | 2026 so far | days negative (12m) |
|---|---|---|---|---|---|
| BTC | 2020-11-01 | 11.1% | 3.3% | 2.9% | 21% |
| ETH | 2020-11-01 | 12.1% | 2.5% | 1.9% | 25% |
| SOL | 2020-11-01 | -0.0% | -0.5% | -0.9% | 46% |
| XRP | 2020-11-01 | 12.8% | -0.0% | -0.1% | 47% |
| DOGE | 2020-11-01 | 12.8% | 3.0% | 3.1% | 29% |
| BNB | 2020-11-01 | 0.7% | 2.1% | 2.9% | 7% |

Costs: one full round trip on Hyperliquid at taker fees is about 0.23% of notional, before spread.
