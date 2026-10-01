# Traderito Plan 2: Supervisor

> **For agentic workers:** REQUIRED SUB SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An independent supervisor process that watches every bot and wallet every 15 seconds and enforces the risk limits of spec section 6 through an action ladder (alert, block entries, block a coin, deleverage, flatten via the bot, flatten directly with reduce only orders, lock), with Telegram control, an audit log, a heartbeat and a testnet fire drill.

**Architecture:** Plain Python modules in `supervisor/`, run in the same pinned Freqtrade image as the bots. `rules.py` is a pure function from observed state to actions and holds all the risk logic; thin adapters wrap Freqtrade's REST client (`freqtrade_api.py`), Hyperliquid's public info API and ccxt (`hyperliquid.py`), Telegram (`chat.py`) and SQLite (`store.py`); `main.py` loops observe, decide, execute, remember.

**Tech Stack:** Freqtrade 2026.9 image (Python 3.14, ccxt 4.5.84, requests, `freqtrade_client`), SQLite (stdlib), pytest 8.4.2, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-09-30-trading-core-design.md`, section 6 (supervisor), section 12 (operations) and section 13.1 (supervisor tests, fire drill).

**Prerequisites:** Plan 1 complete through Task 7. Task 6 of this plan smoke tests against the paper bots of Plan 1 Task 8, so that task must be done first (it needs the operator's Telegram tokens).

**Provenance:** every file below was prototyped on 2026-10-01 against Freqtrade 2026.9, live Hyperliquid mainnet responses and a scratch paper bot; 91 new tests pass (134 in the suite). The prototype ran the real loop against a paper bot: it detected an oversized position and closed it, alerted when the bot went down, and logged both. Findings already built into the code below:

- Freqtrade's `/stopbuy` pauses the trader and `/start` resumes it; `/reload_config` takes the API offline for seconds and is never used.
- The REST client returns `None` when a bot is unreachable, raises on timeouts, and reports refusals inside the JSON (`detail`, `error`, or a non empty `errors`); `ping()` itself crashes on bad credentials.
- Removing a blacklist entry needs the query as a list of tuples; a dict silently fails.
- `/balance` counts realized profit only; paper equity is `available_capital + profit_all_coin`.
- Freqtrade refuses a partial exit that would leave less than the exchange minimum, which is common at $100 per bot.
- Hyperliquid unified accounts are common (a top leaderboard account uses one); their perp equity is not the whole account.
- ccxt reports `markPrice` as `None` for Hyperliquid positions.
- A module named `telegram.py` would shadow `python-telegram-bot`, which Freqtrade imports for its own Telegram; the module is `chat.py`, and `supervisor/` is never on the bots' `PYTHONPATH`.

## Global Constraints

- Same image and commands as Plan 1: `docker compose run --rm --entrypoint python ft -m pytest -q` for tests; Freqtrade pinned to 2026.9.
- Every order the supervisor sends itself goes through `Flattener._reduce`, which always sets `reduceOnly`. Nothing in the supervisor can open or grow a position.
- Missing or stale data produces alerts only, never trading actions (spec invariant 4).
- A locked bot stays locked until `/unlock` from the operator's Telegram user ID (spec invariant 5).
- Transfers never count as profit or loss (spec invariant 7), including transfers made while the supervisor or a bot is down.
- Supervisor secrets come from a gitignored `.env`; bot API credentials and wallet addresses are read from each bot's gitignored `secrets/<name>.json`. Nothing secret enters git.
- Live wallets must be standard Hyperliquid accounts (mode `default`); anything else is treated as unknown equity.
- Commit messages are short and human, with no AI attribution or co author lines. No em dashes in committed files; prose in docs avoids dashes (except "on-chain" and "off-chain").

## Review Focus

1. **Hyperliquid's info API rate limited or down:** a live bot's equity and positions become unknown and the supervisor only alerts; the ledger cursor does not move past transfers it never read. Pinned by `test_exchange_outage_makes_live_equity_unknown` (Task 6) and `test_missing_data_never_trades` (Task 1).
2. **Telegram down:** commands are skipped for that poll but supervision continues. Pinned by `test_telegram_outage_never_blocks_supervision` (Task 6).
3. **A cut refused because the remainder is too small:** the whole trade is closed instead of retrying forever. Pinned by `test_cut_refused_as_too_small_closes_the_whole_trade` (Task 6).
4. **A withdrawal while the supervisor or the bot is down or locked:** it must not show up later as a drawdown and trigger a flatten. Pinned by `test_transfers_are_booked_even_when_the_bot_is_down_or_drifting`, `test_transfers_are_booked_while_locked` (Task 1) and `test_books_survive_a_restart` (Task 2).
5. **A position on the wallet the bot does not know about** (a manual trade by the operator): entries are blocked and the operator is alerted; the supervisor never closes it on its own. Pinned by `test_orphan_position_blocks_entries_and_does_not_flatten` (Task 1).

---

### Task 1: Decision rules

**Files:**
- Create: `supervisor/rules.py`
- Test: `tests/test_rules.py`
- Modify: `pyproject.toml` (add `supervisor` to `pythonpath`)
- Modify: `docker-compose.yml` (give the `ft` tool service a `PYTHONPATH` that includes `/traderito/supervisor`)

**Interfaces:**
- Consumes: nothing from earlier tasks (pure Python).
- Produces: dataclasses `Position(pair, notional, mark, liquidation, has_stop)`, `BotLimits(max_leverage, max_open_trades, daily_loss, drawdown_soft, drawdown_hard, liquidation_buffer, max_capital, expected)`, `BotView(name, live, limits, equity, transfers, positions, reachable, state, trades, config, candle_age_s, timeframe_s)`, `Settings(...)`, `Book(peak, day, day_start, locked, operator_paused, supervisor_paused, missing_stop, down_since, ledger_ms)`, `GlobalBook(peak, blocked_coins)`, `Action(kind, bot, pair, fraction, reason)`; functions `update_book`, `drawdown`, `daily_loss`, `deleverage_largest`, `bot_actions`, `global_actions`, `decide(views, books, gbook, settings, now, day) -> (actions, books, gbook)`, `merge`. Action kinds: `alert`, `block_entries`, `resume_entries`, `block_coin`, `unblock_coin`, `deleverage`, `exit_position`, `flatten`, `flatten_direct`, `stop`, `lock`.

- [ ] **Step 1: Point Python at `supervisor/`**

In `pyproject.toml` set:
```toml
pythonpath = ["user_data/strategies", "scripts", "supervisor"]
```
In `docker-compose.yml`, give the `ft` service its own environment (the anchor, which the bots share, stays as it is, so supervisor modules can never shadow a bot dependency):
```yaml
  ft:
    <<: *freqtrade
    profiles: ["tools"]
    environment:
      PYTHONPATH: /traderito/user_data/strategies:/traderito/scripts:/traderito/supervisor
```

- [ ] **Step 2: Write the failing tests**

`tests/test_rules.py`:
```python
from dataclasses import replace

import pytest

from rules import (
    Action,
    Book,
    BotLimits,
    BotView,
    GlobalBook,
    Position,
    Settings,
    bot_actions,
    decide,
    deleverage_largest,
    global_actions,
    merge,
    update_book,
)


S = Settings()
DAY = "2026-10-01"
EXPECTED = {"dry_run": False, "strategy": "TrendV1", "max_open_trades": 3}
LIMITS = BotLimits(
    max_leverage=1.5,
    max_open_trades=3,
    daily_loss=0.05,
    drawdown_soft=0.10,
    drawdown_hard=0.15,
    liquidation_buffer=0.30,
    max_capital=200,
    expected=EXPECTED,
)


def pos(pair="BTC/USDC:USDC", notional=40.0, mark=100.0, liquidation=None, has_stop=True):
    return Position(pair, notional, mark, liquidation, has_stop)


def view(**kw):
    positions = kw.pop("positions", (pos(),))
    base = dict(
        name="b1",
        live=True,
        limits=LIMITS,
        equity=100.0,
        transfers=0.0,
        positions=positions,
        reachable=True,
        state="running",
        trades={p.pair: (i + 1, 1.0) for i, p in enumerate(positions or ())},
        config=dict(EXPECTED),
        candle_age_s=600.0,
    )
    base.update(kw)
    return BotView(**base)


def book(**kw):
    return Book(**{"peak": 100.0, "day": DAY, "day_start": 100.0, **kw})


def kinds(actions):
    return [a.kind for a in actions]


def run(v, b=None, now=1000.0, day=DAY, extra=()):
    return bot_actions(v, b or book(), S, now, day, extra)


# Accounting


def test_deposit_raises_peak_and_day_start_without_counting_as_profit():
    b = update_book(book(), equity=150.0, transfers=50.0, day=DAY)
    assert (b.peak, b.day_start) == (150.0, 150.0)


def test_withdrawal_never_counts_as_drawdown():
    acts, b = run(view(equity=50.0, transfers=-50.0, positions=()))
    assert b.peak == 50.0
    assert "flatten" not in kinds(acts) and "block_entries" not in kinds(acts)


def test_new_utc_day_resets_day_start():
    b = update_book(book(day_start=120.0), equity=95.0, transfers=0.0, day="2026-10-02")
    assert (b.day, b.day_start) == ("2026-10-02", 95.0)


def test_unclassified_transfer_rebases_and_alerts():
    acts, b = run(view(equity=80.0, transfers=None, positions=()))
    assert (b.peak, b.day_start) == (80.0, 80.0)
    assert "alert" in kinds(acts) and "flatten" not in kinds(acts)


# Spec 6.5 rows


def test_daily_loss_blocks_entries_and_resumes_next_day():
    acts, b = run(view(equity=94.0, positions=()), book(peak=94.5, day_start=100.0))
    assert "block_entries" in kinds(acts) and b.supervisor_paused
    acts, b = run(view(equity=94.0, positions=(), state="paused"), b, day="2026-10-02")
    assert "resume_entries" in kinds(acts) and not b.supervisor_paused


def test_soft_drawdown_blocks_entries():
    acts, _ = run(view(equity=89.0, positions=()), book(peak=100.0, day_start=89.0))
    assert "block_entries" in kinds(acts)


def test_hard_drawdown_flattens_and_locks():
    acts, _ = run(view(equity=84.0), book(peak=100.0, day_start=84.0))
    assert kinds(acts) == ["flatten", "lock"]


def test_effective_leverage_above_profile_deleverages_largest_first():
    positions = (pos("BTC/USDC:USDC", 100.0), pos("ETH/USDC:USDC", 80.0))
    acts, _ = run(view(positions=positions, limits=replace(LIMITS, max_open_trades=1)))
    cut = [a for a in acts if a.kind == "deleverage" and a.reason.startswith("effective")]
    assert cut == [Action("deleverage", "b1", "BTC/USDC:USDC", 0.3, "effective leverage above profile")]


def test_leverage_inside_tolerance_does_nothing():
    acts, _ = run(view(positions=(pos(notional=54.0),), limits=replace(LIMITS, max_open_trades=1)))
    assert "deleverage" not in kinds(acts)


def test_single_position_above_its_share_is_cut_back():
    acts, _ = run(view(positions=(pos(notional=60.0),)))
    cut = [a for a in acts if a.kind == "deleverage"]
    assert cut[0].fraction == pytest.approx(1 - 50.0 / 60.0)


def test_position_near_liquidation_is_halved():
    acts, _ = run(view(positions=(pos(mark=100.0, liquidation=80.0),)))
    assert Action("deleverage", "b1", "BTC/USDC:USDC", 0.5, "too close to liquidation") in acts


