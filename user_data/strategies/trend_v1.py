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
