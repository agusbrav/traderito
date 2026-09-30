# Traderito Plan 1: Bots, Strategy and Backtesting

> **For agentic workers:** REQUIRED SUB SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three paper trading Freqtrade bots (one per risk profile) running the `trend_v1` strategy on Hyperliquid, plus the data, bias checks, walk forward and holdout tooling that produce the gate 0 evidence.

**Architecture:** Everything runs inside one Docker image built on the pinned Freqtrade release. All our code lives in this repo: layered JSON configs (base, profile, bot), one strategy file with three timeframe variants, and a few scripts that call Freqtrade's own Python API for data and backtests. The strategy's decision logic sits in plain module level functions so it can be unit tested without Freqtrade objects.

**Tech Stack:** Freqtrade 2026.9 (Docker image `freqtradeorg/freqtrade:2026.9`, Python 3.14, ccxt 4.5.84), pandas, pytest 8.4.2, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-09-30-trading-core-design.md` (sections 3 to 11 and 13). The supervisor (spec section 6) is Plan 2; VPS, candle recorder schedule, backups and heartbeat are Plan 3.

**Provenance:** every file in this plan was prototyped against Freqtrade 2026.9 on 2026-09-30 and its tests passed (43 total). Prototyping caught three bugs that the code below already fixes: `trade.max_rate` is `None` right after a fill, lookahead analysis sets `max_open_trades` to -1, and a futures backtest with a pair lacking data dies with a bare `KeyError`.

## Global Constraints

- Freqtrade is pinned to `freqtradeorg/freqtrade:2026.9`. Never use `latest` or `stable`.
- Everything runs in the project image from the repo root. Freqtrade CLI: `docker compose run --rm ft <subcommand> ...`. Python and pytest: `docker compose run --rm --entrypoint python ft -m pytest -q` or `... ft scripts/<name>.py ...`. No local Python environment.
- Exchange `hyperliquid`, `trading_mode` futures, `margin_mode` isolated, stake currency USDC, pair names like `BTC/USDC:USDC`.
- Max leverage is 2x in every profile. Risk values live only in `config/profiles/*.json` under the `traderito` key.
- `dry_run` stays true unless a bot file sets both `"dry_run": false` and `"traderito": {"live": true}`. No bot goes live in this plan.
- A trade that would fall below the exchange minimum is skipped, never rounded up. Freqtrade rounds up by as much as 30% on its own, so `custom_stake_amount` must return 0 first.
- The holdout window 2026-05-01 to 2026-10-01 is touched by `scripts/holdout.py` only, once, in Task 7. Bias checks and smoke runs use Binance data before 2026-05-01.
- Secrets never enter git: `secrets/` and `.env` are gitignored.
- Run Task 4's Hyperliquid fetch no later than 2026-10-20. Hyperliquid keeps only the latest 5000 1h candles, and after that date they no longer reach back to 2026-03-27, the start of the holdout's warmup. If that date has passed, record a new five month holdout ending on the fetch date (Task 4 Step 6) before running anything else.
- Run one bulk Hyperliquid fetch at a time. It saturates Hyperliquid's per IP rate limit for minutes; Freqtrade retries, but other Hyperliquid commands fail meanwhile.
- Commit messages are short and human, with no AI attribution or co author lines.
- No em dashes anywhere in committed files; prose in docs avoids dashes altogether (the only exceptions are "on-chain" and "off-chain").

## Review Focus

1. **A listed pair with no downloaded data** (new listing, fetch interrupted): the runner must stop with a readable list of the missing pairs, not a Freqtrade `KeyError`. Pinned by `test_missing_data_lists_pairs_without_every_file` in Task 6.
2. **ATR missing or zero** (warmup candles, a flat market): sizing returns 0 and the stop keeps its last value instead of dividing by zero. Pinned by `test_stake_zero_for_unusable_stop_distance` in Task 3.
3. **A trade before Freqtrade's first price update** (`max_rate` is `None`): the stop falls back to the entry price. Pinned by `test_best_price_falls_back_to_entry_before_first_update` in Task 3.
4. **`max_open_trades` set to -1** (unlimited, which lookahead analysis forces): sizing still produces trades and never a negative stake. Pinned by `test_stake_zero_without_notional_room` in Task 3 and by the bias check run in Task 5.
5. **A 1h candle reading a 4h candle that has not closed yet:** the trend must come only from closed 4h candles. Pinned by `test_trend_uses_only_closed_higher_timeframe_candles` in Task 3 and by lookahead analysis in Task 5.

---

### Task 1: Tooling

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `pyproject.toml`
- Create: `.gitignore`

**Interfaces:**
- Consumes: nothing.
- Produces: the `ft` Compose service (image `traderito-ft:2026.9`, repo mounted at `/traderito`, working dir `/traderito`, `PYTHONPATH` covering `user_data/strategies` and `scripts`). Every later task runs through it.

- [ ] **Step 1: Write `Dockerfile`**

```dockerfile
FROM freqtradeorg/freqtrade:2026.9
RUN pip install --user --no-cache-dir pytest==8.4.2
```

- [ ] **Step 2: Write `docker-compose.yml`**

```yaml
x-freqtrade: &freqtrade
  build: .
  image: traderito-ft:2026.9
  volumes:
    - .:/traderito
  working_dir: /traderito
  environment:
    PYTHONPATH: /traderito/user_data/strategies:/traderito/scripts

services:
  ft:
    <<: *freqtrade
    profiles: ["tools"]
```

The `tools` profile keeps `ft` out of `docker compose up`; `docker compose run ft` still works. Task 8 adds the bot services to this file.

- [ ] **Step 3: Write `pyproject.toml`**

```toml
[tool.pytest.ini_options]
pythonpath = ["user_data/strategies", "scripts"]
testpaths = ["tests"]
```

- [ ] **Step 4: Write `.gitignore`**

```gitignore
.env
secrets/
user_data/data/
user_data/db/
user_data/logs/
user_data/backtest_results/
user_data/hyperopt_results/
__pycache__/
.pytest_cache/
.remember/
```

- [ ] **Step 5: Build and check the version**

Run:
```bash
mkdir -p user_data/db user_data/logs
docker compose build ft
docker compose run --rm ft --version
```
Expected: output contains `Freqtrade Version:	freqtrade 2026.9` and `Python Version:		Python 3.14`.

- [ ] **Step 6: Commit**

```bash
git add Dockerfile docker-compose.yml pyproject.toml .gitignore
git commit -m "Add pinned Freqtrade tooling"
```

---

### Task 2: Configs

**Files:**
- Create: `config/base.json`
- Create: `config/profiles/conservative.json`, `config/profiles/balanced.json`, `config/profiles/aggressive.json`
- Create: `config/bots/paper_conservative.json`, `config/bots/paper_balanced.json`, `config/bots/paper_aggressive.json`
- Test: `tests/test_configs.py`

**Interfaces:**
- Consumes: the `ft` service from Task 1.
- Produces: bot configs loadable with `Configuration.from_files(["config/bots/<bot>.json"])`. The merged config carries a `traderito` block with `profile`, `max_leverage`, `risk_per_trade`, `daily_loss`, `drawdown_soft`, `drawdown_hard`, `liquidation_buffer`, `backtest_pairs` (from the profile) and `live`, `max_capital` (from the bot). Later tasks read `traderito.backtest_pairs`, `traderito.max_leverage`, `traderito.risk_per_trade` and `traderito.drawdown_hard`; Plan 2's supervisor reads the rest.

- [ ] **Step 1: Write the failing test**

`tests/test_configs.py`:
```python
import json
from pathlib import Path

import pytest

from freqtrade.configuration import Configuration


ROOT = Path(__file__).resolve().parents[1]
BOTS = sorted((ROOT / "config" / "bots").glob("*.json"))


def load(bot: Path) -> dict:
    return Configuration.from_files([str(bot)])


def test_there_are_bots():
    assert BOTS


@pytest.mark.parametrize("bot", BOTS, ids=lambda p: p.stem)
def test_dry_run_unless_explicitly_live(bot):
    cfg = load(bot)
    assert cfg["dry_run"] is (not cfg["traderito"]["live"])


def test_only_bot_files_can_go_live():
    assert json.loads((ROOT / "config" / "base.json").read_text())["dry_run"] is True
    for profile in (ROOT / "config" / "profiles").glob("*.json"):
        data = json.loads(profile.read_text())
        assert "dry_run" not in data
        assert "live" not in data.get("traderito", {})


@pytest.mark.parametrize("bot", BOTS, ids=lambda p: p.stem)
def test_risk_limits_are_sane(bot):
    t = load(bot)["traderito"]
    assert 0 < t["max_leverage"] <= 2
    assert 0 < t["risk_per_trade"] <= 0.02
    assert 0 < t["daily_loss"] < t["drawdown_soft"] < t["drawdown_hard"] <= 0.25
    assert t["backtest_pairs"]


@pytest.mark.parametrize("bot", BOTS, ids=lambda p: p.stem)
def test_exchange_setup(bot):
    cfg = load(bot)
    assert cfg["exchange"]["name"] == "hyperliquid"
    assert cfg["trading_mode"] == "futures"
    assert cfg["margin_mode"] == "isolated"
    assert cfg["order_types"]["stoploss_on_exchange"] is True
```

- [ ] **Step 2: Run it to verify it fails**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_configs.py -q`
Expected: FAIL on `test_there_are_bots` (`assert []`) and `test_only_bot_files_can_go_live` (`FileNotFoundError`, no `config/base.json` yet); the parametrized tests are skipped with an empty parameter set.

- [ ] **Step 3: Write `config/base.json`**

```json
{
  "strategy": "TrendV1",
  "user_data_dir": "user_data",
  "trading_mode": "futures",
  "margin_mode": "isolated",
  "stake_currency": "USDC",
  "stake_amount": "unlimited",
  "tradable_balance_ratio": 0.99,
  "dry_run": true,
  "dry_run_wallet": 100,
  "unfilledtimeout": {"entry": 10, "exit": 10, "unit": "minutes"},
  "entry_pricing": {"price_side": "other", "use_order_book": true, "order_book_top": 1},
  "exit_pricing": {"price_side": "other", "use_order_book": true, "order_book_top": 1},
  "order_types": {
    "entry": "market",
    "exit": "market",
    "emergency_exit": "market",
    "force_entry": "market",
    "force_exit": "market",
    "stoploss": "limit",
    "stoploss_on_exchange": true,
    "stoploss_on_exchange_interval": 60
  },
  "exchange": {"name": "hyperliquid", "pair_whitelist": [], "pair_blacklist": [".*-.*/USDC:USDC"]},
  "pairlists": [{"method": "StaticPairList"}],
  "internals": {"process_throttle_secs": 5},
  "initial_state": "running"
}
```

Notes: Hyperliquid only supports limit orders for stops on the exchange, hence `"stoploss": "limit"`. Market entries and exits need `price_side` `other`. The blacklist regex drops every pair with a dash in its base, which is how Hyperliquid names HIP 3 builder markets (stocks and commodities such as `XYZ-SP500/USDC:USDC`).

- [ ] **Step 4: Write the three profiles**

`config/profiles/conservative.json`:
```json
{
  "max_open_trades": 2,
  "exchange": {"pair_whitelist": ["BTC/USDC:USDC", "ETH/USDC:USDC"]},
  "pairlists": [{"method": "StaticPairList"}],
  "traderito": {
    "profile": "conservative",
    "max_leverage": 1,
    "risk_per_trade": 0.005,
    "daily_loss": 0.03,
    "drawdown_soft": 0.06,
    "drawdown_hard": 0.10,
    "liquidation_buffer": null,
    "backtest_pairs": ["BTC/USDC:USDC", "ETH/USDC:USDC"]
  }
}
```

`config/profiles/balanced.json`:
```json
{
  "max_open_trades": 3,
  "pairlists": [
    {
      "method": "VolumePairList",
      "number_assets": 5,
      "sort_key": "quoteVolume",
      "refresh_period": 86400
    },
    {
      "method": "AgeFilter",
      "min_days_listed": 30
    }
  ],
  "traderito": {
    "profile": "balanced",
    "max_leverage": 1.5,
    "risk_per_trade": 0.01,
    "daily_loss": 0.05,
    "drawdown_soft": 0.1,
    "drawdown_hard": 0.15,
    "liquidation_buffer": 0.3,
    "backtest_pairs": [
      "BTC/USDC:USDC",
      "ETH/USDC:USDC",
      "HYPE/USDC:USDC",
      "ZEC/USDC:USDC",
      "NEAR/USDC:USDC"
    ]
  }
}
```

`config/profiles/aggressive.json`:
```json
{
  "max_open_trades": 4,
  "pairlists": [
    {
      "method": "VolumePairList",
      "number_assets": 20,
      "sort_key": "quoteVolume",
      "refresh_period": 86400
    },
    {
      "method": "AgeFilter",
      "min_days_listed": 30
    }
  ],
  "traderito": {
    "profile": "aggressive",
    "max_leverage": 2,
    "risk_per_trade": 0.015,
    "daily_loss": 0.08,
    "drawdown_soft": 0.15,
    "drawdown_hard": 0.25,
    "liquidation_buffer": 0.2,
    "backtest_pairs": [
      "BTC/USDC:USDC",
      "ETH/USDC:USDC",
      "HYPE/USDC:USDC",
      "ZEC/USDC:USDC",
      "NEAR/USDC:USDC",
      "SOL/USDC:USDC",
      "LIT/USDC:USDC",
      "PUMP/USDC:USDC",
      "ENA/USDC:USDC",
      "XRP/USDC:USDC",
      "WLD/USDC:USDC",
      "AAVE/USDC:USDC",
      "SUI/USDC:USDC",
      "ONDO/USDC:USDC",
      "PONS/USDC:USDC",
      "UNI/USDC:USDC",
      "ZRO/USDC:USDC",
      "XPL/USDC:USDC",
      "TAO/USDC:USDC",
      "LINK/USDC:USDC"
    ]
  }
}
```

The `backtest_pairs` lists are the volume ranking resolved on 2026-09-30 (Step 7 refreshes them). Backtests cannot run Freqtrade's volume pair list, so they use these fixed lists; the spec records the survivorship bias this brings.

- [ ] **Step 5: Write the three paper bots**

`config/bots/paper_conservative.json`:
```json
{
  "add_config_files": ["../base.json", "../profiles/conservative.json"],
  "bot_name": "paper_conservative",
  "dry_run_wallet": 100,
  "available_capital": 100,
  "traderito": {"live": false, "max_capital": 200}
}
```

`config/bots/paper_balanced.json`:
```json
{
  "add_config_files": ["../base.json", "../profiles/balanced.json"],
  "bot_name": "paper_balanced",
  "dry_run_wallet": 100,
  "available_capital": 100,
  "traderito": {"live": false, "max_capital": 200}
}
```

`config/bots/paper_aggressive.json`:
```json
{
  "add_config_files": ["../base.json", "../profiles/aggressive.json"],
  "bot_name": "paper_aggressive",
  "dry_run_wallet": 100,
  "available_capital": 100,
  "traderito": {"live": false, "max_capital": 200}
}
```

`add_config_files` paths are relative to the bot file, and the bot file's own values win over the files it includes.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_configs.py -q`
Expected: `11 passed`.