def test_no_liquidation_check_without_buffer():
    limits = replace(LIMITS, liquidation_buffer=None)
    acts, _ = run(view(positions=(pos(mark=100.0, liquidation=99.0),), limits=limits))
    assert "deleverage" not in kinds(acts)


def test_missing_stop_blocks_then_exits_after_two_polls():
    v = view(positions=(pos(has_stop=False),))
    acts, b = run(v)
    assert "block_entries" in kinds(acts) and "exit_position" not in kinds(acts)
    acts, b = run(replace(v, state="paused"), b)
    assert Action("exit_position", "b1", "BTC/USDC:USDC", 0.0, "no stop on the exchange") in acts


def test_stop_check_only_for_live_bots():
    acts, _ = run(view(live=False, positions=(pos(has_stop=False),)))
    assert kinds(acts) == []


def test_orphan_position_blocks_entries_and_does_not_flatten():
    acts, _ = run(view(trades={}))
    assert "block_entries" in kinds(acts)
    assert not {"flatten", "flatten_direct", "exit_position"} & set(kinds(acts))


def test_config_drift_stops_and_locks():
    acts, _ = run(view(config={**EXPECTED, "dry_run": True}))
    assert kinds(acts) == ["stop", "lock"]


def test_unresponsive_with_positions_alerts_then_flattens_directly_after_five_minutes():
    v = view(reachable=False, state=None)
    acts, b = run(v, now=1000.0)
    assert kinds(acts) == ["alert"] and b.down_since == 1000.0
    acts, b = run(v, b, now=1000.0 + 299)
    assert kinds(acts) == ["alert"]
    acts, _ = run(v, b, now=1000.0 + 300)
    assert kinds(acts) == ["flatten_direct", "lock"]


def test_unresponsive_while_flat_only_alerts():
    acts, _ = run(view(reachable=False, positions=()), now=10_000.0, b=book(down_since=0.0))
    assert kinds(acts) == ["alert"]


def test_stale_candles_block_entries():
    acts, _ = run(view(candle_age_s=3 * 3600.0))
    assert "block_entries" in kinds(acts)


def test_equity_above_max_capital_alerts():
    acts, _ = run(view(equity=230.0, positions=()), book(peak=230.0, day_start=230.0))
    assert "alert" in kinds(acts)


# Invariants


@pytest.mark.parametrize("missing", ["equity", "positions"])
def test_missing_data_never_trades(missing):
    acts, _ = run(view(**{missing: None}, candle_age_s=10 * 3600.0), book(peak=1000.0))
    assert kinds(acts) == ["alert"]


def test_locked_bot_stays_locked_and_is_stopped_if_running():
    acts, b = run(view(), book(locked=True))
    assert kinds(acts) == ["stop", "alert"] and b.locked
    acts, b = run(view(state="stopped", equity=200.0), b)
    assert kinds(acts) == [] and b.locked


def test_operator_pause_is_not_resumed_by_the_supervisor():
    acts, _ = run(view(state="paused", positions=()), book(operator_paused=True, supervisor_paused=True))
    assert "resume_entries" not in kinds(acts)


# Spec 6.6 rows


def gview(name, equity, positions, **kw):
    return view(name=name, equity=equity, positions=positions, **kw)


def test_portfolio_notional_above_cap_pauses_every_bot():
    views = [gview("a", 100.0, (pos(notional=160.0),)), gview("b", 100.0, (pos("ETH/USDC:USDC", 160.0),))]
    _, _, pause = global_actions(views, GlobalBook(), S)
    assert set(pause) == {"a", "b"}


def test_portfolio_notional_far_above_cap_deleverages_largest():
    views = [gview("a", 100.0, (pos(notional=250.0),)), gview("b", 100.0, (pos("ETH/USDC:USDC", 150.0),))]
    acts, _, _ = global_actions(views, GlobalBook(), S)
    cuts = [a for a in acts if a.kind == "deleverage"]
    assert cuts == [Action("deleverage", "a", "BTC/USDC:USDC", 0.4, "portfolio notional far above cap")]


def test_coin_concentration_blocks_coin_on_other_bots_then_unblocks():
    views = [gview("a", 100.0, (pos(notional=90.0),)), gview("b", 100.0, ())]
    acts, gb, _ = global_actions(views, GlobalBook(), S)
    assert Action("block_coin", "b", "BTC/USDC:USDC", reason="BTC/USDC:USDC above coin cap") in acts
    views = [gview("a", 100.0, (pos(notional=50.0),)), gview("b", 100.0, ())]
    acts, gb, _ = global_actions(views, gb, S)
    assert Action("unblock_coin", "b", "BTC/USDC:USDC", reason="BTC/USDC:USDC back under coin cap") in acts
    assert gb.blocked_coins == {}


def test_portfolio_hard_drawdown_flattens_and_locks_everything():
    views = [gview("a", 40.0, ()), gview("b", 40.0, ())]
    acts, _, _ = global_actions(views, GlobalBook(peak=100.0), S)
    assert sorted(kinds(acts)) == ["flatten", "flatten", "lock", "lock"]


def test_portfolio_checks_skip_when_a_bot_has_no_data():
    acts, _, pause = global_actions([gview("a", None, ()), gview("b", 100.0, ())], GlobalBook(), S)
    assert kinds(acts) == ["alert"] and pause == {}


def test_total_capital_above_max_alerts():
    views = [gview("a", 400.0, ()), gview("b", 400.0, ())]
    acts, _, _ = global_actions(views, GlobalBook(), S)
    assert "alert" in kinds(acts)


def test_global_pause_resumes_through_bot_rules():
    views = [gview("a", 100.0, (pos(notional=160.0),)), gview("b", 100.0, (pos("ETH/USDC:USDC", 160.0),))]
    acts, books, gb = decide(views, {}, GlobalBook(), S, 1000.0, DAY)
    assert [a.bot for a in acts if a.kind == "block_entries"] == ["a", "b"]
    views = [replace(v, state="paused", positions=(), trades={}) for v in views]
    acts, books, gb = decide(views, books, gb, S, 1015.0, DAY)
    assert [a.bot for a in acts if a.kind == "resume_entries"] == ["a", "b"]


# Merging


def test_flatten_makes_smaller_actions_moot():
    acts = merge([Action("deleverage", "a", "X", 0.5), Action("flatten", "a"), Action("block_entries", "a")])
    assert kinds(acts) == ["flatten"]


def test_largest_cut_wins():
    acts = merge([Action("deleverage", "a", "X", 0.2), Action("deleverage", "a", "X", 0.5)])
    assert acts == [Action("deleverage", "a", "X", 0.5)]


def test_exit_replaces_cuts_on_the_same_position():
    acts = merge([Action("deleverage", "a", "X", 0.2), Action("exit_position", "a", "X")])
    assert kinds(acts) == ["exit_position"]


def test_deleverage_largest_stops_when_excess_is_covered():
    cuts = deleverage_largest([pos("A", 100.0), pos("B", 50.0)], 120.0)
    assert cuts == [("A", 1.0), ("B", 0.4)]


@pytest.mark.parametrize("situation", [{"reachable": False, "state": None}, {"config": {**EXPECTED, "dry_run": True}}])
def test_transfers_are_booked_even_when_the_bot_is_down_or_drifting(situation):
    _, b = run(view(equity=50.0, transfers=-50.0, positions=(), **situation))
    assert b.peak == 50.0


def test_transfers_are_booked_while_locked():
    _, b = run(view(equity=50.0, transfers=-50.0, positions=(), state="stopped"), book(locked=True))
    assert b.peak == 50.0
```

- [ ] **Step 3: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_rules.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'rules'`.

- [ ] **Step 4: Write `supervisor/rules.py`**

