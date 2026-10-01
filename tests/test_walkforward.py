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
