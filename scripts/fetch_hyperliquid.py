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