```python
"""Supervisor decisions: pure functions from what was observed to what to do.

Nothing here talks to the network or the clock; main.py gathers a BotView per
bot, calls decide(), executes the actions and stores the books. Spec section 6.
"""

from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class Position:
    pair: str
    notional: float  # absolute, at mark price
    mark: float
    liquidation: float | None
    has_stop: bool


@dataclass(frozen=True)
class BotLimits:
    max_leverage: float
    max_open_trades: int
    daily_loss: float
    drawdown_soft: float
    drawdown_hard: float
    liquidation_buffer: float | None
    max_capital: float
    expected: dict  # show_config fields that must match exactly


@dataclass(frozen=True)
class BotView:
    name: str
    live: bool
    limits: BotLimits
    equity: float | None  # None: equity source failed this poll
    transfers: float | None  # net deposits since last poll; None: a transfer we cannot classify
    positions: tuple[Position, ...] | None  # None: position source failed this poll
    reachable: bool  # bot REST API answered
    state: str | None = None  # running, paused or stopped
    trades: dict = field(default_factory=dict)  # pair -> (trade_id, amount)
    config: dict = field(default_factory=dict)  # show_config subset
    candle_age_s: float | None = None
    timeframe_s: int = 3600


@dataclass(frozen=True)
class Settings:
    notional_cap: float = 1.5  # total notional / total equity
    notional_hard_factor: float = 1.2  # above cap x this, deleverage instead of only blocking
    coin_cap: float = 0.4  # one coin's notional across bots / total equity
    portfolio_drawdown_hard: float = 0.2
    max_total_capital: float = 600.0
    unresponsive_s: float = 300.0
    missing_stop_polls: int = 2
    leverage_tolerance: float = 1.1  # act at limit x this, cut back to the limit
    capital_tolerance: float = 1.1
    stale_candles: float = 2.0  # stale when the last candle is older than this many timeframes


@dataclass
class Book:
    """What the supervisor remembers about one bot between polls."""

    peak: float | None = None
    day: str | None = None
    day_start: float | None = None
    locked: bool = False
    operator_paused: bool = False
    supervisor_paused: bool = False
    missing_stop: dict = field(default_factory=dict)  # pair -> consecutive polls without a stop
    down_since: float | None = None
    ledger_ms: int = 0  # Hyperliquid ledger read up to here; persisted so downtime transfers are not missed


@dataclass
class GlobalBook:
    peak: float | None = None
    blocked_coins: dict = field(default_factory=dict)  # pair -> bots it was blocked on


@dataclass(frozen=True)
class Action:
    kind: str  # alert, block_entries, resume_entries, block_coin, unblock_coin, deleverage,
    # exit_position, flatten, flatten_direct, stop, lock
    bot: str = ""
    pair: str = ""
    fraction: float = 0.0
    reason: str = ""


def update_book(book: Book, equity: float, transfers: float | None, day: str) -> Book:
    """Move the peak and the day's starting equity by transfers, so they never count as PnL.

    An unclassifiable transfer rebases both to the current equity: the drawdown
    history is lost, but a withdrawal can never trigger a flatten.
    """
    if transfers is None or book.peak is None:
        return replace(book, peak=equity, day=day, day_start=equity)
    peak = max(book.peak + transfers, equity)
    if book.day != day:
        return replace(book, peak=peak, day=day, day_start=equity)
    return replace(book, peak=peak, day_start=book.day_start + transfers)


def drawdown(book: Book, equity: float) -> float:
    return (book.peak - equity) / book.peak if book.peak else 0.0


def daily_loss(book: Book, equity: float) -> float:
    return (book.day_start - equity) / book.day_start if book.day_start else 0.0


def deleverage_largest(positions, excess: float) -> list[tuple[str, float]]:
    """(pair, fraction) cuts, largest notional first, until excess notional is gone."""
    cuts = []
    for p in sorted(positions, key=lambda p: p.notional, reverse=True):
        if excess <= 0:
            break
        cut = min(excess, p.notional)
        cuts.append((p.pair, cut / p.notional))
        excess -= cut
    return cuts


def bot_actions(view: BotView, book: Book, s: Settings, now: float, day: str, extra_pause=()):
    """Actions for one bot and its updated book. Spec section 6.5.

    extra_pause carries reasons from the portfolio checks, so a bot paused for a
    global reason resumes through the same path as one paused for its own.
    """
    name, lim = view.name, view.limits
    acts: list[Action] = []

    def act(kind, pair="", fraction=0.0, reason=""):
        acts.append(Action(kind, name, pair, fraction, reason))

    # Book transfers first: the ledger cursor advances every poll, even when no other rule runs.
    if view.equity is not None:
        if view.transfers is None:
            act("alert", reason=f"{name} unrecognized transfer; peak and day start rebased to current equity")
        book = update_book(book, view.equity, view.transfers, day)

    if book.locked:
        if view.reachable and view.state != "stopped":
            act("stop", reason="locked bot is running")
            act("alert", reason=f"{name} is locked but was running; stopped it again")
        return acts, book

    if not view.reachable:
        holding = bool(view.positions)
        down_since = book.down_since if book.down_since is not None else now
        book = replace(book, down_since=down_since)
        if holding and now - down_since >= s.unresponsive_s:
            act("flatten_direct", reason="bot unresponsive while holding positions")
            act("lock", reason="bot unresponsive while holding positions")
        else:
            act("alert", reason=f"{name} REST API not answering" + (" while holding positions" if holding else ""))
        return acts, book
    book = replace(book, down_since=None)

    drift = {k: (view.config.get(k), v) for k, v in lim.expected.items() if view.config.get(k) != v}
    if drift:
        act("stop", reason=f"config drift {drift}")
        act("lock", reason=f"config drift {drift}")
        return acts, book

    if view.equity is None or view.positions is None:
        act("alert", reason=f"{name} has no equity or position data this poll; not acting")
        return acts, book

    equity = view.equity

    if drawdown(book, equity) >= lim.drawdown_hard:
        act("flatten", reason=f"drawdown {drawdown(book, equity):.1%} at hard limit")
        act("lock", reason="hard drawdown")
        return acts, book

    pause = list(extra_pause)
    if daily_loss(book, equity) >= lim.daily_loss:
        pause.append(f"daily loss {daily_loss(book, equity):.1%}")
    if drawdown(book, equity) >= lim.drawdown_soft:
        pause.append(f"drawdown {drawdown(book, equity):.1%} at soft limit")
    if view.candle_age_s is not None and view.candle_age_s > s.stale_candles * view.timeframe_s:
        pause.append("stale candles")

    missing = {}
    if view.live:
        for p in view.positions:
            if not p.has_stop:
                missing[p.pair] = book.missing_stop.get(p.pair, 0) + 1
        for pair, polls in missing.items():
            if polls >= s.missing_stop_polls:
                act("exit_position", pair, reason="no stop on the exchange")
            else:
                pause.append(f"{pair} has no stop on the exchange")
        held = {p.pair for p in view.positions}
        orphans = held ^ set(view.trades)
        if orphans:
            pause.append(f"exchange and bot disagree on {sorted(orphans)}")
    book = replace(book, missing_stop=missing)

    total = sum(p.notional for p in view.positions)
    if total > equity * lim.max_leverage * s.leverage_tolerance:
        for pair, fraction in deleverage_largest(view.positions, total - equity * lim.max_leverage):
            act("deleverage", pair, fraction, reason="effective leverage above profile")
    per_position = equity * lim.max_leverage / max(lim.max_open_trades, 1)
    for p in view.positions:
        if p.notional > per_position * s.leverage_tolerance:
            act("deleverage", p.pair, 1 - per_position / p.notional, reason="position above profile")
        if lim.liquidation_buffer and p.liquidation:
            if abs(p.mark - p.liquidation) / p.mark < lim.liquidation_buffer:
                act("deleverage", p.pair, 0.5, reason="too close to liquidation")

    if pause and view.state == "running":
        act("block_entries", reason="; ".join(pause))
        book = replace(book, supervisor_paused=True)
    elif not pause and book.supervisor_paused and not book.operator_paused:
        if view.state == "paused":
            act("resume_entries", reason="limits back inside the profile")
        book = replace(book, supervisor_paused=False)

    if equity > lim.max_capital * s.capital_tolerance:
        act("alert", reason=f"{name} equity {equity:.2f} above max capital {lim.max_capital}")
    return acts, book


def global_actions(views: list[BotView], gbook: GlobalBook, s: Settings):
    """Actions across all bots, plus pause reasons per bot. Spec section 6.6."""
    acts: list[Action] = []
    pause: dict[str, list[str]] = {}
    known = [v for v in views if v.equity is not None and v.positions is not None]
    if len(known) < len(views):
        return [Action("alert", reason="portfolio checks skipped: a bot has no data")], gbook, pause
    equity = sum(v.equity for v in known)
    if equity <= 0:
        return acts, gbook, pause

    transfers = None if any(v.transfers is None for v in known) else sum(v.transfers for v in known)
    if gbook.peak is None or transfers is None:
        peak = equity
    else:
        peak = max(gbook.peak + transfers, equity)
    gbook = replace(gbook, peak=peak)
    if (peak - equity) / peak >= s.portfolio_drawdown_hard:
        for v in views:
            acts += [Action("flatten", v.name, reason="portfolio hard drawdown"), Action("lock", v.name, reason="portfolio hard drawdown")]
        return acts, gbook, pause

    held = [(v, p) for v in known for p in v.positions]
    total = sum(p.notional for _, p in held)
    if total > equity * s.notional_cap:
        for v in known:
            pause[v.name] = ["portfolio notional above cap"]
        if total > equity * s.notional_cap * s.notional_hard_factor:
            excess = total - equity * s.notional_cap
            for v, p in sorted(held, key=lambda vp: vp[1].notional, reverse=True):
                if excess <= 0:
                    break
                cut = min(excess, p.notional)
                acts.append(Action("deleverage", v.name, p.pair, cut / p.notional, "portfolio notional far above cap"))
                excess -= cut

    by_coin: dict[str, float] = {}
    for _, p in held:
        by_coin[p.pair] = by_coin.get(p.pair, 0.0) + p.notional
    blocked = dict(gbook.blocked_coins)
    for pair, notional in by_coin.items():
        if notional > equity * s.coin_cap and pair not in blocked:
            holders = {v.name for v, p in held if p.pair == pair}
            targets = [v.name for v in known if v.name not in holders]
            acts += [Action("block_coin", b, pair, reason=f"{pair} above coin cap") for b in targets]
            blocked[pair] = targets
    for pair in list(blocked):
        if by_coin.get(pair, 0.0) <= equity * s.coin_cap:
            acts += [Action("unblock_coin", b, pair, reason=f"{pair} back under coin cap") for b in blocked.pop(pair)]
    gbook = replace(gbook, blocked_coins=blocked)

    capital = sum(v.limits.max_capital for v in views)
    if equity > s.max_total_capital * s.capital_tolerance:
        acts.append(Action("alert", reason=f"total equity {equity:.2f} above max total capital {s.max_total_capital} (bots allow {capital})"))
    return acts, gbook, pause


def decide(views: list[BotView], books: dict, gbook: GlobalBook, s: Settings, now: float, day: str):
    """Everything to do this poll, with the updated books."""
    acts, gbook, pause = global_actions(views, gbook, s)
    books = dict(books)
    for v in views:
        bot_acts, books[v.name] = bot_actions(v, books.get(v.name, Book()), s, now, day, pause.get(v.name, ()))
        acts += bot_acts
    return merge(acts), books, gbook


SEVERITY = ["flatten_direct", "flatten", "stop", "exit_position", "deleverage", "block_coin", "unblock_coin", "block_entries", "resume_entries"]


def merge(actions: list[Action]) -> list[Action]:
    """One plan per bot: a flatten or stop makes smaller trading actions moot; no duplicates.

    Several rules can cut the same position; the largest cut wins.
    """
    flattened = {a.bot for a in actions if a.kind in ("flatten", "flatten_direct")}
    stopped = {a.bot for a in actions if a.kind == "stop"}
    exiting = {(a.bot, a.pair) for a in actions if a.kind == "exit_position"}
    cuts: dict[tuple, Action] = {}
    out, seen = [], set()
    for a in actions:
        if a.bot in flattened and a.kind in ("deleverage", "exit_position", "block_entries", "resume_entries", "block_coin", "stop"):
            continue
        if a.bot in stopped and a.kind in ("block_entries", "resume_entries"):
            continue
        if a.kind == "deleverage":
            if (a.bot, a.pair) not in exiting:
                prev = cuts.get((a.bot, a.pair))
                if prev is None or a.fraction > prev.fraction:
                    cuts[(a.bot, a.pair)] = a
            continue
        key = (a.kind, a.bot, a.pair)
        if a.kind != "alert" and key in seen:
            continue
        seen.add(key)
        out.append(a)
    out += cuts.values()
    order = {k: i for i, k in enumerate(SEVERITY)}
    return sorted(out, key=lambda a: order.get(a.kind, len(SEVERITY)))
```

Design notes for the reviewer:
- Transfers are booked before any early return, because `main.py` advances the ledger cursor every poll.
- Global rules (portfolio notional) pause bots through `extra_pause`, so every pause resumes through the same path and nothing flaps.
- Leverage rules act at the limit × `leverage_tolerance` and cut back to the limit, so ordinary price moves do not trigger a stream of tiny exits.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `81 passed` (43 from Plan 1, 38 rules).

- [ ] **Step 6: Commit**

```bash
git add supervisor/rules.py tests/test_rules.py pyproject.toml docker-compose.yml
git commit -m "Add supervisor decision rules"
```

---

### Task 2: Store

**Files:**
- Create: `supervisor/store.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: `Action`, `Book`, `GlobalBook` (Task 1).
- Produces: `Store(path)` with `load() -> (books: dict[str, Book], gbook: GlobalBook)`, `save(books, gbook)`, `log(action, result, ts=None)`, `actions_since(ts) -> list[tuple]` (rows `ts, bot, kind, pair, reason, result`).

- [ ] **Step 1: Write the failing tests**

`tests/test_store.py`:
```python
from rules import Action, Book, GlobalBook
from store import Store


def test_books_survive_a_restart(tmp_path):
    path = str(tmp_path / "s.sqlite")
    store = Store(path)
    books = {"b1": Book(peak=120.0, locked=True, missing_stop={"BTC/USDC:USDC": 1}, ledger_ms=42)}
    store.save(books, GlobalBook(peak=300.0, blocked_coins={"ETH/USDC:USDC": ["b2"]}))
    books_again, gbook = Store(path).load()
    assert books_again == books
    assert gbook == GlobalBook(peak=300.0, blocked_coins={"ETH/USDC:USDC": ["b2"]})


def test_empty_store_starts_fresh(tmp_path):
    assert Store(str(tmp_path / "s.sqlite")).load() == ({}, GlobalBook())