- [ ] **Step 7: Check the pair lists resolve on Hyperliquid**

Run:
```bash
docker compose run --rm ft test-pairlist --config config/bots/paper_balanced.json --print-json 2>/dev/null | tail -1
docker compose run --rm ft test-pairlist --config config/bots/paper_aggressive.json --print-json 2>/dev/null | tail -1
```
Expected: two JSON lists, 5 and 20 pairs, all ending in `/USDC:USDC` and none containing a dash in the base. If the ranking moved since 2026-09-30, replace `backtest_pairs` in the matching profile with the printed list, keeping `BTC/USDC:USDC` and `ETH/USDC:USDC` in both, and rerun Step 6.

- [ ] **Step 8: Commit**

```bash
git add config tests/test_configs.py
git commit -m "Add base, profile and paper bot configs"
```

---

### Task 3: Strategy trend_v1

**Files:**
- Create: `user_data/strategies/trend_v1.py`
- Test: `tests/test_trend_v1.py`

**Interfaces:**
- Consumes: the merged config from Task 2 (`traderito.risk_per_trade`, `traderito.max_leverage`, optional `traderito.params`, `max_open_trades`).
- Produces: strategy classes `TrendV1` (4h trend, 1h execution), `TrendV1Pure4h`, `TrendV1Pure1h`, all reading their tunables from `config["traderito"]["params"]` merged over `DEFAULT_PARAMS = {"trend_len": 100, "breakout_len": 40, "atr_len": 14, "atr_mult": 3.0}`. Module functions `atr`, `add_trend`, `entry_signals`, `exit_signals`, `position_stake`, `best_price`, `chandelier_stop` (signatures in the code below). Task 6 passes params dicts with the same keys.

