# traderito

A Freqtrade crypto trading bot for Hyperliquid. It runs in paper mode only for now.

## Run

Everything runs in Docker from the repo root:

```sh
docker compose run --rm --entrypoint python ft -m pytest -q   # tests
docker compose run --rm ft <freqtrade subcommand>              # Freqtrade CLI
```

## Docs

- Design: `docs/superpowers/specs/2026-09-30-trading-core-design.md`
- Backtest results and gates: `docs/backtests/`, `docs/gates.md`
- Strategy research: `reports/Crypto bot strategy evidence.md`