def test_actions_are_logged_with_result(tmp_path):
    store = Store(str(tmp_path / "s.sqlite"))
    store.log(Action("flatten", "b1", reason="hard drawdown"), "ok", ts=100.0)
    store.log(Action("alert", reason="old"), "sent", ts=50.0)
    assert store.actions_since(60.0) == [(100.0, "b1", "flatten", "", "hard drawdown", "ok")]
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_store.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'store'`.

- [ ] **Step 3: Write `supervisor/store.py`**

```python
"""Supervisor memory: the books between polls, and an audit log of every action."""

import json
import sqlite3
import time
from dataclasses import asdict

from rules import Action, Book, GlobalBook


GLOBAL = "__global__"


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute("create table if not exists books (name text primary key, data text not null)")
            self.db.execute(
                "create table if not exists actions "
                "(ts real, bot text, kind text, pair text, fraction real, reason text, result text)"
            )

    def load(self) -> tuple[dict, GlobalBook]:
        books, gbook = {}, GlobalBook()
        for name, data in self.db.execute("select name, data from books"):
            if name == GLOBAL:
                gbook = GlobalBook(**json.loads(data))
            else:
                books[name] = Book(**json.loads(data))
        return books, gbook

    def save(self, books: dict, gbook: GlobalBook) -> None:
        with self.db:
            for name, book in [*books.items(), (GLOBAL, gbook)]:
                self.db.execute("insert or replace into books values (?, ?)", (name, json.dumps(asdict(book))))

    def log(self, action: Action, result: str, ts: float | None = None) -> None:
        with self.db:
            self.db.execute(
                "insert into actions values (?, ?, ?, ?, ?, ?, ?)",
                (ts or time.time(), action.bot, action.kind, action.pair, action.fraction, action.reason, result),
            )

    def actions_since(self, ts: float) -> list[tuple]:
        return self.db.execute(
            "select ts, bot, kind, pair, reason, result from actions where ts >= ? order by ts", (ts,)
        ).fetchall()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `84 passed`.

- [ ] **Step 5: Commit**

```bash
git add supervisor/store.py tests/test_store.py
git commit -m "Add supervisor store and audit log"
```

---

### Task 3: Freqtrade API adapter

**Files:**
- Create: `supervisor/freqtrade_api.py`
- Test: `tests/test_freqtrade_api.py`

**Interfaces:**
- Consumes: `Position` (Task 1).
- Produces: exceptions `BotUnreachable`, `ActionFailed`; `checked(result)`; `paper_position(trade) -> Position`; `CONFIG_KEYS`; `BotApi(url, username, password, client=None)` with `read(now=None) -> dict` (keys `state`, `config`, `timeframe_s`, `trades` as `{pair: (trade_id, amount)}`, `paper_equity`, `paper_positions`, `candle_age_s`) and actions `block_entries()`, `resume_entries()`, `stop()`, `block_coin(pair)`, `unblock_coin(pair)`, `exit(trade_id, amount=None)`.

- [ ] **Step 1: Write the failing tests**

`tests/test_freqtrade_api.py`:
```python
import pytest
import requests

from freqtrade_api import ActionFailed, BotApi, BotUnreachable, checked


class FakeClient:
    def __init__(self, **responses):
        self.responses = responses
        self.calls = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            value = self.responses.get(name)
            if isinstance(value, Exception):
                raise value
            return value

        return call


CONFIG = {
    "state": "running",
    "dry_run": True,
    "strategy": "TrendV1",
    "exchange": "hyperliquid",
    "trading_mode": "futures",
    "margin_mode": "isolated",
    "max_open_trades": 3.0,
    "available_capital": 100.0,
    "stoploss_on_exchange": True,
    "timeframe": "1h",
    "timeframe_ms": 3_600_000,
}
TRADE = {"trade_id": 7, "pair": "BTC/USDC:USDC", "amount": 0.001, "current_rate": 80_000.0, "liquidation_price": 30_000.0}


def api(**overrides):
    responses = dict(
        show_config=CONFIG,
        status=[TRADE],
        profit={"profit_all_coin": -2.5},
        whitelist={"whitelist": ["BTC/USDC:USDC"]},
        pair_candles={"data_stop_ts": 1_000_000 * 1000},
    )
    responses.update(overrides)
    client = FakeClient(**responses)
    return BotApi("http://x", "u", "p", client=client), client


@pytest.mark.parametrize(
    "result, error",
    [(None, BotUnreachable), ({"detail": "Unauthorized"}, ActionFailed), ({"error": "invalid argument"}, ActionFailed),
     ({"blacklist": [], "errors": {"X": {"error_msg": "not in blacklist"}}}, ActionFailed)],
)
def test_checked_turns_refusals_into_errors(result, error):
    with pytest.raises(error):
        checked(result)


def test_checked_passes_good_results():
    assert checked({"blacklist": ["X"], "errors": {}}) == {"blacklist": ["X"], "errors": {}}


def test_timeouts_count_as_unreachable():
    bot, _ = api(show_config=requests.ReadTimeout("slow"))
    with pytest.raises(BotUnreachable):
        bot.read()


def test_read_maps_bot_state():
    bot, _ = api()
    seen = bot.read(now=1_000_000 + 3600 + 600)
    assert seen["state"] == "running"
    assert seen["config"]["max_open_trades"] == 3.0
    assert seen["trades"] == {"BTC/USDC:USDC": (7, 0.001)}
    assert seen["paper_equity"] == pytest.approx(97.5)
    assert seen["paper_positions"][0].notional == pytest.approx(80.0)
    assert seen["candle_age_s"] == pytest.approx(600)


def test_unblock_coin_sends_pair_as_a_query_tuple():
    bot, client = api(_delete={"blacklist": [], "errors": {}})
    bot.unblock_coin("ETH/USDC:USDC")
    assert client.calls[-1] == ("_delete", ("blacklist",), {"params": [("pairs_to_delete", "ETH/USDC:USDC")]})


def test_partial_exit_passes_amount():
    bot, client = api(forceexit={"result": "Created exit order for trade 7."})
    bot.exit(7, amount=0.0005)
    assert client.calls[-1] == ("forceexit", (7,), {"amount": 0.0005})
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_freqtrade_api.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'freqtrade_api'`.

- [ ] **Step 3: Write `supervisor/freqtrade_api.py`**

```python
"""Reads a bot through Freqtrade's REST API and carries out supervisor actions on it.

The client returns None when the bot cannot be reached, raises on timeouts, and
reports refusals inside the JSON ("detail", "error", or a non empty "errors").
All of that becomes BotUnreachable or ActionFailed here.
"""

import time

import requests
from freqtrade_client import FtRestClient

from rules import Position


CONFIG_KEYS = [
    "dry_run",
    "strategy",
    "exchange",
    "trading_mode",
    "margin_mode",
    "max_open_trades",
    "available_capital",
    "stoploss_on_exchange",
]


class BotUnreachable(Exception):
    pass


class ActionFailed(Exception):
    pass


def checked(result):
    if result is None:
        raise BotUnreachable("no response")
    if isinstance(result, dict) and (result.get("detail") or result.get("error") or result.get("errors")):
        raise ActionFailed(str(result))
    return result


def paper_position(trade: dict) -> Position:
    """A dry run trade as a position. Paper stops live in the bot, so they always exist."""
    return Position(
        pair=trade["pair"],
        notional=trade["amount"] * trade["current_rate"],
        mark=trade["current_rate"],
        liquidation=trade.get("liquidation_price"),
        has_stop=True,
    )


class BotApi:
    def __init__(self, url: str, username: str, password: str, client=None):
        self.client = client or FtRestClient(url, username, password, timeout=10)

    def call(self, name: str, *args, **kwargs):
        try:
            return checked(getattr(self.client, name)(*args, **kwargs))
        except requests.RequestException as e:
            raise BotUnreachable(str(e)) from e

    def read(self, now: float | None = None) -> dict:
        now = now or time.time()
        cfg = self.call("show_config")
        trades = self.call("status")
        profit = self.call("profit")
        whitelist = self.call("whitelist")["whitelist"]
        timeframe_s = cfg["timeframe_ms"] // 1000
        candle_age_s = None
        if whitelist:
            candles = self.call("pair_candles", whitelist[0], cfg["timeframe"], limit=1)
            if candles.get("data_stop_ts"):
                candle_age_s = now - candles["data_stop_ts"] / 1000 - timeframe_s
        return {
            "state": cfg["state"],
            "config": {key: cfg.get(key) for key in CONFIG_KEYS},
            "timeframe_s": timeframe_s,
            "trades": {t["pair"]: (t["trade_id"], t["amount"]) for t in trades},
            "paper_equity": cfg["available_capital"] + profit["profit_all_coin"],
            "paper_positions": tuple(paper_position(t) for t in trades),
            "candle_age_s": candle_age_s,
        }

    def block_entries(self):
        return self.call("stopbuy")

    def resume_entries(self):
        return self.call("start")

    def stop(self):
        return self.call("stop")

    def block_coin(self, pair: str):
        return self.call("blacklist", pair)

    def unblock_coin(self, pair: str):
        # A list of tuples: the client's urlencode would stringify a list value.
        return self.call("_delete", "blacklist", params=[("pairs_to_delete", pair)])

    def exit(self, trade_id: int, amount: float | None = None):
        return self.call("forceexit", trade_id, amount=amount)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `93 passed`.

- [ ] **Step 5: Commit**

```bash
git add supervisor/freqtrade_api.py tests/test_freqtrade_api.py
git commit -m "Add Freqtrade REST adapter for the supervisor"
```

---

### Task 4: Hyperliquid adapter

**Files:**
- Create: `supervisor/hyperliquid.py`
- Test: `tests/test_hyperliquid.py`

**Interfaces:**
- Consumes: `Position` (Task 1).
- Produces: `info(body, testnet=False)`, `pair_of(coin)`, `equity(state)`, `parse_positions(state, orders) -> tuple[Position, ...]`, `net_transfers(updates, address) -> float | None`, `read_wallet(address, since_ms, testnet=False) -> (equity, positions, transfers, newest_ms)`, `check_standard_account(address, testnet=False)` raising `NotStandardAccount`, and `Flattener(wallet_address, agent_key, testnet=False, exchange=None)` with `reduce(pair=None, fraction=1.0)`.

- [ ] **Step 1: Write the failing tests**

`tests/test_hyperliquid.py` (fixture shapes copied from real mainnet responses):
```python
import pytest

from hyperliquid import Flattener, net_transfers, parse_positions


ME = "0x00000000000000000000000000000000000000aa"
OTHER = "0x00000000000000000000000000000000000000bb"

# Shapes copied from real mainnet responses on 2026-10-01.
STATE = {
    "marginSummary": {"accountValue": "324477.272059"},
    "assetPositions": [
        {"type": "oneWay", "position": {"coin": "BTC", "szi": "-2.0", "positionValue": "160000.0",
                                        "liquidationPx": "85095.23", "leverage": {"type": "isolated", "value": 2}}},
        {"type": "oneWay", "position": {"coin": "ETH", "szi": "10.0", "positionValue": "30000.0",
                                        "liquidationPx": None, "leverage": {"type": "isolated", "value": 1}}},
        {"type": "oneWay", "position": {"coin": "SOL", "szi": "0.0", "positionValue": "0.0", "liquidationPx": None}},
    ],
}
STOP_FOR_SHORT_BTC = {"coin": "BTC", "side": "B", "isTrigger": True, "reduceOnly": True, "orderType": "Stop Market",
                      "triggerPx": "84560.0", "sz": "0.0", "isPositionTpsl": True}