- [ ] **Step 1: Write the failing tests**

`tests/test_trend_v1.py`:
```python
import math
from types import SimpleNamespace

import pandas as pd
import pytest

from trend_v1 import (
    add_trend,
    atr,
    best_price,
    chandelier_stop,
    entry_signals,
    exit_signals,
    position_stake,
)


def candles(start: str, freq: str, closes: list[float], spread: float = 0.5) -> pd.DataFrame:
    closes = [float(c) for c in closes]
    return pd.DataFrame(
        {
            "date": pd.date_range(start, periods=len(closes), freq=freq, tz="UTC"),
            "open": closes,
            "high": [c + spread for c in closes],
            "low": [c - spread for c in closes],
            "close": closes,
            "volume": [1.0] * len(closes),
        }
    )


def test_atr_is_mean_true_range():
    df = candles("2026-01-01", "1h", [10, 10, 10, 10], spread=1.0)
    assert atr(df, 3).iat[-1] == pytest.approx(2.0)


def test_trend_uses_only_closed_higher_timeframe_candles():
    one_h = candles("2026-01-01 00:00", "1h", [1] * 12)
    four_h = candles("2026-01-01 00:00", "4h", [10, 20, 30])
    df = add_trend(one_h, four_h, trend_len=1, timeframe="1h", trend_timeframe="4h")
    by_hour = df.set_index(df["date"].dt.hour)["trend_close"]
    # The 00:00 4h candle closes at 04:00, which is when the 03:00 1h candle closes.
    assert math.isnan(by_hour[2])
    assert by_hour[3] == 10
    assert by_hour[6] == 10
    assert by_hour[7] == 20
    assert by_hour[11] == 30


def test_long_entry_needs_breakout_and_uptrend():
    df = candles("2026-01-01", "1h", [10, 10, 10, 12])
    df["trend_close"], df["trend_sma"] = 2.0, 1.0
    assert entry_signals(df.copy(), 3)["enter_long"].tolist() == [0, 0, 0, 1]
    df["trend_close"] = 0.5
    assert entry_signals(df.copy(), 3)["enter_long"].sum() == 0


def test_breakout_channel_excludes_current_candle():
    # The last candle's own high must not be part of the channel it breaks.
    df = candles("2026-01-01", "1h", [10, 10, 10, 10.4])
    df["trend_close"], df["trend_sma"] = 2.0, 1.0
    assert entry_signals(df, 3)["enter_long"].iat[-1] == 0  # 10.4 < previous high 10.5


def test_short_entry_needs_breakdown_and_downtrend():
    df = candles("2026-01-01", "1h", [10, 10, 10, 8])
    df["trend_close"], df["trend_sma"] = 0.5, 1.0
    assert entry_signals(df, 3)["enter_short"].tolist() == [0, 0, 0, 1]


def test_exit_on_trend_flip_but_not_before_trend_is_known():
    df = candles("2026-01-01", "1h", [10, 10, 10])
    df["trend_close"] = [1.0, 2.0, 0.5]
    df["trend_sma"] = [float("nan"), 1.0, 1.0]
    out = exit_signals(df)
    assert out["exit_long"].tolist() == [0, 0, 1]
    assert out["exit_short"].tolist() == [0, 1, 0]


def test_stake_risks_the_budget_at_the_stop():
    # $100 equity, 1% risk, stop 5% away, 2x: notional 20, margin 10
    assert position_stake(100, 0.01, 0.05, 2, 1000, 5) == pytest.approx(10)


def test_stake_capped_by_max_notional():
    assert position_stake(100, 0.01, 0.001, 1, 50, 5) == pytest.approx(50)


def test_stake_below_minimum_is_skipped_not_rounded_up():
    assert position_stake(100, 0.01, 0.2, 1, 1000, 10) == 0


def test_stake_without_known_minimum_is_kept():
    assert position_stake(100, 0.01, 0.2, 1, 1000, None) == pytest.approx(5)


@pytest.mark.parametrize("stop_distance", [0, -0.01, float("nan"), float("inf")])
def test_stake_zero_for_unusable_stop_distance(stop_distance):
    assert position_stake(100, 0.01, stop_distance, 1, 1000, None) == 0


@pytest.mark.parametrize("max_notional", [0, -100])
def test_stake_zero_without_notional_room(max_notional):
    assert position_stake(100, 0.01, 0.05, 1, max_notional, None) == 0


@pytest.mark.parametrize("equity", [0, -5])
def test_stake_zero_without_equity(equity):
    assert position_stake(equity, 0.01, 0.05, 1, 1000, None) == 0


def test_chandelier_stop_sides():
    assert chandelier_stop(110, 2, 3, is_short=False) == 104
    assert chandelier_stop(90, 2, 3, is_short=True) == 96


def test_best_price_falls_back_to_entry_before_first_update():
    fresh = SimpleNamespace(is_short=False, max_rate=None, min_rate=None, open_rate=100.0)
    assert best_price(fresh) == 100.0
    assert best_price(SimpleNamespace(is_short=True, max_rate=120, min_rate=90, open_rate=100)) == 90
    assert best_price(SimpleNamespace(is_short=False, max_rate=120, min_rate=90, open_rate=100)) == 120
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_trend_v1.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'trend_v1'`.

- [ ] **Step 3: Write the strategy**

