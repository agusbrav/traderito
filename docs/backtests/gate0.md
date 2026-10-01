# Gate 0: trend_v1 backtest evidence

Date: 2026-10-01
Freqtrade 2026.9. Spec: docs/superpowers/specs/2026-09-30-trading-core-design.md, section 11.

## Walk forward (Binance majors, 2021-01-01 to 2026-05-01, out of sample windows only)

Balanced profile risk settings (1% risk per trade, 1.5x, 3 positions), BTC, ETH, SOL, XRP, DOGE, BNB. Eight 6 month test windows from 2022-01-01 to 2026-01-01, each after a 12 month train window.

| variant | test windows | compounded return | worst drawdown | trades |
|---|---|---|---|---|
| TrendV1 | 8 | -87.53% | 52.19% | 2069 |
| TrendV1Pure4h | 8 | 7.98% | 14.06% | 674 |
| TrendV1Pure1h | 8 | -90.26% | 53.82% | 2413 |

Parameters picked per fold (trend_len / breakout_len / atr_mult, test window return):

- TrendV1: 200/20/4 (-13.5%), 50/20/4 (-41.7%), 100/20/4 (-49.0%), 100/60/4 (-19.4%), 200/60/4 (-29.2%), 200/60/4 (-3.0%), 100/60/4 (+1.5%), 200/60/4 (-13.5%)
- TrendV1Pure4h: 200/40/4 (+5.2%), 200/20/4 (-2.2%), 50/40/4 (-1.8%), 50/40/4 (+0.2%), 50/40/4 (-5.6%), 200/60/4 (+2.5%), 100/40/4 (-2.6%), 50/20/4 (+13.2%)
- TrendV1Pure1h: 200/20/4 (-12.1%), 200/20/4 (-36.7%), 100/20/4 (-50.7%), 100/60/4 (-23.4%), 200/60/4 (-31.4%), 50/20/4 (-24.2%), 200/60/4 (+5.2%), 200/60/4 (-15.3%)

Configurations tested: 27 per fold per variant, 648 in total. Discount the best results accordingly.

## Holdout (Hyperliquid, 2026-05-01 to 2026-10-01)

Holdout 2026-05-01 to 2026-10-01. BTC buy and hold: 8.45%. Not trading: 0.00%.

| profile | variant | profit | max drawdown | trades | profit factor | gate 0 |
|---|---|---|---|---|---|---|
| conservative | TrendV1 | -4.17% | 6.15% | 78 | 0.70 | fail: not profitable after costs |
| conservative | TrendV1Pure4h | 1.77% | 2.62% | 30 | 1.29 | pass |
| conservative | TrendV1Pure1h | -5.15% | 7.33% | 86 | 0.66 | fail: not profitable after costs |
| balanced | TrendV1 | -9.03% | 21.84% | 180 | 0.85 | fail: not profitable after costs; drawdown at or above the hard limit |
| balanced | TrendV1Pure4h | -2.93% | 11.07% | 84 | 0.90 | fail: not profitable after costs |
| balanced | TrendV1Pure1h | -9.58% | 22.60% | 192 | 0.84 | fail: not profitable after costs; drawdown at or above the hard limit |
| aggressive | TrendV1 | -30.16% | 49.19% | 418 | 0.84 | fail: not profitable after costs; drawdown at or above the hard limit |
| aggressive | TrendV1Pure4h | 13.10% | 26.25% | 166 | 1.14 | fail: drawdown at or above the hard limit |
| aggressive | TrendV1Pure1h | -27.40% | 45.97% | 456 | 0.86 | fail: not profitable after costs; drawdown at or above the hard limit |

Raw numbers: docs/backtests/holdout_results.json.

## Caveats

- Backtest pair lists are the volume ranking of 2026-09-30: survivorship bias, strongest for the aggressive profile.
- A smoke backtest with default parameters touched the holdout window on 2026-09-30 while planning (see holdout.json).
- Parameters were selected on Binance, with Binance's costs and funding; the holdout uses Hyperliquid's.
- The winning variant is chosen on the holdout, which spends a little of its independence (3 options).
- Every fold picked the largest stop multiple in the grid (4.0), so the best setting likely lies outside the tested range. Testing wider stops is a new strategy version and needs a new holdout window.

## Reading

- **Both variants that trade on 1h candles fail everywhere.** Out of sample they lost close to 90% over four years, with 2000 to 2400 trades and profit factors under 1. Breakouts on 1h get stopped out by noise, and the costs of that many trades compound. The 4h trend filter in TrendV1 does not rescue it.
- **TrendV1Pure4h is the only candidate, and it is weak.** Out of sample on Binance it made 7.98% over four years with a 14.06% worst window drawdown, positive in 4 of 8 windows. On the holdout it beat not trading for the conservative and aggressive profiles but lost 2.93% on the balanced one. The conservative profile made 1.77% with a 2.62% drawdown: less than BTC buy and hold (8.45%), with far less risk.
- **Conservative + TrendV1Pure4h is the only pass.** Its holdout has 30 trades; the 100 trade criterion is met only by counting the 674 walk forward trades, which come from different pairs and a different venue.
- **Aggressive + TrendV1Pure4h made the most (13.10%) but breached its own 25% hard drawdown limit**, so in live trading the supervisor would have flattened and locked it before the end of the window.
- **None of this shows an edge worth real money yet.** A pass at gate 0 only allows paper trading, which is the unbiased test of the conservative + TrendV1Pure4h pairing.