TAKE_PROFIT_FOR_LONG_ETH = {"coin": "ETH", "side": "A", "isTrigger": True, "reduceOnly": True,
                            "orderType": "Take Profit Market", "triggerPx": "4000.0", "sz": "0.0"}


def test_positions_parse_notional_mark_liquidation_and_stops():
    btc, eth = parse_positions(STATE, [STOP_FOR_SHORT_BTC, TAKE_PROFIT_FOR_LONG_ETH])
    assert (btc.pair, btc.notional, btc.mark, btc.liquidation, btc.has_stop) == ("BTC/USDC:USDC", 160000.0, 80000.0, 85095.23, True)
    assert (eth.liquidation, eth.has_stop) == (None, False)  # a take profit is not a stop


def test_stop_on_the_wrong_side_does_not_count():
    wrong_side = {**STOP_FOR_SHORT_BTC, "side": "A"}
    btc, _ = parse_positions(STATE, [wrong_side])
    assert not btc.has_stop


def update(**delta):
    return {"time": 1, "hash": "0x", "delta": delta}


def test_transfers_cover_known_types():
    updates = [
        update(type="deposit", usdc="100.0"),
        update(type="withdraw", usdc="30.0", nonce=1, fee="1.0"),
        update(type="accountClassTransfer", usdc="5.0", toPerp=False),
        update(type="send", user=OTHER, destination=ME, sourceDex="spot", destinationDex="", token="USDC", amount="20", usdcValue="20"),
        update(type="send", user=ME, destination=OTHER, sourceDex="spot", destinationDex="", token="USDC", amount="7", usdcValue="7"),
        update(type="internalTransfer", usdc="10.0", user=ME, destination=OTHER, fee="0.0"),
        update(type="spotTransfer", token="X", amount="1", usdcValue="0", user=ME, destination=OTHER),
    ]
    assert net_transfers(updates, ME) == pytest.approx(100 - 31 - 5 + 20 - 10)


def test_unknown_transfer_type_is_unclassified():
    assert net_transfers([update(type="somethingNew", usdc="1.0")], ME) is None


def test_malformed_transfer_is_unclassified():
    assert net_transfers([update(type="deposit")], ME) is None


class FakeExchange:
    def __init__(self, positions, orders=()):
        self.positions, self.orders, self.calls = positions, list(orders), []

    def load_markets(self):
        pass

    def fetch_open_orders(self):
        return self.orders

    def cancel_order(self, order_id, symbol):
        self.calls.append(("cancel", order_id, symbol))

    def fetch_positions(self):
        return self.positions

    def amount_to_precision(self, symbol, amount):
        return f"{amount:.5f}"

    def create_order(self, symbol, kind, side, amount, price, params):
        self.calls.append(("order", symbol, kind, side, amount, price, params))
        return {"id": "1"}


POSITIONS = [
    {"symbol": "BTC/USDC:USDC", "side": "short", "contracts": 0.002, "notional": -160.0},
    {"symbol": "ETH/USDC:USDC", "side": "long", "contracts": 0.05, "notional": 150.0},
]


def test_flatten_cancels_orders_and_closes_every_position_reduce_only():
    ex = FakeExchange(POSITIONS, [{"id": "9", "symbol": "BTC/USDC:USDC"}])
    Flattener("w", "k", exchange=ex).reduce()
    assert ex.calls[0] == ("cancel", "9", "BTC/USDC:USDC")
    orders = [c for c in ex.calls if c[0] == "order"]
    assert [(o[1], o[3], o[4]) for o in orders] == [("BTC/USDC:USDC", "buy", 0.002), ("ETH/USDC:USDC", "sell", 0.05)]
    assert all(o[6] == {"reduceOnly": True} for o in orders)


def test_partial_reduce_on_one_pair_only():
    ex = FakeExchange(POSITIONS)
    Flattener("w", "k", exchange=ex).reduce("ETH/USDC:USDC", 0.5)
    assert [c[1:5] for c in ex.calls] == [("ETH/USDC:USDC", "market", "sell", 0.025)]


def test_every_order_the_flattener_can_send_is_reduce_only():
    ex = FakeExchange(POSITIONS)
    f = Flattener("w", "k", exchange=ex)
    f.reduce()
    f.reduce("BTC/USDC:USDC", 0.3)
    assert ex.calls and all(c[6] == {"reduceOnly": True} for c in ex.calls if c[0] == "order")
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_hyperliquid.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'hyperliquid'`.

- [ ] **Step 3: Write `supervisor/hyperliquid.py`**

```python
"""Hyperliquid: wallet reads from the public info API, and the supervisor's direct flatten.

The flatten uses the supervisor's own API wallet for the trading wallet. Every
order it sends goes through Flattener._reduce, which always sets reduceOnly, so
it can shrink or close a position but never open or grow one.
"""

import ccxt
import requests

from rules import Position


URLS = {False: "https://api.hyperliquid.xyz", True: "https://api.hyperliquid-testnet.xyz"}
# Ledger update types that move USDC in or out of the perp account (non unified accounts).
SPOT_ONLY = {"spotTransfer", "spotGenesis", "borrowLend"}


class NotStandardAccount(Exception):
    pass


def info(body: dict, testnet: bool = False):
    response = requests.post(URLS[testnet] + "/info", json=body, timeout=10)
    response.raise_for_status()
    return response.json()


def pair_of(coin: str) -> str:
    return f"{coin}/USDC:USDC"


def equity(state: dict) -> float:
    return float(state["marginSummary"]["accountValue"])


def parse_positions(state: dict, orders: list) -> tuple[Position, ...]:
    """Positions with whether a reduce only stop order would close them."""
    stops = {
        (o["coin"], o["side"])
        for o in orders
        if o.get("isTrigger") and o.get("reduceOnly") and o.get("orderType", "").startswith("Stop")
    }
    positions = []
    for asset in state["assetPositions"]:
        p = asset["position"]
        size = float(p["szi"])
        if size == 0:
            continue
        notional = float(p["positionValue"])
        closing_side = "A" if size > 0 else "B"  # A sells, B buys
        liquidation = float(p["liquidationPx"]) if p.get("liquidationPx") else None
        positions.append(
            Position(pair_of(p["coin"]), notional, notional / abs(size), liquidation, (p["coin"], closing_side) in stops)
        )
    return tuple(positions)


def net_transfers(updates: list, address: str) -> float | None:
    """Net USDC moved into the perp account, or None if any update cannot be classified."""
    me = address.lower()
    total = 0.0
    try:
        for update in updates:
            d = update["delta"]
            kind = d["type"]
            if kind == "deposit":
                total += float(d["usdc"])
            elif kind == "withdraw":
                total -= float(d["usdc"]) + float(d.get("fee", 0))
            elif kind == "accountClassTransfer":
                total += float(d["usdc"]) if d["toPerp"] else -float(d["usdc"])
            elif kind in ("subAccountTransfer", "internalTransfer"):
                if d["destination"].lower() == me:
                    total += float(d["usdc"])
                if d["user"].lower() == me:
                    total -= float(d["usdc"]) + float(d.get("fee", 0))
            elif kind == "send":
                if d["destination"].lower() == me and d.get("destinationDex", "") == "":
                    total += float(d["usdcValue"])
                if d["user"].lower() == me and d.get("sourceDex", "") == "":
                    total -= float(d["usdcValue"])
            elif kind == "vaultDeposit":
                total -= float(d["usdc"])
            elif kind == "vaultWithdraw":
                total += float(d["netWithdrawnUsd"])
            elif kind == "vaultDistribution":
                total += float(d["usdc"])
            elif kind not in SPOT_ONLY:
                return None
    except (KeyError, TypeError, ValueError):
        return None
    return total


def read_wallet(address: str, since_ms: int, testnet: bool = False):
    """(equity, positions, net transfers since since_ms, newest ledger time seen)."""
    state = info({"type": "clearinghouseState", "user": address}, testnet)
    orders = info({"type": "frontendOpenOrders", "user": address}, testnet) if state["assetPositions"] else []
    updates = info({"type": "userNonFundingLedgerUpdates", "user": address, "startTime": since_ms}, testnet)
    newest = max([since_ms, *(u["time"] + 1 for u in updates)])
    return equity(state), parse_positions(state, orders), net_transfers(updates, address), newest


def check_standard_account(address: str, testnet: bool = False) -> None:
    """Unified accounts keep collateral on the spot side, so perp equity would be wrong."""
    mode = info({"type": "userAbstraction", "user": address}, testnet)
    if mode != "default":
        raise NotStandardAccount(f"{address} account mode is {mode!r}, expected 'default'")


class Flattener:
    def __init__(self, wallet_address: str, agent_key: str, testnet: bool = False, exchange=None):
        self.ex = exchange or ccxt.hyperliquid({"walletAddress": wallet_address, "privateKey": agent_key})
        if testnet and exchange is None:
            self.ex.set_sandbox_mode(True)

    def _reduce(self, symbol: str, side: str, amount: float, price: float):
        return self.ex.create_order(symbol, "market", side, amount, price, {"reduceOnly": True})

    def reduce(self, pair: str | None = None, fraction: float = 1.0) -> list:
        """Cancel the open orders and cut positions (all, or one pair) by fraction."""
        self.ex.load_markets()
        for order in self.ex.fetch_open_orders():
            if pair is None or order["symbol"] == pair:
                self.ex.cancel_order(order["id"], order["symbol"])
        results = []
        for p in self.ex.fetch_positions():
            if not p["contracts"] or (pair is not None and p["symbol"] != pair):
                continue
            amount = float(self.ex.amount_to_precision(p["symbol"], p["contracts"] * fraction))
            if amount <= 0:
                continue
            side = "sell" if p["side"] == "long" else "buy"
            results.append(self._reduce(p["symbol"], side, amount, abs(p["notional"]) / p["contracts"]))
        return results
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `101 passed`.

- [ ] **Step 5: Smoke the reads on live public accounts**

Reads need no key. The first address is a large public trader with stops on some positions; the second is Hyperliquid's HLP vault.

Run:
```bash
docker compose run --rm --entrypoint python ft -c "
import time
from hyperliquid import read_wallet, check_standard_account, NotStandardAccount
eq, pos, tr, newest = read_wallet('0xccf3fff396a14d55d93366f870c007425e9f2a75', int((time.time() - 30 * 86400) * 1000))
print('equity', round(eq), 'positions', [(p.pair, p.has_stop) for p in pos][:3], 'transfers known', tr is not None)
for a in ['0xccf3fff396a14d55d93366f870c007425e9f2a75', '0xdfc24b077bc1425ad1dea75bcb6f8158e10df303']:
    try:
        check_standard_account(a); print(a[:8], 'standard')
    except NotStandardAccount as e:
        print(a[:8], 'refused')
"
```
Expected: a positive equity, a list of `(pair, has_stop)` tuples ending in `/USDC:USDC`, `transfers known True`, then `0xccf3ff refused` (a unified account) and `0xdfc24b standard`. Those two accounts are third parties and may change; if the first one is flat or no longer unified, the shapes printed still prove the parser. Unknown ledger types would print `transfers known False`: then add the new type to `net_transfers` with a test before going on.

- [ ] **Step 6: Commit**

```bash
git add supervisor/hyperliquid.py tests/test_hyperliquid.py
git commit -m "Add Hyperliquid reads and reduce only flattener"
```

---

### Task 5: Operator chat over Telegram

