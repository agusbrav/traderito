# Traderito: Trading Core Design (v1)

Date: 2026-09-30
Status: approved in design review

## 1. Goal

Run several automated crypto trading bots on Hyperliquid, each with its own wallet and risk profile, supervised by an independent risk process that no strategy can override.

Success is judged by money, but the first milestone is a system that is trustworthy: paper and live fills match the backtest within a known slippage, risk limits trip when they should, and bots survive restarts and API errors. Returns are compared in percent against BTC buy and hold and against not trading.

## 2. Origin

The project started from a public prompt describing a 24/7 autonomous trading agent (an LLM "brain" for research, a fast model "reflex" deciding on every candle, a deterministic state engine, a hard risk layer and a nightly self improvement loop).

Kept from it:

- Code owns every threshold, size and order. A model, if one is ever added, only scores.
- Decisions use only data available at decision time (no lookahead).
- A hard risk layer and kill switch that no strategy or model can override. Paper trading by default.
- Nightly review proposes changes; a human promotes them.

Dropped or deferred:

- The named third party harness and decision engine (unverified, not needed).
- An LLM call on every candle with a latency target (unrealistic, not needed for v1).
- Kelly sizing on model confidence (needs calibration data that does not exist yet).

## 3. Scope

In this spec (the trading core):

1. Bots: Freqtrade instances trading Hyperliquid perps, one wallet and one risk profile each.
2. Supervisor: an independent process that watches every wallet and enforces limits.
3. Strategy `trend_v1` and the universe selection.
4. Backtesting protocol, operations, tests and promotion gates.

Out of scope, each gets its own spec later:

- Signal sources: research layer and social or specialized monitors. They will only nominate coins or adjust scores through Freqtrade's remote pair list, never touch the order path, and treat their input as untrusted (prompt injection risk if an LLM reads it).
- Model scorer with probability calibration.
- Nightly review loop (propose only, walk forward validated, human promotion).
- On-chain DEX spot adapter.

## 4. Decisions

| Topic | Decision |
|---|---|
| Venue | Hyperliquid perps, isolated margin |
| Engine | Freqtrade, official Docker image, version pinned, not forked. All custom code lives in this repo |
| Strategy family | Trend following, 4h trend with 1h execution |
| Capital | $100 to $200 per bot to start, scaling up to $1k per bot through gates |
| Leverage ceiling | 2x for every profile in this phase |
| Operator interface | Telegram now, FreqUI dashboard (built into Freqtrade) over an SSH tunnel |
| Hosting | Mac for development and backtests, a small VPS for paper and live |
| Orphan positions | Alert and block entries; the operator decides |

## 5. Architecture

One Docker Compose file, identical on the Mac and the VPS.

**Bots.** N Freqtrade containers. Each has its own Hyperliquid API wallet, its own SQLite trade database and its own Telegram bot token. All bot tokens post into one Telegram group, which gives notifications and per bot commands with no custom code.

**Supervisor.** A small Python service with its own container, database and Telegram token. It is split into a pure rules module (snapshot in, list of actions out) and a thin IO loop (fetch snapshot, execute actions, log).

**Candle recorder.** A daily job that appends Hyperliquid candles and funding rates, so history grows past the 5000 candle API limit. `freqtrade download-data` refuses Hyperliquid, so the job calls Freqtrade's own downloader directly (`scripts/fetch_hyperliquid.py`). A first full fetch saturates Hyperliquid's per IP rate limit for minutes, so on a host running bots only the daily increments run.

**Config layering.** Each bot file includes its base and profile through Freqtrade's `add_config_files`: `config/base.json` + `config/profiles/<profile>.json` + `config/bots/<name>.json`, with the bot file winning. Bot secrets (wallet keys, Telegram, API server) come from a gitignored `secrets/<name>.json` added at run time; Freqtrade lowercases environment variable keys, so Hyperliquid's `walletAddress` and `privateKey` cannot come from `.env`. The supervisor reads its own secrets from a gitignored `.env`.

```
traderito/
  docker-compose.yml
  config/base.json
  config/profiles/{conservative,balanced,aggressive}.json
  config/bots/<name>.json
  user_data/strategies/trend_v1.py
  config/backtest/       (overlays: Hyperliquid, Binance, bias checks)
  scripts/               (data fetch, walk forward, holdout, bias checks)
  supervisor/            (rules, IO loop, tests)
  docs/gates.md          (promotion log)
  secrets/<name>.json    (gitignored)
  .env                   (gitignored)
```

## 6. Supervisor

### 6.1 What it can and cannot do

Each bot holds its own trade key, so the supervisor cannot block an order before it is sent. It detects and corrects within one poll. Prevention up front comes from the bot's own config limits (stake, max open trades, leverage), isolated margin, and per coin blacklists the supervisor pushes into bots. Routing every order through the supervisor is a known upgrade path, not needed at this capital.