`user_data/strategies/trend_v1.py`:
```python
"""trend_v1: the trend following baseline every later strategy has to beat.

A slow trend decides direction, a Donchian breakout times the entry, and a
chandelier stop (best price since entry minus a multiple of ATR) exits. Tunables
live in config["traderito"]["params"] so the walk forward runner can vary them
without code changes; risk values come from the profile's config["traderito"].
"""

import math
from datetime import datetime

import pandas as pd
from pandas import DataFrame

from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy, merge_informative_pair, stoploss_from_absolute


DEFAULT_PARAMS = {"trend_len": 100, "breakout_len": 40, "atr_len": 14, "atr_mult": 3.0}


def atr(df: DataFrame, n: int) -> pd.Series:
    """Simple average true range. Not recursive, so startup length cannot change it."""
    prev_close = df["close"].shift(1)
    true_range = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_close).abs(), (df["low"] - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return true_range.rolling(n).mean()


def add_trend(
    df: DataFrame, inf: DataFrame, trend_len: int, timeframe: str, trend_timeframe: str
) -> DataFrame:
    """Attach trend_close and trend_sma from a higher timeframe, closed candles only."""
    inf = inf.copy()
    inf["sma"] = inf["close"].rolling(trend_len).mean()
    df = merge_informative_pair(df, inf, timeframe, trend_timeframe, ffill=True)
    df["trend_close"] = df[f"close_{trend_timeframe}"]
    df["trend_sma"] = df[f"sma_{trend_timeframe}"]
    return df


def entry_signals(df: DataFrame, breakout_len: int) -> DataFrame:
    """Breakout of the previous breakout_len candles, only in the trend's direction."""
    upper = df["high"].rolling(breakout_len).max().shift(1)
    lower = df["low"].rolling(breakout_len).min().shift(1)
    df["enter_long"] = ((df["close"] > upper) & (df["trend_close"] > df["trend_sma"])).astype(int)
    df["enter_short"] = ((df["close"] < lower) & (df["trend_close"] < df["trend_sma"])).astype(int)
    return df


def exit_signals(df: DataFrame) -> DataFrame:
    """Exit when the trend no longer supports the position."""
    known = df["trend_sma"].notna()
    df["exit_long"] = (known & (df["trend_close"] <= df["trend_sma"])).astype(int)
    df["exit_short"] = (known & (df["trend_close"] >= df["trend_sma"])).astype(int)
    return df


def position_stake(
    equity: float,
    risk_per_trade: float,
    stop_distance: float,
    leverage: float,
    max_notional: float,
    min_stake: float | None,
) -> float:
    """Margin to post so a stop out loses risk_per_trade of equity.

    stop_distance is relative to entry (0.05 means 5%). Returns 0 to skip the
    trade, including when it would land below the exchange minimum: never round up.
    """
    usable = equity > 0 and leverage > 0 and max_notional > 0
    if not (usable and stop_distance > 0 and math.isfinite(stop_distance)):
        return 0.0
    notional = min(equity * risk_per_trade / stop_distance, max_notional)
    stake = notional / leverage
    if min_stake is not None and stake < min_stake:
        return 0.0
    return stake


def best_price(trade) -> float:
    """Best price since entry. Freqtrade leaves min/max rate unset until the first update."""
    extreme = trade.min_rate if trade.is_short else trade.max_rate
    return extreme if extreme is not None else trade.open_rate


def chandelier_stop(extreme: float, atr_value: float, atr_mult: float, is_short: bool) -> float:
    """Stop price trailing the best price since entry by atr_mult ATRs."""
    offset = atr_mult * atr_value
    return extreme + offset if is_short else extreme - offset


class TrendV1(IStrategy):
    """4h trend filter, 1h breakout entries, 1h ATR stops."""

    INTERFACE_VERSION = 3
    timeframe = "1h"
    trend_timeframe = "4h"
    trend_len_scale = 1
    can_short = True
    minimal_roi = {"0": 100}  # no ROI exits: trend flip or stop only
    stoploss = -0.25  # backstop only; custom_stoploss sets the real stop
    use_custom_stoploss = True
    process_only_new_candles = True
    startup_candle_count = 850  # 200 candles of 4h trend, in 1h candles, plus margin

    @property
    def params(self) -> dict:
        return {**DEFAULT_PARAMS, **self.config.get("traderito", {}).get("params", {})}

    def informative_pairs(self):
        if self.trend_timeframe == self.timeframe:
            return []
        return [(pair, self.trend_timeframe) for pair in self.dp.current_whitelist()]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        p = self.params
        dataframe["atr"] = atr(dataframe, p["atr_len"])
        if self.trend_timeframe == self.timeframe:
            dataframe["trend_close"] = dataframe["close"]
            trend_len = p["trend_len"] * self.trend_len_scale
            dataframe["trend_sma"] = dataframe["close"].rolling(trend_len).mean()
            return dataframe
        inf = self.dp.get_pair_dataframe(metadata["pair"], self.trend_timeframe)
        return add_trend(dataframe, inf, p["trend_len"], self.timeframe, self.trend_timeframe)

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return entry_signals(dataframe, self.params["breakout_len"])

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return exit_signals(dataframe)

    def custom_stake_amount(
        self,
        pair: str,
        current_time: datetime,
        current_rate: float,
        proposed_stake: float,
        min_stake: float | None,
        max_stake: float,
        leverage: float,
        entry_tag: str | None,
        side: str,
        **kwargs,
    ) -> float:
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df.empty:
            return 0.0
        risk = self.config["traderito"]
        equity = self.wallets.get_total_stake_amount()
        slots = max(self.config["max_open_trades"], 1)  # -1 means unlimited
        stake = position_stake(
            equity=equity,
            risk_per_trade=risk["risk_per_trade"],
            stop_distance=self.params["atr_mult"] * df["atr"].iat[-1] / current_rate,
            leverage=leverage,
            max_notional=equity * risk["max_leverage"] / slots,
            min_stake=min_stake,
        )
        return min(stake, max_stake)

    def leverage(
        self,
        pair: str,
        current_time: datetime,
        current_rate: float,
        proposed_leverage: float,
        max_leverage: float,
        entry_tag: str | None,
        side: str,
        **kwargs,
    ) -> float:
        return min(self.config["traderito"]["max_leverage"], max_leverage)

    def custom_stoploss(
        self,
        pair: str,
        trade: Trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        after_fill: bool,
        **kwargs,
    ) -> float | None:
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df.empty or not df["atr"].iat[-1] > 0:
            return None  # keep the current stop
        stop = chandelier_stop(
            best_price(trade), df["atr"].iat[-1], self.params["atr_mult"], trade.is_short
        )
        return stoploss_from_absolute(
            stop, current_rate, is_short=trade.is_short, leverage=trade.leverage
        )


class TrendV1Pure4h(TrendV1):
    """Everything on 4h candles."""

    timeframe = "4h"
    trend_timeframe = "4h"
    startup_candle_count = 250


class TrendV1Pure1h(TrendV1):
    """Everything on 1h candles; the trend SMA is 4x longer to span the same time as 4h."""

    trend_timeframe = "1h"
    trend_len_scale = 4
    startup_candle_count = 850
```

Design notes for the reviewer:
- ATR and the trend use simple rolling means, not recursive EMAs, so the startup length cannot change indicator values (recursive analysis in Task 5 confirms it).
- `startup_candle_count = 850` covers the longest grid trend (200 candles of 4h, which is 800 candles of 1h).
- `stoploss = -0.25` is only a backstop. Freqtrade never loosens a stop, so the chandelier stop only ever tightens.
- Sizing: `max_notional = equity × max_leverage / max(max_open_trades, 1)`, so all positions together stay within the profile's leverage.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `31 passed` (11 config, 20 strategy).

- [ ] **Step 5: Check Freqtrade loads all three variants**

Run: `docker compose run --rm ft list-strategies --config config/bots/paper_balanced.json 2>/dev/null | grep -E "TrendV1"`
Expected: three rows (`TrendV1`, `TrendV1Pure1h`, `TrendV1Pure4h`), each with status `OK`.

- [ ] **Step 6: Commit**

```bash
git add user_data/strategies/trend_v1.py tests/test_trend_v1.py
git commit -m "Add trend_v1 strategy with 4h and 1h variants"
```

---

### Task 4: Market data and the holdout record

**Files:**
- Create: `scripts/fetch_hyperliquid.py`
- Create: `config/backtest/hyperliquid.json`
- Create: `config/backtest/binance.json`
- Create: `docs/backtests/holdout.json`