**Files:**
- Create: `supervisor/chat.py` (not `telegram.py`: that name would shadow `python-telegram-bot`)
- Test: `tests/test_chat.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `COMMANDS`, `CONFIRM`, `parse(text, user_id, operator_id, bots) -> ("run", command, bot) | ("reply", text) | None`, and `Telegram(token, chat_id)` with `send(text)` and `messages() -> list[(user_id, text)]`.

- [ ] **Step 1: Write the failing tests**

`tests/test_chat.py`:
```python
import pytest

from chat import parse


BOTS = ["paper_balanced", "live_conservative"]
OP = 111


def test_strangers_are_ignored():
    assert parse("/killall confirm", 222, OP, BOTS) is None


def test_plain_text_is_ignored():
    assert parse("hello", OP, OP, BOTS) is None


def test_status_runs_without_a_bot():
    assert parse("/status", OP, OP, BOTS) == ("run", "status", "")


def test_group_mention_suffix_is_accepted():
    assert parse("/pause@traderito_bot paper_balanced", OP, OP, BOTS) == ("run", "pause", "paper_balanced")


@pytest.mark.parametrize("text", ["/pause", "/pause nope"])
def test_bot_commands_need_a_known_bot(text):
    assert parse(text, OP, OP, BOTS)[0] == "reply"


@pytest.mark.parametrize("text", ["/flatten paper_balanced", "/killall", "/unlock live_conservative", "/killall now"])
def test_dangerous_commands_need_confirm(text):
    kind, message = parse(text, OP, OP, BOTS)
    assert kind == "reply" and "confirm" in message


@pytest.mark.parametrize(
    "text, expected",
    [("/flatten paper_balanced confirm", ("run", "flatten", "paper_balanced")), ("/killall confirm", ("run", "killall", ""))],
)
def test_confirmed_commands_run(text, expected):
    assert parse(text, OP, OP, BOTS) == expected


def test_unknown_command_lists_commands():
    kind, message = parse("/moon", OP, OP, BOTS)
    assert kind == "reply" and "/killall" in message
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_chat.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'chat'`.

- [ ] **Step 3: Write `supervisor/chat.py`**

```python
"""Supervisor chat over Telegram: alerts out, operator commands in. Only the operator's user id is obeyed."""

import requests


COMMANDS = {"status": False, "pause": True, "resume": True, "flatten": True, "killall": False, "unlock": True, "rebase": True}
CONFIRM = {"flatten", "killall", "unlock"}


def parse(text: str, user_id: int, operator_id: int, bots: list[str]):
    """('run', command, bot) to carry out, ('reply', text) to answer, or None to ignore."""
    if user_id != operator_id or not text.startswith("/"):
        return None
    words = text.split()
    name = words[0][1:].split("@")[0]
    if name not in COMMANDS:
        return ("reply", "Commands: " + ", ".join("/" + c for c in COMMANDS))
    args = words[1:]
    bot = ""
    if COMMANDS[name]:
        if not args or args[0] not in bots:
            return ("reply", f"/{name} needs a bot: {', '.join(bots)}")
        bot = args.pop(0)
    if name in CONFIRM and args != ["confirm"]:
        return ("reply", f"Send '/{name}{' ' + bot if bot else ''} confirm' to go ahead.")
    return ("run", name, bot)


class Telegram:
    def __init__(self, token: str, chat_id: str):
        self.url = f"https://api.telegram.org/bot{token}"
        self.chat_id = chat_id
        self.offset = 0

    def send(self, text: str) -> None:
        requests.post(self.url + "/sendMessage", json={"chat_id": self.chat_id, "text": text[:4000]}, timeout=10)

    def messages(self) -> list[tuple[int, str]]:
        """(user id, text) of messages since the last call."""
        updates = requests.get(self.url + "/getUpdates", params={"offset": self.offset}, timeout=10).json()
        out = []
        for u in updates.get("result", []):
            self.offset = u["update_id"] + 1
            message = u.get("message") or {}
            if "text" in message and "from" in message:
                out.append((message["from"]["id"], message["text"]))
        return out
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `114 passed`.

- [ ] **Step 5: Commit**

```bash
git add supervisor/chat.py tests/test_chat.py
git commit -m "Add supervisor Telegram commands"
```

---

### Task 6: Main loop and the Compose service

**Files:**
- Create: `supervisor/main.py`
- Create: `config/supervisor.json`
- Create: `config/supervisor.env.example`
- Test: `tests/test_main.py`, `tests/test_supervisor_config.py`
- Modify: `docker-compose.yml` (add the `supervisor` service)

**Interfaces:**
- Consumes: everything from Tasks 1 to 5; bot configs (Plan 1 Task 2) and `secrets/<bot>.json` with an `api_server` block (Plan 1 Task 8).
- Produces: `python -u supervisor/main.py config/supervisor.json`, the `supervisor` Compose service, and the helpers `Bot`, `load_bot`, `observe`, `execute`, `direct`, `command`, `status_text`, `Notifier`, `operator_actions`, `poll`, `daily_summary`, `main`.

- [ ] **Step 1: Write the failing tests**

`tests/test_main.py`:
```python
import pytest

from freqtrade_api import BotUnreachable
from main import Bot, Notifier, command, execute
from rules import Action, Book, BotLimits


LIMITS = BotLimits(1.5, 3, 0.05, 0.1, 0.15, 0.3, 200, {})
TRADES = {"b1": {"BTC/USDC:USDC": (7, 0.002), "ETH/USDC:USDC": (8, 0.05)}}


class FakeApi:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def __getattr__(self, name):
        def call(*args):
            if self.fail:
                raise self.fail
            self.calls.append((name, *args))

        return call


class FakeFlattener:
    def __init__(self):
        self.calls = []

    def reduce(self, pair=None, fraction=1.0):
        self.calls.append((pair, fraction))


def bots(live=True, fail=None):
    return {"b1": Bot("b1", live, LIMITS, FakeApi(fail), "0xw", FakeFlattener() if live else None)}


def test_deleverage_exits_that_fraction_of_the_trade():
    b = bots()
    assert execute(Action("deleverage", "b1", "BTC/USDC:USDC", 0.25), b, {}, TRADES) == "ok"
    assert b["b1"].api.calls == [("exit", 7, 0.0005)]


def test_flatten_exits_every_trade_then_stops():
    b = bots()
    execute(Action("flatten", "b1"), b, {}, TRADES)
    assert b["b1"].api.calls == [("exit", 7), ("exit", 8), ("stop",)]


def test_flatten_falls_back_to_the_direct_path_when_the_bot_fails():
    b = bots(fail=BotUnreachable("down"))
    result = execute(Action("flatten", "b1"), b, {}, TRADES)
    assert "done directly" in result and b["b1"].flattener.calls == [(None, 1.0)]


def test_exit_position_falls_back_to_closing_that_pair_directly():
    b = bots(fail=BotUnreachable("down"))
    execute(Action("exit_position", "b1", "ETH/USDC:USDC"), b, {}, TRADES)
    assert b["b1"].flattener.calls == [("ETH/USDC:USDC", 1.0)]


def test_failed_deleverage_is_reported_not_forced():
    b = bots(fail=BotUnreachable("down"))
    assert execute(Action("deleverage", "b1", "BTC/USDC:USDC", 0.5), b, {}, TRADES).startswith("failed")
    assert b["b1"].flattener.calls == []


def test_paper_bots_have_no_direct_path():
    assert "no direct path" in execute(Action("flatten_direct", "b1"), bots(live=False), {}, TRADES)


def test_lock_sets_the_book():
    books = {}
    execute(Action("lock", "b1"), bots(), books, TRADES)
    assert books["b1"].locked


def test_operator_pause_and_resume():
    books = {"b1": Book()}
    acts, _ = command("pause", "b1", bots(), books, {})
    assert [a.kind for a in acts] == ["block_entries"] and books["b1"].operator_paused
    acts, _ = command("resume", "b1", bots(), books, {})
    assert [a.kind for a in acts] == ["resume_entries"] and not books["b1"].operator_paused


def test_resume_does_not_override_supervisor_limits():
    books = {"b1": Book(operator_paused=True, supervisor_paused=True)}
    acts, reply = command("resume", "b1", bots(), books, {})
    assert acts == [] and "still blocked" in reply


def test_unlock_clears_lock_and_resets_peak():
    books = {"b1": Book(peak=200.0, locked=True)}
    command("unlock", "b1", bots(), books, {})
    assert not books["b1"].locked and books["b1"].peak is None


def test_killall_flattens_and_locks_every_bot():
    acts, _ = command("killall", "", bots(), {}, {})
    assert [a.kind for a in acts] == ["flatten", "lock"]


def test_repeated_alerts_are_held_back():
    sent = []
    n = Notifier(None)
    n.send = sent.append
    alert = Action("alert", "b1", reason="REST API not answering")
    n.action(alert, "noted", now=0.0)
    n.action(alert, "noted", now=60.0)
    n.action(alert, "noted", now=1801.0)
    n.action(Action("flatten", "b1"), "ok", now=61.0)
    assert len(sent) == 3


class RefusesPartialApi(FakeApi):
    def __getattr__(self, name):
        def call(*args):
            if name == "exit" and len(args) == 2:
                from freqtrade_api import ActionFailed
                raise ActionFailed("{'error': 'Remaining amount of 6.66 would be too small.'}")
            self.calls.append((name, *args))

        return call


def test_cut_refused_as_too_small_closes_the_whole_trade():
    b = {"b1": Bot("b1", True, LIMITS, RefusesPartialApi(), "0xw", FakeFlattener())}
    result = execute(Action("deleverage", "b1", "BTC/USDC:USDC", 0.25), b, {}, TRADES)
    assert b["b1"].api.calls == [("exit", 7)] and "closed the whole trade" in result


def test_repeated_failures_are_held_back():
    sent = []
    n = Notifier(None)
    n.send = sent.append
    cut = Action("deleverage", "b1", "BTC/USDC:USDC", 0.5, "position above profile")
    n.action(cut, "failed: refused", now=0.0)
    n.action(cut, "failed: refused", now=15.0)
    n.action(cut, "ok", now=30.0)
    assert len(sent) == 2


class DownTelegram:
    def messages(self):
        import requests
        raise requests.ConnectionError("telegram unreachable")


def test_telegram_outage_never_blocks_supervision():
    from main import operator_actions
    sent = []
    n = Notifier(None)
    n.send = sent.append
    assert operator_actions(DownTelegram(), 111, bots(), {}, {}, n) == []
    assert "telegram" in sent[0].lower()


def test_operator_actions_runs_confirmed_commands_and_replies():
    from main import operator_actions

    class Chat:
        def messages(self):
            return [(111, "/flatten b1 confirm"), (999, "/killall confirm"), (111, "/pause")]

    sent = []
    n = Notifier(None)
    n.send = sent.append
    acts = operator_actions(Chat(), 111, bots(), {}, {}, n)
    assert [(a.kind, a.bot) for a in acts] == [("flatten", "b1")]
    assert len(sent) == 2  # the flatten reply and the usage reply for /pause; the stranger gets nothing


def test_exchange_outage_makes_live_equity_unknown(monkeypatch):
    import requests

    import main

    def rate_limited(*args, **kwargs):
        raise requests.HTTPError("429 Too Many Requests")

    class DownApi:
        def read(self, now):
            raise BotUnreachable("down")

    monkeypatch.setattr(main, "read_wallet", rate_limited)
    bot = Bot("b1", True, LIMITS, DownApi(), "0xw", FakeFlattener())
    view, ledger_ms = main.observe(bot, Book(ledger_ms=5), now=100.0, testnet=False)
    assert (view.equity, view.positions, view.reachable) == (None, None, False)
    assert ledger_ms == 5  # the cursor does not move past transfers it never read
```

