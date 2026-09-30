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
