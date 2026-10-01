#!/bin/sh
# Lookahead and recursive bias checks for every trend_v1 variant.
# Runs on Binance data from before the holdout, so it never touches the holdout window.
# Usage (repo root): docker compose run --rm --entrypoint sh ft scripts/check_strategy.sh
set -u
CONFIGS="--config config/bots/paper_balanced.json --config config/backtest/binance.json --config config/backtest/bias_check.json"
TIMERANGE=20250101-20250601
status=0
for strategy in TrendV1 TrendV1Pure4h TrendV1Pure1h; do
  if freqtrade lookahead-analysis $CONFIGS --strategy "$strategy" --timerange "$TIMERANGE" 2>&1 \
      | grep -q "$strategy: no bias detected"; then
    echo "$strategy lookahead: ok"
  else
    echo "$strategy lookahead: FAILED"
    status=1
  fi
  out=$(freqtrade recursive-analysis $CONFIGS --strategy "$strategy" --timerange "$TIMERANGE" 2>&1)
  if echo "$out" | grep -q "No variance on indicator(s) found due to recursive formula" \
      && echo "$out" | grep -q "No lookahead bias on indicators found"; then
    echo "$strategy recursive: ok"
  else
    echo "$strategy recursive: FAILED"
    status=1
  fi
done
exit $status