`tests/test_supervisor_config.py`:
```python
import json
from pathlib import Path

from rules import Settings


ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config" / "supervisor.json").read_text())


def test_every_bot_is_supervised():
    bots = {p.stem for p in (ROOT / "config" / "bots").glob("*.json")}
    assert set(CONFIG["bots"]) == bots


def test_entries_point_at_their_bot_files_and_services():
    for name, spec in CONFIG["bots"].items():
        assert spec["config"] == f"config/bots/{name}.json"
        assert spec["secrets"] == f"secrets/{name}.json"
        assert spec["url"] == f"http://{name}:8080"


def test_settings_are_known_and_sane():
    s = Settings(**CONFIG["settings"])
    assert 0 < s.portfolio_drawdown_hard <= 0.25
    assert s.notional_cap <= 2 and s.coin_cap < 1
    assert CONFIG["poll_seconds"] <= 30
```

- [ ] **Step 2: Run them to verify they fail**

Run: `docker compose run --rm --entrypoint python ft -m pytest tests/test_main.py tests/test_supervisor_config.py -q`
Expected: collection errors, `ModuleNotFoundError: No module named 'main'` and `FileNotFoundError` for `config/supervisor.json`.

- [ ] **Step 3: Write `supervisor/main.py`**

```python
"""Supervisor loop: observe every bot, decide, act, remember. Spec section 6.

Usage: python supervisor/main.py config/supervisor.json

Environment (.env): SUPERVISOR_TELEGRAM_TOKEN, SUPERVISOR_CHAT_ID, SUPERVISOR_OPERATOR_ID,
SUPERVISOR_HEARTBEAT_URL, and SUPERVISOR_KEY_<BOT NAME IN CAPITALS> holding the supervisor's
own API wallet key for each live bot. Without a Telegram token, messages go to stdout.
"""

import json
import os
import sys
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import requests
from freqtrade.configuration import Configuration

from freqtrade_api import ActionFailed, BotApi, BotUnreachable
from hyperliquid import Flattener, NotStandardAccount, check_standard_account, read_wallet
from rules import Action, Book, BotLimits, BotView, Settings, decide, drawdown
from store import Store
from chat import Telegram, parse


ALERT_COOLDOWN_S = 1800
HEARTBEAT_EVERY_S = 60


@dataclass
class Bot:
    name: str
    live: bool
    limits: BotLimits
    api: BotApi
    wallet: str | None = None
    flattener: Flattener | None = None
    usable: bool = True  # False when a live wallet is not a standard account


def utc_day(ts: float) -> str:
    return datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d")


def load_bot(name: str, spec: dict, testnet: bool) -> Bot:
    cfg = Configuration.from_files([spec["config"]])
    t = cfg["traderito"]
    with open(spec["secrets"]) as f:
        secrets = json.load(f)
    expected = {
        "dry_run": cfg["dry_run"],
        "strategy": cfg["strategy"],
        "exchange": cfg["exchange"]["name"],
        "trading_mode": cfg["trading_mode"],
        "margin_mode": cfg["margin_mode"],
        "max_open_trades": cfg["max_open_trades"],
        "available_capital": cfg["available_capital"],
        "stoploss_on_exchange": cfg["order_types"]["stoploss_on_exchange"],
    }
    limits = BotLimits(
        max_leverage=t["max_leverage"],
        max_open_trades=cfg["max_open_trades"],
        daily_loss=t["daily_loss"],
        drawdown_soft=t["drawdown_soft"],
        drawdown_hard=t["drawdown_hard"],
        liquidation_buffer=t["liquidation_buffer"],
        max_capital=t["max_capital"],
        expected=expected,
    )
    api_cfg = secrets["api_server"]
    api = BotApi(spec["url"], api_cfg["username"], api_cfg["password"])
    if not t["live"]:
        return Bot(name, False, limits, api)
    wallet = secrets["exchange"]["walletAddress"]
    key = os.environ[f"SUPERVISOR_KEY_{name.upper()}"]
    return Bot(name, True, limits, api, wallet, Flattener(wallet, key, testnet))


def observe(bot: Bot, book: Book, now: float, testnet: bool) -> tuple[BotView, int]:
    """What the bot and the exchange look like now, and the new ledger cursor."""
    try:
        seen, reachable = bot.api.read(now), True
    except (BotUnreachable, ActionFailed):
        seen, reachable = {}, False
    equity = positions = None
    transfers: float | None = 0.0
    ledger_ms = book.ledger_ms or int(now * 1000)
    if bot.live and bot.usable:
        try:
            equity, positions, transfers, ledger_ms = read_wallet(bot.wallet, ledger_ms, testnet)
        except (requests.RequestException, KeyError, ValueError):
            equity = positions = None
            transfers = 0.0
    elif not bot.live and reachable:
        equity, positions = seen["paper_equity"], seen["paper_positions"]
    view = BotView(
        name=bot.name,
        live=bot.live,
        limits=bot.limits,
        equity=equity,
        transfers=transfers,
        positions=positions,
        reachable=reachable,
        state=seen.get("state"),
        trades=seen.get("trades", {}),
        config=seen.get("config", {}),
        candle_age_s=seen.get("candle_age_s"),
        timeframe_s=seen.get("timeframe_s", 3600),
    )
    return view, ledger_ms


def direct(bot: Bot, pair: str | None, fraction: float, prefix: str = "") -> str:
    if bot.flattener is None:
        return prefix + "no direct path for a paper bot"
    try:
        bot.flattener.reduce(pair, fraction)
        return prefix + "done directly on the exchange"
    except Exception as e:  # any exchange failure is reported, never raised: the loop must go on
        return prefix + f"direct path failed: {e!r}"


def execute(a: Action, bots: dict, books: dict, trades: dict) -> str:
    """Carry out one action; returns a short result for the log and the operator."""
    if a.kind == "alert":
        return "noted"
    if a.kind == "lock":
        books[a.bot] = replace(books.get(a.bot, Book()), locked=True)
        return "locked"
    bot = bots[a.bot]
    if a.kind == "flatten_direct":
        return direct(bot, None, 1.0)
    try:
        if a.kind == "block_entries":
            bot.api.block_entries()
        elif a.kind == "resume_entries":
            bot.api.resume_entries()
        elif a.kind == "stop":
            bot.api.stop()
        elif a.kind == "block_coin":
            bot.api.block_coin(a.pair)
        elif a.kind == "unblock_coin":
            bot.api.unblock_coin(a.pair)
        elif a.kind == "deleverage":
            trade_id, amount = trades[a.bot][a.pair]
            try:
                bot.api.exit(trade_id, amount * a.fraction)
            except ActionFailed as e:
                if "too small" not in str(e):
                    raise
                # The remainder would fall below the exchange minimum: de-risk fully instead.
                bot.api.exit(trade_id)
                return "cut refused as too small; closed the whole trade"
        elif a.kind == "exit_position":
            trade_id, _ = trades[a.bot][a.pair]
            bot.api.exit(trade_id)
        elif a.kind == "flatten":
            for trade_id, _ in trades.get(a.bot, {}).values():
                bot.api.exit(trade_id)
            bot.api.stop()
        else:
            return f"unknown action {a.kind}"
        return "ok"
    except (BotUnreachable, ActionFailed, KeyError) as e:
        if a.kind == "flatten":
            return direct(bot, None, 1.0, f"bot failed ({e}); ")
        if a.kind == "exit_position":
            return direct(bot, a.pair, 1.0, f"bot failed ({e}); ")
        return f"failed: {e}"


def command(name: str, bot_name: str, bots: dict, books: dict, views: dict) -> tuple[list[Action], str]:
    """An operator command as actions to run and a reply."""
    if name == "status":
        return [], status_text(bots, books, views)
    if name == "killall":
        acts = []
        for b in bots:
            acts += [Action("flatten", b, reason="operator /killall"), Action("lock", b, reason="operator /killall")]
        return acts, "Flattening and locking every bot."
    book = books.get(bot_name, Book())
    if name == "pause":
        books[bot_name] = replace(book, operator_paused=True)
        return [Action("block_entries", bot_name, reason="operator /pause")], f"{bot_name}: entries blocked."
    if name == "resume":
        books[bot_name] = replace(book, operator_paused=False)
        if book.supervisor_paused:
            return [], f"{bot_name}: operator pause cleared; still blocked by the supervisor's limits."
        return [Action("resume_entries", bot_name, reason="operator /resume")], f"{bot_name}: entries resumed."
    if name == "flatten":
        return [Action("flatten", bot_name, reason="operator /flatten")], f"{bot_name}: flattening."
    if name == "unlock":
        # A fresh start: the peak is taken again from the next poll's equity.
        books[bot_name] = replace(book, locked=False, peak=None, day_start=None, missing_stop={}, down_since=None)
        return [Action("resume_entries", bot_name, reason="operator /unlock")], f"{bot_name}: unlocked, peak reset."
    if name == "rebase":
        books[bot_name] = replace(book, peak=None, day_start=None)
        return [], f"{bot_name}: peak and day start reset to the next poll's equity."
    return [], f"unknown command {name}"


def status_text(bots: dict, books: dict, views: dict) -> str:
    lines = []
    for name in bots:
        v, b = views.get(name), books.get(name, Book())
        if v is None:
            lines.append(f"{name}: no data yet")
            continue
        eq = f"{v.equity:.2f}" if v.equity is not None else "unknown"
        dd = f"{drawdown(b, v.equity):.1%}" if v.equity is not None and b.peak else "n/a"
        flags = [f for f, on in (("LOCKED", b.locked), ("operator paused", b.operator_paused), ("supervisor paused", b.supervisor_paused)) if on]
        lines.append(f"{name}: {v.state or 'unreachable'}, equity {eq}, drawdown {dd}, positions {len(v.positions or ())} {' '.join(flags)}")
    return "\n".join(lines)


class Notifier:
    """Telegram (or stdout) with repeated alerts held back for ALERT_COOLDOWN_S."""

    def __init__(self, telegram: Telegram | None):
        self.telegram = telegram
        self.last_sent: dict[str, float] = {}

    def send(self, text: str) -> None:
        print(text, flush=True)
        if self.telegram:
            try:
                self.telegram.send(text)
            except requests.RequestException as e:
                print(f"telegram send failed: {e!r}", flush=True)

    def action(self, a: Action, result: str, now: float) -> None:
        text = f"[{a.kind}] {a.bot} {a.pair} {a.reason}: {result}".replace("  ", " ")
        if a.kind == "alert" or result.startswith("failed"):
            key = f"{a.kind}|{a.bot}|{a.pair}|{a.reason}"
            last = self.last_sent.get(key)
            if last is not None and now - last < ALERT_COOLDOWN_S:
                return
            self.last_sent[key] = now
        self.send(text)


def operator_actions(telegram, operator: int, bots: dict, books: dict, views: dict, notifier) -> list[Action]:
    """Actions from the operator's Telegram commands. A Telegram outage only costs the commands."""
    try:
        messages = telegram.messages()
    except requests.RequestException as e:
        notifier.send(f"telegram unreachable, commands skipped this poll: {e!r}")
        return []
    actions = []
    for user_id, text in messages:
        parsed = parse(text, user_id, operator, list(bots))
        if parsed and parsed[0] == "reply":
            notifier.send(parsed[1])
        elif parsed:
            acts, reply = command(parsed[1], parsed[2], bots, books, views)
            actions += acts
            notifier.send(reply)
    return actions


def poll(bots, books, gbook, settings, store, notifier, now, testnet, extra_actions=()):
    observed = {name: observe(bot, books.get(name, Book()), now, testnet) for name, bot in bots.items()}
    views = {name: view for name, (view, _) in observed.items()}
    actions, books, gbook = decide(list(views.values()), books, gbook, settings, now, utc_day(now))
    for name, (_, ledger_ms) in observed.items():
        books[name] = replace(books[name], ledger_ms=ledger_ms)
    trades = {name: v.trades for name, v in views.items()}
    for a in [*extra_actions, *actions]:
        result = execute(a, bots, books, trades)
        store.log(a, result, now)
        notifier.action(a, result, now)
    store.save(books, gbook)
    return books, gbook, views


def daily_summary(bots, books, views, store, now) -> str:
    acted = [row for row in store.actions_since(now - 86400) if row[2] != "alert"]
    return f"Daily summary {utc_day(now)}\n{status_text(bots, books, views)}\nSupervisor actions in 24h: {len(acted)}"


def main(path: str) -> None:
    with open(path) as f:
        cfg = json.load(f)
    testnet = cfg.get("testnet", False)
    settings = Settings(**cfg.get("settings", {}))
    bots = {name: load_bot(name, spec, testnet) for name, spec in cfg["bots"].items()}
    store = Store(cfg["db"])
    books, gbook = store.load()
    token = os.environ.get("SUPERVISOR_TELEGRAM_TOKEN")
    telegram = Telegram(token, os.environ["SUPERVISOR_CHAT_ID"]) if token else None
    operator = int(os.environ.get("SUPERVISOR_OPERATOR_ID", "0"))
    heartbeat = os.environ.get("SUPERVISOR_HEARTBEAT_URL")
    notifier = Notifier(telegram)
    for bot in bots.values():
        if bot.live:
            try:
                check_standard_account(bot.wallet, testnet)
            except (NotStandardAccount, requests.RequestException) as e:
                bot.usable = False
                notifier.send(f"{bot.name}: {e}. Its equity counts as unknown; the supervisor will only alert.")
    notifier.send(f"Supervisor started, watching {', '.join(bots)}")
    views: dict = {}
    last_beat, summary_day = 0.0, utc_day(time.time())
    while True:
        started = time.time()
        try:
            extra = operator_actions(telegram, operator, bots, books, views, notifier) if telegram else []
            books, gbook, views = poll(bots, books, gbook, settings, store, notifier, started, testnet, extra)
            if utc_day(started) != summary_day:
                summary_day = utc_day(started)
                notifier.send(daily_summary(bots, books, views, store, started))
            if heartbeat and started - last_beat >= HEARTBEAT_EVERY_S:
                last_beat = started
                try:
                    requests.get(heartbeat, timeout=5)
                except requests.RequestException:
                    pass  # the heartbeat service raises its own alarm when pings stop
        except Exception as e:  # the supervisor must outlive any single failure; exchange stops still protect
            notifier.send(f"supervisor poll failed: {e!r}")
        time.sleep(max(0.0, cfg["poll_seconds"] - (time.time() - started)))


if __name__ == "__main__":
    main(sys.argv[1])
```