### 6.2 Inputs (every 15 seconds)

| Signal | Source (live bots) | Source (paper bots) |
|---|---|---|
| Equity marked to market, positions, leverage, liquidation price | Hyperliquid public API, per wallet | Bot REST API |
| Open orders, to confirm every position has a stop on the exchange | Hyperliquid | n/a |
| Deposits, withdrawals and transfers | Hyperliquid ledger | n/a |
| Bot alive, last candle processed, open trades, live config | Bot REST API | Bot REST API |

Paper equity is the bot's `available_capital` plus its profit including open trades (`/profit`), since `/balance` only counts realized profit. Live wallets must be standard Hyperliquid accounts (mode `default`): unified and portfolio margin accounts keep collateral on the spot side, so the supervisor treats their equity as unknown and only alerts. The supervisor reads each bot's API credentials and wallet address from that bot's `secrets/<name>.json`.

### 6.3 Definitions

- **Equity:** account value marked to market, including unrealized PnL.
- **Peak equity:** highest equity seen. A deposit of D raises the peak by D; a withdrawal of W lowers it by W. Transfers never count as PnL. Recognized ledger types: deposit, withdraw, accountClassTransfer, subAccountTransfer, internalTransfer, send, vaultDeposit, vaultWithdraw, vaultDistribution (spot only types are ignored). An unrecognized type rebases the peak and the day's start to current equity and alerts. The ledger cursor is persisted, so transfers made while the supervisor or the bot is down still count.
- **Drawdown:** (peak equity minus equity) / peak equity. Tracked per bot and for the whole portfolio.
- **Daily loss:** loss versus equity at 00:00 UTC, adjusted for transfers during the day.
- **Effective leverage:** sum of absolute position notional at mark price / equity.
- **Liquidation distance:** |mark price minus liquidation price| / mark price.

### 6.4 Action ladder

