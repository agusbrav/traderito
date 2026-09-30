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
