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