**Interfaces:**
- Consumes: bot configs from Task 2 (`traderito.backtest_pairs`, `datadir`).
- Produces: Freqtrade feather data under `user_data/data/hyperliquid/futures/` and `user_data/data/binance/futures/` (files named `<PAIR>-<tf>-futures.feather`, `<PAIR>-1h-funding_rate.feather`, plus `-1h-mark.feather` on Binance). The two backtest overlays: `config/backtest/hyperliquid.json` (fee 0.00095, Hyperliquid taker plus slippage buffer) and `config/backtest/binance.json` (Binance exchange, USDT majors, fee 0.001). `docs/backtests/holdout.json` with keys `start` and `end` as `YYYYMMDD` strings, read by Task 7.

- [ ] **Step 1: Write `scripts/fetch_hyperliquid.py`**

```python
"""Append Hyperliquid candles and funding rates to the local Freqtrade datadir.

`freqtrade download-data` refuses Hyperliquid because its API only serves the
latest 5000 candles. Calling Freqtrade's own downloader directly still works,
and running it daily grows the history past that limit.

Usage: python scripts/fetch_hyperliquid.py config/bots/paper_aggressive.json
"""

import sys
from pathlib import Path

from freqtrade.configuration import Configuration
from freqtrade.data.history.history_utils import refresh_backtest_ohlcv_data
from freqtrade.resolvers import ExchangeResolver


TIMEFRAMES = ["1h", "4h"]
NEW_PAIR_DAYS = 900  # a bit more than 5000 4h candles; the exchange serves no more


def main(config_file: str) -> None:
    config = Configuration.from_files([config_file])
    exchange = ExchangeResolver.load_exchange(config, validate=False)
    missing = refresh_backtest_ohlcv_data(
        exchange,
        pairs=config["traderito"]["backtest_pairs"],
        timeframes=TIMEFRAMES,
        datadir=Path(config["datadir"]),
        trading_mode="futures",
        new_pairs_days=NEW_PAIR_DAYS,
    )
    if missing:
        sys.exit("Not downloaded:\n" + "\n".join(missing))


if __name__ == "__main__":
    main(sys.argv[1])
```

No unit test: the script only wires Freqtrade's own downloader, and Step 4 checks its output.

- [ ] **Step 2: Write the backtest overlays**

`config/backtest/hyperliquid.json`:
```json
{
  "fee": 0.00095
}
```

`config/backtest/binance.json`:
```json
{
  "exchange": {
    "name": "binance",
    "pair_whitelist": ["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT", "XRP/USDT:USDT", "DOGE/USDT:USDT", "BNB/USDT:USDT"],
    "pair_blacklist": []
  },
  "stake_currency": "USDT",
  "pairlists": [{"method": "StaticPairList"}],
  "fee": 0.001,
  "traderito": {
    "backtest_pairs": ["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT", "XRP/USDT:USDT", "DOGE/USDT:USDT", "BNB/USDT:USDT"]
  }
}
```

- [ ] **Step 3: Fetch Hyperliquid data for every profile's pairs**

The aggressive list contains the balanced and conservative ones. This takes about 12 minutes; do not run other Hyperliquid commands meanwhile.

Run: `docker compose run --rm --entrypoint python ft scripts/fetch_hyperliquid.py config/bots/paper_aggressive.json`
Expected: exit code 0. Rate limit warnings that end in a retry are normal. A final `Not downloaded:` list means a pair failed; rerun the command (it appends).

- [ ] **Step 4: Check the Hyperliquid ranges**

Run: `docker compose run --rm ft list-data --config config/bots/paper_aggressive.json --show-timerange --trading-mode futures 2>/dev/null | grep USDC`
Expected: for every pair, a `1h futures` row starting within a day of 2026-03-06 (about 5000 candles), a `4h futures` row reaching back about 833 days (mid 2024) or to the pair's listing, and a `1h funding_rate` row. The holdout (Step 6) needs 1h candles from 2026-03-27 onward (850 candles of warmup before 2026-05-01).

- [ ] **Step 5: Download Binance history for the walk forward**

Run: `docker compose run --rm ft download-data --config config/bots/paper_balanced.json --config config/backtest/binance.json --timerange 20201101-20260501 --timeframes 1h 4h`
Expected: exit code 0, and `ls user_data/data/binance/futures/` shows `1h-futures`, `4h-futures`, `1h-mark` and `1h-funding_rate` files for BTC, ETH, SOL, XRP, DOGE and BNB.

- [ ] **Step 6: Record the holdout before any tuning**

`docs/backtests/holdout.json`:
```json
{
  "start": "20260501",
  "end": "20261001",
  "recorded": "2026-09-30",
  "note": "Most recent five months on Hyperliquid. Five and not six because Hyperliquid serves 5000 1h candles and the 4h trend needs 850 of them as warmup. A smoke backtest with untuned default parameters (conservative profile, BTC and ETH) touched this window on 2026-09-30 while planning; no tuning has used it."
}
```

- [ ] **Step 7: Commit**

```bash
git add scripts/fetch_hyperliquid.py config/backtest docs/backtests/holdout.json
git commit -m "Add market data fetch and record the holdout window"
```

---

### Task 5: Bias checks

**Files:**
- Create: `config/backtest/bias_check.json`
- Create: `scripts/check_strategy.sh`

**Interfaces:**
- Consumes: strategy (Task 3), Binance data and overlay (Task 4).
- Produces: `scripts/check_strategy.sh`, exit code 0 only when every variant passes Freqtrade's lookahead and recursive analysis. Run it before every commit that touches `user_data/strategies/`.

- [ ] **Step 1: Write the overlay**

`config/backtest/bias_check.json`:
```json
{"available_capital": 1000000000}
```

Lookahead analysis forces a fixed stake of 10000; with the paper bots' $100 `available_capital` it would find almost no trades and report "too few trades". The analysis compares signals, not sizes, so lifting capital here is safe.

- [ ] **Step 2: Write `scripts/check_strategy.sh`**

```sh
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
```

- [ ] **Step 3: Run it**

Run: `docker compose run --rm --entrypoint sh ft scripts/check_strategy.sh`
Expected (about 30 seconds), exit code 0:
```
TrendV1 lookahead: ok
TrendV1 recursive: ok
TrendV1Pure4h lookahead: ok
TrendV1Pure4h recursive: ok
TrendV1Pure1h lookahead: ok
TrendV1Pure1h recursive: ok
```

- [ ] **Step 4: Prove the check catches lookahead**

