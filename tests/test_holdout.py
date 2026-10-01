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