0. **Alert:** Telegram message only.
1. **Block entries:** the bot stops opening trades but keeps managing exits and stops (Freqtrade's `/stopbuy` pauses the trader; `/start` resumes it).
2. **Block a coin:** add the coin to the bot's blacklist.
3. **Deleverage:** partial exits through the bot, largest notional first, until back under the limit. When several rules cut the same position the largest cut wins. If Freqtrade refuses a cut because the remainder would fall below the exchange minimum, the whole trade is closed instead.
4. **Flatten via the bot:** exit everything through the bot, then stop the bot.
5. **Flatten directly:** the supervisor uses its own API wallet for that trading wallet to cancel orders and close positions. It can only send reduce only orders; this is enforced in code and tested. Used only when the bot does not respond.
6. **Lock:** the bot is marked locked. If it restarts and trades, it is stopped again. Only `/unlock <bot>` from the operator's Telegram user ID clears it, and it also resets the peak to the next poll's equity.

### 6.5 Triggers per bot

| Condition | Action |
|---|---|
| Daily loss limit reached | 1, resumes at the next 00:00 UTC |
| Drawdown reaches soft limit | 1 and alert |
| Drawdown reaches hard limit | 4 then 6; bot goes back to the paper stage |
| Effective leverage or a single position above profile limit | 3 |
| Liquidation distance below profile buffer | 3 on that position, halving it per poll until the buffer is restored |
| Live position without a stop on the exchange | 1; if still missing after 2 consecutive polls, exit that position (via the bot, else directly) |
| Position on the exchange unknown to the bot, or the reverse | 1 and alert; operator decides |
| Live config differs from the expected profile | stop the bot, then 6 |
| Bot REST API unresponsive while holding positions | alert; after 5 minutes, 5 then 6 |
| Bot REST API unresponsive while flat | alert only |
| Candles stale | 1 |
| Wallet equity above the bot's max capital by more than 10% | alert |

Config drift checks at least: `dry_run`, strategy name, exchange, trading mode (futures), margin mode (isolated), leverage limit, `max_open_trades`, `available_capital`, and `stoploss_on_exchange` for live bots.

### 6.6 Global triggers

| Condition | Action |
|---|---|
| Total notional across all bots above the global cap (initial: 1.5x total equity) | 1 on all bots; above 1.2 times the cap, 3 on the largest positions across bots |
| One coin's combined absolute notional above the coin cap (initial: 40% of total equity) | 2 on the bots not already holding it |
| Portfolio drawdown reaches the global hard limit (initial: 20%) | 4 then 6 on every bot |
| Total capital across bots above the configured maximum | alert |
| Hyperliquid unreachable from the supervisor | alert only; never act on missing or stale data |

### 6.7 Operator commands (supervisor Telegram)

`/status`, `/pause <bot>` (block entries), `/resume <bot>`, `/flatten <bot>`, `/killall`, `/unlock <bot>`, `/rebase <bot>` (reset the peak after a manual transfer). `/flatten`, `/killall` and `/unlock` only run when repeated with the word `confirm` (for example `/flatten paper_balanced confirm`). Commands from any other Telegram user ID are ignored. `/resume` never overrides a pause the supervisor's own limits still require.

### 6.8 Heartbeat and audit

The supervisor pings a free external heartbeat service once a minute, so its own death produces a notification. Every action is logged to its database with its reason and result. A daily Telegram summary reports per bot state, equity, drawdown, positions and the number of supervisor actions. Repeated alerts and repeated failures are held back for 30 minutes. A Telegram or heartbeat outage never stops a supervision cycle.

## 7. Risk profiles

Starting values are hypotheses to tune through the gates, not evidence.

| | conservative | balanced | aggressive |
|---|---|---|---|
| Universe | BTC, ETH (fixed) | top 5 perps by volume | top 20 perps by volume |
| Max leverage | 1x | 1.5x | 2x |
| Max open positions | 2 | 3 | 4 |
| Risk per trade (share of equity) | 0.5% | 1% | 1.5% |
| Daily loss limit | 3% | 5% | 8% |
| Drawdown soft / hard | 6% / 10% | 10% / 15% | 15% / 25% |
| Liquidation buffer | n/a at 1x | 30% | 20% |

## 8. Capital and scaling

- One wallet per bot (or a Hyperliquid subaccount if the account qualifies), funded with the bot's capital.
- Each bot's capital is a config value (`available_capital`), not whatever the wallet holds.
- All limits are percentages, so scaling from $100 to $1k needs no code change.
- The supervisor holds two absolute caps: max capital per bot and max total capital across bots.
- Capital increases only through the scale gate (section 13).

## 9. Strategy: trend_v1

Deliberately simple. It is the baseline that any later strategy or model must beat in the backtester before it gets capital.

- **Direction (4h):** a slow trend filter decides long, short or stay out. Both directions are allowed in every profile.
- **Entry (1h):** breakout above the N candle high (long) or below the N candle low (short), only when it agrees with the 4h direction.
- **Initial stop:** a multiple of ATR from entry, placed on the exchange.
- **Exit:** trailing stop managed on 1h, or the 4h direction flipping.
- **Sizing:** size = (equity × risk per trade) / stop distance, clipped by the profile's leverage and max positions. Trades that would fall below Hyperliquid's $10 minimum order are skipped, never rounded up (at $100 capital this will skip some conservative trades).
- **Leverage:** set per position through Freqtrade's leverage callback, never above the profile maximum.
- **Parameters:** each tunable parameter gets at most 3 candidate values. The total number of configurations tested is recorded, so results can be discounted for multiple testing.
- **Timeframe variants:** pure 4h, pure 1h, and 4h + 1h are compared under the same protocol. The winner is chosen on the frozen holdout, not by preference.
- **Informative timeframe merge:** 4h data joins 1h only through Freqtrade's merge helper, which uses closed candles only.

## 10. Universe

- Conservative uses a fixed pair list.
- Balanced and aggressive use Freqtrade's volume pair list plus a minimum listing age filter, refreshed daily. More filters (volatility, price) get added when a backtest or paper run shows a reason. Verified on 2026-09-30 that the volume pair list resolves on Hyperliquid.
- Hyperliquid also lists HIP 3 builder markets (stocks, commodities, named like `XYZ-SP500`). A blacklist of every pair with a dash in its base keeps the bots on crypto.
- Trend selection needs no extra code: only liquid coins reach the strategy, and the strategy only enters coins that are breaking out.
- Future monitors feed the remote pair list.

## 11. Backtesting protocol

- **Data:** Hyperliquid candles and funding for the full available window (about 2.3 years at 4h, about 7 months at 1h), plus Binance futures history (BTC, ETH, SOL, XRP, DOGE, BNB) back to 2021.
- **Costs:** Hyperliquid taker fee plus a slippage buffer of 0.05% per side initially, recalibrated from paper and live fills. Funding is charged on every open position.
- **Lookahead:** Freqtrade's `lookahead-analysis` and `recursive-analysis` run on every strategy change, on a Binance window before the holdout.
- **Parameter selection:** walk forward on the Binance majors (12 month train, 6 month test windows), because Hyperliquid's 1h history is too short and volume pair lists cannot run in backtests. Parameters are shared by all profiles; profiles differ in risk and universe.
- **Holdout:** the most recent 5 months on Hyperliquid, 2026-05-01 to 2026-10-01, run once per profile with each variant's latest walk forward parameters. Five and not six months because Hyperliquid serves 5000 1h candles and the 4h trend needs 850 of them as warmup. Recorded in `docs/backtests/holdout.json` before any tuning. Disclosure: a smoke backtest with untuned default parameters touched this window on 2026-09-30 while planning.
- **Universe bias:** backtests use a fixed pair list per profile (the volume ranking of 2026-09-30), so they carry survivorship bias; paper trading is the unbiased check.
- **Baselines:** BTC buy and hold, and not trading.
- **Gate to paper:** profitable on the holdout after costs, max drawdown inside the profile's hard limit, and at least 100 trades across all out of sample windows.

## 12. Operations

**Hosting.** Mac for development and backtests. A small VPS for paper and live, since paper results only mean something at 24/7. Deploy is `git pull` plus `docker compose up -d`. Containers restart on failure. Freqtrade reconciles open trades with the exchange on startup. The host runs NTP because Hyperliquid signatures depend on timestamps.

**Secrets and access.**

- Only API wallets live on the server: two per trading wallet, one for the bot and one for the supervisor. They can trade but not withdraw. The master wallet key never touches the server.
- Bot keys, Telegram tokens and REST passwords live in `secrets/<name>.json`; supervisor secrets live in `.env`. Both are gitignored, mode 600.
- REST API and FreqUI bind to localhost and are reached over an SSH tunnel. The firewall only allows SSH with key auth.
- Telegram commands are accepted only from the operator's user ID, for bots and supervisor alike.

**Failure handling.**

| Failure | Behavior |
|---|---|
| Exchange or API error on an order | Freqtrade retries and times out unfilled orders; repeated failures alert |
| Bot crash | Container restarts; the supervisor escalates if the bot stays down while holding positions |
| Supervisor crash | Heartbeat alert; stops on the exchange still protect open positions |
| VPS down | Same as supervisor crash |
| Hyperliquid down | Alert only |

**Backups.** All SQLite databases are copied nightly.

## 13. Testing and gates

### 13.1 Tests

- **Supervisor rules:** one test per trigger row in sections 6.5 and 6.6.
- **Invariant tests:**
  - direct orders are always reduce only
  - a locked bot stays locked until `/unlock`
  - a withdrawal never counts as a drawdown
  - missing or stale data never produces a trading action
- **Testnet fire drill:** the supervisor opens a real position on Hyperliquid testnet with a test key, then deleverages and flattens it through the direct path.
- **Strategy:** backtests plus lookahead and recursive analysis on every change.
- **Config:** every bot config merges and validates, and `dry_run` is on unless the bot is explicitly marked live.

### 13.2 Promotion gates

Each gate needs the operator's explicit approval, recorded in `docs/gates.md` with date, bot, evidence and decision.

| Stage | Duration | Pass criteria |
|---|---|---|
| 0. Backtest | n/a | Section 11 gate |
| 1. Paper | at least 4 weeks, one bot per profile | Paper results match a backtest replay of the same weeks within a tolerance recorded before paper starts; every supervisor action justified; fire drill passed |
| 2. Live at $100 | at least 4 weeks, 1 or 2 bots | Live fills versus paper within tolerance; every live position always had a stop on the exchange |
| 3. Scale | at least 4 weeks per step | $100 to $250 to $500 to $1k, only while drawdown stays inside the soft limit with no incidents |

A hard drawdown lock sends that bot back to stage 1 until reviewed.

## 14. Invariants

The code enforces these, and tests fail if any path skips them:

1. No strategy, monitor or model can raise a limit or bypass the supervisor.
2. Supervisor direct orders are reduce only.
3. A bot trades live only if it is explicitly marked live; everything else runs with `dry_run` on.
4. Missing or stale data never triggers a trading action, only alerts or blocked entries.
5. A locked bot stays locked until the operator unlocks it.
6. Every live position has a stop on the exchange.
7. Transfers never count as profit or loss.
8. The master wallet key never exists on the server.

## 15. To verify during implementation

Resolved while planning (2026-09-30, Freqtrade 2026.9):

- The volume pair list works on Hyperliquid (HIP 3 markets need the blacklist above).
- Funding history downloads through Freqtrade's downloader called directly; `download-data` itself refuses Hyperliquid.
- A dry run bot starts on Hyperliquid without wallet keys.
- Freqtrade's REST API covers the ladder: `/stopbuy` and `/start`, partial `/forceexit`, blacklist add and delete, `/stop`. `/reload_config` takes the API offline for seconds, so the supervisor never uses it.

Still open, each with a fallback:

- Hyperliquid subaccount eligibility for this account. Fallback: separate wallets.
- The number of API wallets Hyperliquid allows per account covers two per trading wallet.