Temporarily change the long entry in `entry_signals` from `(df["close"] > upper)` to `(df["close"].shift(-1) > upper)` (it peeks at the next candle's close). Rerun Step 3.
Expected: every `lookahead` line says `FAILED` and the exit code is 1. Then revert the change and confirm with `git diff --stat user_data/strategies/` that nothing is left.

Do not use `high.shift(-1)` inside the channel as the mutation: it makes `close > upper` impossible, removes long signals entirely, and the check correctly reports no bias.

- [ ] **Step 5: Commit**

```bash
git add config/backtest/bias_check.json scripts/check_strategy.sh
git commit -m "Add lookahead and recursive bias checks"
```

---

### Task 6: Walk forward parameter selection

**Files:**
- Create: `scripts/walkforward.py`
- Test: `tests/test_walkforward.py`
- Create (output): `docs/backtests/walkforward.json`

**Interfaces:**
- Consumes: strategy variants (Task 3), overlays and data (Task 4).
- Produces: `VARIANTS: list[str]`, `Runner(config_files: list[str])` with `Runner.backtest(strategy: str, params: dict, start: date, end: date) -> dict` returning `profit_total`, `max_drawdown_account`, `total_trades`, `profit_factor`, `calmar`; `parse_day(value: str) -> date`; `missing_data(pairs: list[str], datadir: Path) -> list[str]`. `docs/backtests/walkforward.json` maps each variant to a list of folds `{"test_start", "test_end", "params" (dict or null), "test" (stats dict or null)}`. Task 7 imports `VARIANTS`, `Runner` and `parse_day`.

- [ ] **Step 1: Write the failing tests**

`tests/test_walkforward.py`:
```python
from datetime import date

from walkforward import grid_combos, make_folds, missing_data, pick_best


def test_folds_step_by_test_window_and_stay_before_end():
    folds = make_folds(date(2021, 1, 1), date(2023, 1, 1), train_months=12, test_months=6)
    assert folds == [
        (date(2021, 1, 1), date(2022, 1, 1), date(2022, 7, 1)),
        (date(2021, 7, 1), date(2022, 7, 1), date(2023, 1, 1)),
    ]


def test_no_folds_when_range_too_short():
    assert make_folds(date(2021, 1, 1), date(2021, 12, 1), 12, 6) == []


def test_grid_is_full_product():
    combos = grid_combos({"a": [1, 2], "b": [3, 4, 5]})
    assert len(combos) == 6
    assert {"a": 2, "b": 5} in combos


def stats(calmar, trades):
    return {"calmar": calmar, "total_trades": trades}


def test_pick_best_ignores_runs_with_too_few_trades():
    results = [({"p": 1}, stats(9.0, 3)), ({"p": 2}, stats(1.0, 30)), ({"p": 3}, stats(2.0, 25))]
    assert pick_best(results, min_trades=20) == {"p": 3}


def test_pick_best_none_when_nothing_qualifies():
    assert pick_best([({"p": 1}, stats(5.0, 2))], min_trades=20) is None


def test_missing_data_lists_pairs_without_every_file(tmp_path):
    futures = tmp_path / "futures"
    futures.mkdir()
    for kind in ["1h-futures", "4h-futures", "1h-funding_rate"]:
        (futures / f"BTC_USDC_USDC-{kind}.feather").touch()
    (futures / "ETH_USDC_USDC-1h-futures.feather").touch()
    pairs = ["BTC/USDC:USDC", "ETH/USDC:USDC", "SOL/USDC:USDC"]
    assert missing_data(pairs, tmp_path) == ["ETH/USDC:USDC", "SOL/USDC:USDC"]
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_walkforward.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'walkforward'`.

- [ ] **Step 3: Write `scripts/walkforward.py`**

```python
"""Walk forward parameter selection for the trend_v1 variants.

For each fold, every grid combination is backtested on the train window and the
best one (highest Calmar with enough trades) is backtested once on the next
test window. Only test windows count as out of sample evidence.

Usage:
  python scripts/walkforward.py START END OUT.json CONFIG [CONFIG ...]
  python scripts/walkforward.py 20210101 20260501 docs/backtests/walkforward.json \
      config/bots/paper_balanced.json config/backtest/binance.json
"""

import contextlib
import io
import itertools
import json
import sys
from datetime import date, datetime
from pathlib import Path

from dateutil.relativedelta import relativedelta

from freqtrade.commands.optimize_commands import setup_optimize_configuration
from freqtrade.enums import RunMode
from freqtrade.misc import pair_to_filename
from freqtrade.optimize.backtesting import Backtesting


VARIANTS = ["TrendV1", "TrendV1Pure4h", "TrendV1Pure1h"]
GRID = {"trend_len": [50, 100, 200], "breakout_len": [20, 40, 60], "atr_mult": [2.0, 3.0, 4.0]}
TRAIN_MONTHS = 12
TEST_MONTHS = 6
MIN_TRAIN_TRADES = 20
DATA_FILES = ["1h-futures", "4h-futures", "1h-funding_rate"]
STATS = ("profit_total", "max_drawdown_account", "total_trades", "profit_factor", "calmar")


def make_folds(start: date, end: date, train_months: int, test_months: int) -> list[tuple]:
    """(train_start, test_start, test_end) windows stepping by test_months, all ending by end."""
    folds = []
    train_start = start
    while True:
        test_start = train_start + relativedelta(months=train_months)
        test_end = test_start + relativedelta(months=test_months)
        if test_end > end:
            return folds
        folds.append((train_start, test_start, test_end))
        train_start += relativedelta(months=test_months)


def grid_combos(grid: dict) -> list[dict]:
    return [dict(zip(grid, values)) for values in itertools.product(*grid.values())]


def pick_best(results: list[tuple[dict, dict]], min_trades: int) -> dict | None:
    """Params with the best Calmar among runs with enough trades, or None if none qualify."""
    eligible = [(params, stats) for params, stats in results if stats["total_trades"] >= min_trades]
    if not eligible:
        return None
    return max(eligible, key=lambda ps: ps[1]["calmar"])[0]


def missing_data(pairs: list[str], datadir: Path) -> list[str]:
    """Pairs lacking a file every variant's futures backtest needs."""
    return [
        pair
        for pair in pairs
        if not all(
            (datadir / "futures" / f"{pair_to_filename(pair)}-{kind}.feather").exists()
            for kind in DATA_FILES
        )
    ]


class Runner:
    """Runs backtests in process, reusing one exchange object across runs."""

    def __init__(self, config_files: list[str]):
        self.config_files = config_files
        self.exchange = None

    def backtest(self, strategy: str, params: dict, start: date, end: date) -> dict:
        args = {
            "config": self.config_files,
            "strategy": strategy,
            "timerange": f"{start:%Y%m%d}-{end:%Y%m%d}",
            "export": "none",
        }
        config = setup_optimize_configuration(args, RunMode.BACKTEST)
        config["exchange"]["pair_whitelist"] = config["traderito"]["backtest_pairs"]
        config["pairlists"] = [{"method": "StaticPairList"}]
        config["traderito"]["params"] = params
        missing = missing_data(config["exchange"]["pair_whitelist"], Path(config["datadir"]))
        if missing:
            raise SystemExit(f"No downloaded data for {missing}. Download it first.")
        with contextlib.redirect_stdout(io.StringIO()):
            bt = Backtesting(config, self.exchange)
            bt.start()
        self.exchange = bt.exchange
        stats = bt.results["strategy"][strategy]
        return {key: stats[key] for key in STATS}


def walk_forward(runner: Runner, start: date, end: date) -> dict:
    report = {}
    for strategy in VARIANTS:
        folds = []
        for train_start, test_start, test_end in make_folds(start, end, TRAIN_MONTHS, TEST_MONTHS):
            train = [
                (params, runner.backtest(strategy, params, train_start, test_start))
                for params in grid_combos(GRID)
            ]
            best = pick_best(train, MIN_TRAIN_TRADES)
            test = runner.backtest(strategy, best, test_start, test_end) if best else None
            folds.append(
                {"test_start": str(test_start), "test_end": str(test_end), "params": best, "test": test}
            )
            print(strategy, test_start, best, test, flush=True)
        report[strategy] = folds
    return report


def parse_day(value: str) -> date:
    return datetime.strptime(value, "%Y%m%d").date()


if __name__ == "__main__":
    start, end, out, *configs = sys.argv[1:]
    report = walk_forward(Runner(configs), parse_day(start), parse_day(end))
    with open(out, "w") as f:
        json.dump(report, f, indent=2)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `37 passed`.

- [ ] **Step 5: Run the walk forward**

8 folds × 27 combinations × 3 variants is 648 train backtests plus 24 test backtests, at 2 to 5 seconds each: about 40 minutes. Run it in the background.

Run:
```bash
docker compose run --rm --entrypoint python ft scripts/walkforward.py 20210101 20260501 docs/backtests/walkforward.json config/bots/paper_balanced.json config/backtest/binance.json > user_data/logs/walkforward.log 2>&1
```
Expected: exit code 0; the log gets one line per variant and fold starting with the variant name (`grep -c "^TrendV1" user_data/logs/walkforward.log` prints 24); `docs/backtests/walkforward.json` has keys `TrendV1`, `TrendV1Pure4h`, `TrendV1Pure1h`, each with 8 folds. A fold whose `params` is null means no combination reached 20 train trades; that is a result, not an error.

- [ ] **Step 6: Commit**

```bash
git add scripts/walkforward.py tests/test_walkforward.py docs/backtests/walkforward.json
git commit -m "Add walk forward runner and Binance results"
```

---

### Task 7: Holdout and the gate 0 report

**Files:**
- Create: `scripts/holdout.py`
- Test: `tests/test_holdout.py`
- Create (output): `docs/backtests/holdout_results.json`, `docs/backtests/gate0.md`
- Create: `docs/gates.md`

**Interfaces:**
- Consumes: `VARIANTS`, `Runner`, `parse_day` (Task 6), `walkforward.json` (Task 6), `holdout.json` (Task 4), `traderito.drawdown_hard` (Task 2).
- Produces: `latest_params(folds) -> dict | None`, `oos_trades(folds) -> int`, `oos_summary(folds) -> dict`, `buy_and_hold(candles, start, end) -> float`, `gate0_failures(stats, drawdown_hard, trades_out_of_sample) -> list[str]`. The gate 0 evidence for the operator.

- [ ] **Step 1: Write the failing tests**

`tests/test_holdout.py`:
```python
import pandas as pd
import pytest

from holdout import buy_and_hold, gate0_failures, latest_params, oos_summary, oos_trades


FOLDS = [
    {"params": {"p": 1}, "test": {"total_trades": 40}},
    {"params": {"p": 2}, "test": {"total_trades": 30}},
    {"params": None, "test": None},
]


def test_latest_params_skips_folds_without_a_pick():
    assert latest_params(FOLDS) == {"p": 2}
    assert latest_params([{"params": None, "test": None}]) is None


def test_oos_trades_sums_test_windows_only():
    assert oos_trades(FOLDS) == 70


def test_oos_summary_compounds_test_windows():
    folds = [
        {"params": {}, "test": {"profit_total": 0.10, "max_drawdown_account": 0.05, "total_trades": 10}},
        {"params": {}, "test": {"profit_total": -0.10, "max_drawdown_account": 0.12, "total_trades": 5}},
        {"params": None, "test": None},
    ]
    summary = oos_summary(folds)
    assert summary["windows"] == 2
    assert summary["compounded_return"] == pytest.approx(1.1 * 0.9 - 1)
    assert summary["worst_drawdown"] == 0.12
    assert summary["trades"] == 15


def test_buy_and_hold_uses_first_and_last_close_in_window():
    candles = pd.DataFrame(
        {"date": pd.date_range("2026-01-01", periods=4, freq="4h", tz="UTC"), "close": [100, 50, 80, 120]}
    )
    start = pd.Timestamp("2026-01-01 04:00", tz="UTC")
    end = pd.Timestamp("2026-01-01 12:00", tz="UTC")
    assert buy_and_hold(candles, start, end) == pytest.approx(80 / 50 - 1)


def stats(profit, drawdown):
    return {"profit_total": profit, "max_drawdown_account": drawdown}


def test_gate0_passes_profitable_shallow_well_sampled_run():
    assert gate0_failures(stats(0.05, 0.08), drawdown_hard=0.15, trades_out_of_sample=150) == []


def test_gate0_lists_every_failure():
    failures = gate0_failures(stats(0.0, 0.15), drawdown_hard=0.15, trades_out_of_sample=99)
    assert len(failures) == 3
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_holdout.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'holdout'`.

- [ ] **Step 3: Write `scripts/holdout.py`**

```python
"""Evaluate every profile and variant once on the frozen holdout, on Hyperliquid data.

Each variant uses the parameters its most recent walk forward fold picked. Prints
a markdown table for the gate 0 report and writes the raw numbers as JSON.

Usage: python scripts/holdout.py WALKFORWARD.json HOLDOUT.json OUT.json
"""

import json
import sys

import pandas as pd

from freqtrade.configuration import Configuration
from walkforward import VARIANTS, Runner, parse_day


PROFILES = ["conservative", "balanced", "aggressive"]
BTC_4H = "user_data/data/hyperliquid/futures/BTC_USDC_USDC-4h-futures.feather"
MIN_OOS_TRADES = 100


def latest_params(folds: list[dict]) -> dict | None:
    """Params from the most recent fold that picked any."""
    for fold in reversed(folds):
        if fold["params"]:
            return fold["params"]
    return None


def oos_trades(folds: list[dict]) -> int:
    return sum(fold["test"]["total_trades"] for fold in folds if fold["test"])


def oos_summary(folds: list[dict]) -> dict:
    """Compounded return, worst drawdown and trades over the walk forward test windows."""
    tests = [fold["test"] for fold in folds if fold["test"]]
    growth = 1.0
    for test in tests:
        growth *= 1 + test["profit_total"]
    return {
        "windows": len(tests),
        "compounded_return": growth - 1,
        "worst_drawdown": max((t["max_drawdown_account"] for t in tests), default=0.0),
        "trades": sum(t["total_trades"] for t in tests),
    }


def buy_and_hold(candles: pd.DataFrame, start, end) -> float:
    window = candles[(candles["date"] >= start) & (candles["date"] < end)]
    return window["close"].iloc[-1] / window["close"].iloc[0] - 1


def gate0_failures(stats: dict, drawdown_hard: float, trades_out_of_sample: int) -> list[str]:
    failures = []
    if stats["profit_total"] <= 0:
        failures.append("not profitable after costs")
    if stats["max_drawdown_account"] >= drawdown_hard:
        failures.append("drawdown at or above the hard limit")
    if trades_out_of_sample < MIN_OOS_TRADES:
        failures.append(f"fewer than {MIN_OOS_TRADES} out of sample trades")
    return failures


def main(walkforward_file: str, holdout_file: str, out_file: str) -> None:
    walkforward = json.load(open(walkforward_file))
    holdout = json.load(open(holdout_file))
    start, end = parse_day(holdout["start"]), parse_day(holdout["end"])
    btc = pd.read_feather(BTC_4H)
    bench = buy_and_hold(btc, pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC"))
    print("| variant | test windows | compounded return | worst drawdown | trades |")
    print("|---|---|---|---|---|")
    for variant in VARIANTS:
        s = oos_summary(walkforward[variant])
        print(
            f"| {variant} | {s['windows']} | {s['compounded_return']:.2%} "
            f"| {s['worst_drawdown']:.2%} | {s['trades']} |"
        )
    print(f"\nHoldout {start} to {end}. BTC buy and hold: {bench:.2%}. Not trading: 0.00%.\n")
    print("| profile | variant | profit | max drawdown | trades | profit factor | gate 0 |")
    print("|---|---|---|---|---|---|---|")
    rows = []
    for profile in PROFILES:
        bot = f"config/bots/paper_{profile}.json"
        runner = Runner([bot, "config/backtest/hyperliquid.json"])
        drawdown_hard = Configuration.from_files([bot])["traderito"]["drawdown_hard"]
        for variant in VARIANTS:
            params = latest_params(walkforward[variant])
            if params is None:
                print(f"| {profile} | {variant} | no walk forward pick | | | | fail |")
                continue
            stats = runner.backtest(variant, params, start, end)
            trades = oos_trades(walkforward[variant]) + stats["total_trades"]
            failures = gate0_failures(stats, drawdown_hard, trades)
            rows.append({"profile": profile, "variant": variant, "params": params,
                         "stats": stats, "oos_trades": trades, "failures": failures})
            verdict = "pass" if not failures else "fail: " + "; ".join(failures)
            print(
                f"| {profile} | {variant} | {stats['profit_total']:.2%} "
                f"| {stats['max_drawdown_account']:.2%} | {stats['total_trades']} "
                f"| {stats['profit_factor']:.2f} | {verdict} |"
            )
    with open(out_file, "w") as f:
        json.dump({"holdout": holdout, "btc_buy_and_hold": bench, "rows": rows}, f, indent=2)


if __name__ == "__main__":
    main(*sys.argv[1:])
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `43 passed`.

- [ ] **Step 5: Run the holdout, once**

This is the only run that touches the holdout window. Do not rerun it after changing anything; a change after this point needs a new holdout window, recorded first.

Run:
```bash
docker compose run --rm --entrypoint python ft scripts/holdout.py docs/backtests/walkforward.json docs/backtests/holdout.json docs/backtests/holdout_results.json 2>/dev/null | grep -E "^\||^Holdout" | tee user_data/logs/holdout_tables.md
```
Expected: a walk forward table with 3 variant rows, the holdout line with the BTC buy and hold return, and a holdout table with 9 rows (3 profiles × 3 variants), each ending in `pass` or `fail: <reasons>`.

- [ ] **Step 6: Write `docs/backtests/gate0.md`**

Fill every section from the outputs above; no section stays empty.

```markdown
# Gate 0: trend_v1 backtest evidence

Date: <day the holdout ran>
Freqtrade 2026.9. Spec: docs/superpowers/specs/2026-09-30-trading-core-design.md, section 11.

## Walk forward (Binance majors, 2021-01-01 to 2026-05-01, out of sample windows only)

<walk forward table from user_data/logs/holdout_tables.md>

Parameters picked per fold: <one line per variant listing the params dicts from walkforward.json, noting any fold with no pick>.
Configurations tested: 27 per fold per variant, 648 in total. Discount the best results accordingly.

## Holdout (Hyperliquid, 2026-05-01 to 2026-10-01)

<holdout line and table from user_data/logs/holdout_tables.md>

## Caveats

- Backtest pair lists are the volume ranking of 2026-09-30: survivorship bias, strongest for the aggressive profile.
- A smoke backtest with default parameters touched the holdout window on 2026-09-30 while planning (see holdout.json).
- Parameters were selected on Binance, costs and funding are Binance's there; the holdout uses Hyperliquid's.
- The winning variant is chosen on the holdout, which spends a little of its independence (3 options).

## Reading

<Per profile: which variants pass, which fail and why, and how each compares with BTC buy and hold and with not trading. State plainly if nothing passes.>
```

- [ ] **Step 7: Start the gate log**

`docs/gates.md`:
```markdown
# Promotion gates

Each gate needs the operator's explicit decision. Spec section 13.2.

| Date | Stage | Bot or profile | Evidence | Decision |
|---|---|---|---|---|
| <date> | 0. Backtest | all profiles | docs/backtests/gate0.md | pending operator |
```

- [ ] **Step 8: Commit**

```bash
git add scripts/holdout.py tests/test_holdout.py docs/backtests/holdout_results.json docs/backtests/gate0.md docs/gates.md
git commit -m "Add holdout evaluation and gate 0 report"
```

The operator reads `gate0.md` and records the decision in `docs/gates.md`. Nothing is promoted by this plan.

---

### Task 8: Local paper rehearsal

A rehearsal of the paper bots on this machine with Telegram and FreqUI. It proves the plumbing; the gate 1 paper clock only starts on the VPS (Plan 3), since a laptop sleeps.

**Files:**
- Modify: `docker-compose.yml` (add three bot services)
- Create: `config/secrets.example.json`
- Create (gitignored, not committed): `secrets/paper_conservative.json`, `secrets/paper_balanced.json`, `secrets/paper_aggressive.json`

**Interfaces:**
- Consumes: bot configs (Task 2), strategy (Task 3).
- Produces: Compose services `paper_conservative`, `paper_balanced`, `paper_aggressive`, each with its own SQLite DB at `user_data/db/<bot>.sqlite`, log at `user_data/logs/<bot>.log`, and REST API on `127.0.0.1:8081`, `8082`, `8083`. Plan 2's supervisor talks to these APIs.

- [ ] **Step 1: Write `config/secrets.example.json`**

```json
{
  "telegram": {
    "enabled": true,
    "token": "<bot token from @BotFather, one per bot>",
    "chat_id": "<id of the shared group chat>",
    "authorized_users": ["<your numeric Telegram user id>"]
  },
  "api_server": {
    "enabled": true,
    "listen_ip_address": "0.0.0.0",
    "listen_port": 8080,
    "verbosity": "error",
    "jwt_secret_key": "<random string>",
    "ws_token": [],
    "CORS_origins": [],
    "username": "<username>",
    "password": "<password>"
  }
}
```

Paper bots need no wallet keys (verified: a dry run bot starts on Hyperliquid without them). Live bots add an `exchange` block with `walletAddress` and `privateKey` in a later plan. `listen_ip_address` is `0.0.0.0` inside the container; Compose publishes the port on `127.0.0.1` only.

- [ ] **Step 2: Create the three secrets files (operator)**

The operator creates three Telegram bots with @BotFather, adds all three to one private group, and gets the group's chat id and their own user id (for example from @userinfobot). Then:
```bash
mkdir -p secrets && chmod 700 secrets
cp config/secrets.example.json secrets/paper_conservative.json
cp config/secrets.example.json secrets/paper_balanced.json
cp config/secrets.example.json secrets/paper_aggressive.json
chmod 600 secrets/*.json
```
Fill each file with its own token and a unique `jwt_secret_key` (`python3 -c "import secrets; print(secrets.token_hex(32))"`); chat id and user id are the same in all three.

- [ ] **Step 3: Add the bot services to `docker-compose.yml`**

Append under `services:`:
```yaml
  paper_conservative:
    <<: *freqtrade
    restart: unless-stopped
    command: >
      trade
      --config config/bots/paper_conservative.json
      --config secrets/paper_conservative.json
      --db-url sqlite:////traderito/user_data/db/paper_conservative.sqlite
      --logfile /traderito/user_data/logs/paper_conservative.log
    ports:
      - "127.0.0.1:8081:8080"

  paper_balanced:
    <<: *freqtrade
    restart: unless-stopped
    command: >
      trade
      --config config/bots/paper_balanced.json
      --config secrets/paper_balanced.json
      --db-url sqlite:////traderito/user_data/db/paper_balanced.sqlite
      --logfile /traderito/user_data/logs/paper_balanced.log
    ports:
      - "127.0.0.1:8082:8080"

  paper_aggressive:
    <<: *freqtrade
    restart: unless-stopped
    command: >
      trade
      --config config/bots/paper_aggressive.json
      --config secrets/paper_aggressive.json
      --db-url sqlite:////traderito/user_data/db/paper_aggressive.sqlite
      --logfile /traderito/user_data/logs/paper_aggressive.log
    ports:
      - "127.0.0.1:8083:8080"
```

- [ ] **Step 4: Start the bots and check they run**

Run:
```bash
docker compose up -d
sleep 120
grep -h "Bot heartbeat\|Whitelist with\|ERROR" user_data/logs/paper_*.log | tail -9
```
Expected: for each bot a `Whitelist with N pairs` line (2, 5 and 20 pairs) and `Bot heartbeat ... state='RUNNING'` lines; no `ERROR` lines.

- [ ] **Step 5: Check Telegram and FreqUI**

In the group, send `/status@<each bot's username>`: every bot answers (with "no active trade" at first). Open `http://127.0.0.1:8081` and log in with the API credentials; add the other two bots in FreqUI's bot selector (`http://127.0.0.1:8082`, `http://127.0.0.1:8083`).

- [ ] **Step 6: Check only you can command the bots**

Set `authorized_users` in `secrets/paper_conservative.json` to `["0"]`, run `docker compose restart paper_conservative`, send it `/status`. Expected: no reply, and `grep "Unauthorized user" user_data/logs/paper_conservative.log` shows your user id. Restore your real id and restart it again.

- [ ] **Step 7: Commit**

```bash
git add docker-compose.yml config/secrets.example.json
git status --short   # must not list anything under secrets/
git commit -m "Add local paper bots with Telegram and FreqUI"
```

Leave the bots running or stop them with `docker compose down`; paper history on this machine is not gate evidence.
