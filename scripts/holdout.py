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