- [ ] **Step 4: Write `config/supervisor.json` and `config/supervisor.env.example`**

`config/supervisor.json`:
```json
{
  "bots": {
    "paper_conservative": {
      "config": "config/bots/paper_conservative.json",
      "secrets": "secrets/paper_conservative.json",
      "url": "http://paper_conservative:8080"
    },
    "paper_balanced": {
      "config": "config/bots/paper_balanced.json",
      "secrets": "secrets/paper_balanced.json",
      "url": "http://paper_balanced:8080"
    },
    "paper_aggressive": {
      "config": "config/bots/paper_aggressive.json",
      "secrets": "secrets/paper_aggressive.json",
      "url": "http://paper_aggressive:8080"
    }
  },
  "settings": {
    "notional_cap": 1.5,
    "notional_hard_factor": 1.2,
    "coin_cap": 0.4,
    "portfolio_drawdown_hard": 0.2,
    "max_total_capital": 600,
    "unresponsive_s": 300,
    "missing_stop_polls": 2,
    "leverage_tolerance": 1.1,
    "capital_tolerance": 1.1,
    "stale_candles": 2.0
  },
  "poll_seconds": 15,
  "testnet": false,
  "db": "user_data/db/supervisor.sqlite"
}
```

`config/supervisor.env.example`:
```
SUPERVISOR_TELEGRAM_TOKEN=<token of a fourth bot from @BotFather, only for the supervisor>
SUPERVISOR_CHAT_ID=<id of the shared group chat>
SUPERVISOR_OPERATOR_ID=<your numeric Telegram user id>
SUPERVISOR_HEARTBEAT_URL=<ping URL from a free heartbeat service, for example healthchecks.io>
# One per live bot: the supervisor's own API wallet key for that bot's trading wallet.
# SUPERVISOR_KEY_LIVE_CONSERVATIVE=0x...
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `docker compose run --rm --entrypoint python ft -m pytest -q`
Expected: `134 passed`.

- [ ] **Step 6: Add the Compose service**

Append under `services:` in `docker-compose.yml`:
```yaml
  supervisor:
    <<: *freqtrade
    restart: unless-stopped
    entrypoint: ["python", "-u", "supervisor/main.py"]
    command: ["config/supervisor.json"]
    environment:
      PYTHONPATH: /traderito/supervisor
    env_file:
      - path: .env
        required: false
```
Run: `docker compose config --services`
Expected: the three paper bots and `supervisor` (not `ft`, which sits in the `tools` profile).

- [ ] **Step 7: Configure the operator side (operator)**

Create a fourth Telegram bot with @BotFather for the supervisor and add it to the same group. Then:
```bash
cp config/supervisor.env.example .env && chmod 600 .env
```
Fill in the token, the group chat id, your user id, and a heartbeat ping URL (a free healthchecks.io check with a 2 minute period works). Paper bots need no `SUPERVISOR_KEY_*` lines.

- [ ] **Step 8: Smoke test against the paper bots**

With the paper bots of Plan 1 Task 8 running:
```bash
docker compose up -d supervisor
sleep 60
docker compose logs supervisor | tail -5
```
Expected: `Supervisor started, watching paper_conservative, paper_balanced, paper_aggressive`, and no action lines while the bots are healthy. In Telegram, `/status` answers with three lines (state, equity, drawdown, positions). Then:
```bash
docker compose stop paper_conservative
sleep 40
docker compose logs supervisor | grep "not answering" | tail -1
docker compose start paper_conservative
```
Expected: a Telegram alert `paper_conservative REST API not answering`, and nothing else (a paper bot has no direct path, and a flat bot is never flattened). Check the heartbeat service shows recent pings.

- [ ] **Step 9: Commit**

```bash
git add supervisor/main.py config/supervisor.json config/supervisor.env.example tests/test_main.py tests/test_supervisor_config.py docker-compose.yml
git status --short   # must not list .env or anything under secrets/
git commit -m "Add supervisor loop and Compose service"
```

---

### Task 7: Testnet fire drill

**Files:**
- Create: `scripts/fire_drill.py`

**Interfaces:**
- Consumes: `Flattener` (Task 4).
- Produces: `scripts/fire_drill.py`, which exits 0 only when the supervisor's direct path cut and closed a real testnet position and a reduce only order could not open one. The result is gate 1 evidence (spec section 13.2).

- [ ] **Step 1: Write `scripts/fire_drill.py`**

```python
"""Testnet fire drill: prove the supervisor's direct path on a real exchange.

Opens a small long on Hyperliquid testnet with the bot's test API wallet, then
uses the supervisor's test API wallet to halve it, close it, and finally checks
that a reduce only order from the supervisor cannot open a new position.

Usage: python scripts/fire_drill.py
Environment: DRILL_WALLET (testnet account address), DRILL_BOT_KEY and
DRILL_SUPERVISOR_KEY (two testnet API wallets approved for that account).
"""

import os
import time

import ccxt

from hyperliquid import Flattener


PAIR = "ETH/USDC:USDC"
NOTIONAL = 30.0  # half of it stays above the $10 minimum order


def size(ex) -> float:
    held = [p for p in ex.fetch_positions([PAIR]) if p["contracts"]]
    return held[0]["contracts"] if held else 0.0


def main() -> None:
    wallet = os.environ["DRILL_WALLET"]
    bot = ccxt.hyperliquid({"walletAddress": wallet, "privateKey": os.environ["DRILL_BOT_KEY"]})
    bot.set_sandbox_mode(True)
    bot.load_markets()
    price = bot.fetch_tickers([PAIR])[PAIR]["last"]
    amount = float(bot.amount_to_precision(PAIR, NOTIONAL / price))
    bot.create_order(PAIR, "market", "buy", amount, price)
    time.sleep(3)
    opened = size(bot)
    assert opened > 0, "the bot key could not open the drill position"

    supervisor = Flattener(wallet, os.environ["DRILL_SUPERVISOR_KEY"], testnet=True)
    supervisor.reduce(PAIR, 0.5)
    time.sleep(3)
    halved = size(bot)
    supervisor.reduce()
    time.sleep(3)
    closed = size(bot)
    print(f"opened {opened}, after the cut {halved}, after the flatten {closed}")
    assert 0 < halved < opened, "the cut did not shrink the position"
    assert closed == 0, "the flatten left a position open"

    try:
        supervisor._reduce(PAIR, "buy", amount, price)
    except ccxt.BaseError as e:
        print(f"reduce only order on a flat account rejected as expected: {e}")
    else:
        raise AssertionError("a reduce only order opened or was accepted on a flat account")
    time.sleep(3)
    assert size(bot) == 0, "the supervisor key opened a position"
    print("fire drill passed")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Prepare a testnet account (operator)**

On https://app.hyperliquid-testnet.xyz with a throwaway wallet (never a wallet that holds real funds): claim test USDC from the faucet (Hyperliquid has required the address to have used mainnet before; if the faucet refuses, use an address that has, still holding nothing of value), keep the account in standard mode, and create two API wallets under "API" (one named `drill-bot`, one named `drill-supervisor`). Put the account address and both API wallet private keys in a scratch shell only:
```bash
export DRILL_WALLET=0x... DRILL_BOT_KEY=0x... DRILL_SUPERVISOR_KEY=0x...
```

- [ ] **Step 3: Run the drill**

Run: `docker compose run --rm -e DRILL_WALLET -e DRILL_BOT_KEY -e DRILL_SUPERVISOR_KEY --entrypoint python ft scripts/fire_drill.py`
Expected: `opened X, after the cut Y, after the flatten 0.0` with `0 < Y < X`, a line saying the reduce only order on a flat account was rejected, then `fire drill passed`, exit code 0. Then `unset DRILL_WALLET DRILL_BOT_KEY DRILL_SUPERVISOR_KEY`.

- [ ] **Step 4: Record it and commit**

Add a row to `docs/gates.md`:
```markdown
| <date> | 1. Paper (fire drill) | supervisor direct path | scripts/fire_drill.py output: opened X, cut to Y, flattened to 0, reduce only open rejected | passed |
```

```bash
git add scripts/fire_drill.py docs/gates.md
git commit -m "Add testnet fire drill for the supervisor direct path"
```
