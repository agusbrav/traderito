# Funding carry, basis trades and market neutral yield on crypto perps, with a focus on Hyperliquid

Research date: 14 October 2026. Every figure carries its date. Figures marked GROSS exclude trading fees, spread, slippage, margin opportunity cost and transfer costs. Figures marked LOW QUALITY SOURCE come from SEO style aggregators (eco.com, stablecoininsider, datawallet, vaultvision, hyperliquidguide) and should be checked against primary data before use.

## 1. Historical funding levels and regimes (BTC, ETH, alts; Binance, Bybit, Hyperliquid), 2021 to 2026

### Takeaway
Over multi year windows, BTC and ETH perp funding has averaged roughly 8 to 10% annualized GROSS, with about 16 to 18% of days negative, but it is strongly regime dependent: 40 to 60% annualized in the 2021 and Q1 2024 bull phases, near zero or negative in bear phases (late 2022, and again in H1 2026, when BTC funding was the most negative since 2023). Most of the time major CEX funding sits pinned at the 0.01% per 8h default, which is ~11% APR.

### Cited Findings
* Ethena's own analysis (3 years to 31 Dec 2024): BTC perp funding averaged 7.80% annualized, ETH 9.15% annualized; weighted BTC/ETH average "between 7.8% and 9%". GROSS (raw funding, no costs). [Ethena docs, Funding risk](https://docs.ethena.fi/solution-overview/risks/funding-risk)
* Same source: 15.9% of days had negative summed BTC funding, 17.5% for ETH; adding ~3% stETH yield cuts negative revenue days to 8.84%. Longest negative funding streak 13 consecutive days; longest positive streak 176 days (late 2023 to early 2024). [Ethena docs, Funding risk](https://docs.ethena.fi/solution-overview/risks/funding-risk)
* BIS Working Paper 1087 (Schmeling, Schrimpf, Todorov, April 2023): crypto carry (futures over spot) averages "above 10% annually" for BTC and ETH, can reach up to 60% annualized, and varies strongly over time. GROSS. [BIS WP 1087](https://www.bis.org/publications/working-paper-1087-crypto-carry). Note: a search summary of the same paper said "exceeding 40%"; the BIS abstract page says up to 60%, which is preferred. [BIS search listing](https://econpapers.repec.org/RePEc:bis:biswps:1087)
* sUSDe funding context reported by an aggregator: funding averaged ~11% APY over the 2023 to 2025 cycle, ranged from about minus 6% (late 2022) to plus 75% (early 2024). LOW QUALITY SOURCE. [eco.com, Ethena 2026](https://eco.com/support/en/articles/15254002-ethena-usde-and-susde-2026-delta-neutral-yield)
* BitMEX Q3 2025 derivatives report (content seen only via search snippet; the page returned 404 on fetch): Hyperliquid BTC funding in Q3 2025 had mean 0.0120%, standard deviation 0.0097%, and was positive 95.98% of the time; BitMEX and Binance funding were "tightly anchored around the 0.01% baseline", while Hyperliquid showed sharper spikes. Normalization interval not confirmed. [BitMEX Q3 2025 report](https://www.bitmex.com/blog/2025q3-derivatives-report)
* 2026 regime: BTC perp funding (Glassnode 7 day moving average) reached about negative 0.005% in March and April 2026, "most negative levels since 2023", while BTC rose from the low to mid $60k range to about $75k. [CoinDesk, 16 Apr 2026](https://www.coindesk.com/markets/2026/04/16/bitcoin-funding-rates-hit-most-negative-since-2023-history-suggests-bottom-is-in)
* BTC perps posted a negative 30 day average funding rate for 46 consecutive days as of 15 April 2026, the longest such streak since November 2022. [Phemex blog](https://phemex.com/blogs/bitcoin-funding-rates-negative-46-days-ftx-bottom); BTC funding had already hit a three month low around $64k on 28 Feb 2026. [CoinDesk, 28 Feb 2026](https://www.coindesk.com/markets/2026/02/28/bitcoin-sets-up-potential-short-squeeze-as-funding-plunges-to-6)
* 10x Research attributed the H1 2026 negative funding to structural institutional hedging (funds shorting futures against other positions), not broad bearishness. [CoinDesk, 27 Apr 2026](https://www.coindesk.com/markets/2026/04/27/as-the-bitcoin-price-rises-futures-may-look-bearish-but-they-re-not-analyst-says)
* Historical episodes of deeply negative funding listed by CoinDesk: March 2020, mid 2021 (China mining ban), November 2022 (FTX), March 2023 (SVB), August 2024 (yen carry unwind), April 2025 ("Liberation Day"). [CoinDesk, 16 Apr 2026](https://www.coindesk.com/markets/2026/04/16/bitcoin-funding-rates-hit-most-negative-since-2023-history-suggests-bottom-is-in)
* Annualization: Hyperliquid hourly rate x 8,760; Binance 8 hour rate x 1,095; screen numbers are not directly comparable. [OneKey blog via search](https://onekey.so/blog/ecosystem/hyperliquid-binance-funding-arbitrage-20260429/)

### Inferences
* Funding carry is a regime trade, not a constant yield: the multi year average (~8 to 10%) hides long stretches near zero or negative. A bot started in January 2026 on BTC would likely have paid funding on CEXs for most of Q1 and part of Q2 2026.
* The BitMEX Q3 2025 HL BTC mean of 0.0120% is most plausibly per 8 hours (if hourly it would imply ~105% APR, inconsistent with a 95% positive, low dispersion series), i.e. about 13% simple APR GROSS in a calm bull quarter.
* Funding is mean reverting at the 0.01% per 8h default on major CEXs because the funding formula clamps to the interest rate component; excess yield above ~11% only appears in crowded long regimes, which BIS links to subsequent crashes.

### Gaps
* No primary per venue time series for Bybit, or for major alts (SOL, XRP, DOGE, HYPE), with averages and negative share was retrieved; CoinGlass, Kaiko and Laevitas pages were not fetched within the call budget.
* No full year 2025 or year to date 2026 Hyperliquid funding statistics (average, share of negative hours) from a primary source; live trackers exist (Sharpe.ai, Pandabull, Keel, Coinalyze) but were not fetched.
* 2021 to 2023 regime averages per year were not obtained from a primary source.

## 2. Academic and practitioner evidence on cash and carry and funding arbitrage (returns, drawdowns, tail risks)

### Takeaway
Academic work agrees carry is large on average (above 10% p.a. GROSS) but is a compensation for crash risk and scarce arbitrage capital: it peaks before crashes, and margin spikes and liquidations make it hardest to hold exactly when it pays most. Net returns after costs are "highly assumption sensitive", and counterparty or venue failures hurt more than price crashes. Ethena, the largest live implementation, shows realized yields from ~4% to ~35% and a sharp drawdown in size after October 2025.

### Cited Findings
* BIS WP 1087: carry variation is driven by convenience yields from trend chasing and attention by smaller investors seeking leveraged upside, plus relative scarcity of arbitrage capital; traditional interest rate differentials explain little; high carry predicts future price crashes and a higher price of crash insurance; futures show excess volatility versus spot; cash and carry is risky because of "spikes in margins and liquidations amid drawdowns". [BIS WP 1087](https://www.bis.org/publications/working-paper-1087-crypto-carry)
* Pindza (Digital Finance, vol 8(3), September 2026), CEX and DEX funding arbitrage using Binance BTC, ETH, SOL funding Jan 2021 to Dec 2024, validated with dYdX v4 data: net annualized returns are driven mainly by funding carry but are "highly assumption sensitive and should not be interpreted as frictionless arbitrage profits"; funding risk and residual market risk carry the largest variance shares; leverage and volatility regime dominate liquidation hazard; "counterparty risk episodes are more damaging than purely directional price crashes". Failure channels: funding spread compression, imperfect cross venue hedging, execution frictions, forced liquidation, settlement or smart contract disruption. [IDEAS/RePEc abstract](https://ideas.repec.org/a/spr/digfin/v8y2026i3d10.1007_s42521-026-00213-3.html)
* "Exploring risk and return profiles of funding rate arbitrage on CEX and DEX" (ScienceDirect, 2025; Binance, BitMEX, ApolloX, Drift): best performing strategy returned up to 115.9% over six months with 1.92% max drawdown (Drift XRP, 7x leverage). This is a best of many selection with leverage, likely in sample; treat as an upper bound, not an expectation. Seen via search snippet only. [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S2096720925000818)
* Ethena realized sUSDe APY: all time low 4.1% (August 2024 funding inversion), all time high 35.2% (Q1 2024); most 2024 to 2025 periods 8% to 18%. LOW QUALITY SOURCE. [eco.com, Ethena 2026](https://eco.com/support/en/articles/15254002-ethena-usde-and-susde-2026-delta-neutral-yield)
* sUSDe trailing APY reported at 9.4% (7 day) and 11.8% (90 day) on 25 April 2026, 7.1% (7 day) in June 2026, and ~4.76% (30 day average 4.79%) on 28 September 2026. LOW QUALITY SOURCE; also note Ethena yields include non funding sources (staking, stablecoin reserves), so they do not map one to one to funding, which was negative on BTC in March and April 2026. [eco.com, Ethena 2026](https://eco.com/support/en/articles/15254002-ethena-usde-and-susde-2026-delta-neutral-yield); [stablecoininsider Q1 2026](https://stablecoininsider.org/ethena-usde-q1-2026-report/)
* Ethena tail event, 10 to 11 October 2025: USDe traded down to $0.65 on Binance while holding ~$0.99 on Curve and Uniswap; Ethena attributed it to Binance's internal oracle, and redemptions processed at $1. About $1.9B was redeemed on 10 to 11 October; USDe market cap fell from $14.8B (10 Oct) to $12.6B (12 Oct). [21Shares](https://www.21shares.com/en-eu/insights/why-did-ethenas-stablecoin-remain-stable-onchain-but-depegged-on-binance); [Netcoins](https://www.netcoins.com/blog/ethenas-usde-depeg-an-overview-and-its-relation-to-the-ena-token)
* USDe supply subsequently shrank by $8.3B after the October crash ("loss of confidence") and ~40% in market cap [Cointelegraph via TradingView](https://www.tradingview.com/news/cointelegraph:4bc2a9faa094b:0-ethena-s-usde-loses-8-3b-since-october-crash-amid-loss-of-confidence/); [The Defiant](https://thedefiant.io/news/tokens/ethena-usde-market-cap-drops-40-percent-since-black-friday-10-10); Q1 2026 supply reported at $5.92B (LOW QUALITY SOURCE). [stablecoininsider](https://stablecoininsider.org/ethena-usde-q1-2026-report/)

### Inferences
* Expectation for a careful retail carry bot on BTC/ETH: high single digit to low double digit GROSS annualized on deployed notional over a full cycle, less after fees, idle capital and margin buffers; years like H1 2026 can be flat to negative.
* The academic consensus is that the edge is real but is a risk premium for crash and venue risk, not riskless arbitrage. Its biggest payoffs coincide with conditions (euphoric longs) that precede liquidation cascades.
* Ethena's yield path (35% in Q1 2024 to under 5% by September 2026) is a useful proxy for how fast carry compresses once capital floods in: capacity is a real constraint at the strategy level, even if not for a $1,000 bot.

### Gaps
* No peer reviewed net of cost Sharpe or max drawdown for a plain BTC cash and carry was retrieved (Pindza numeric results are behind a paywall; only the abstract was read).
* No Kaiko, Glassnode, Delphi or Messari carry studies fetched within budget.
* Ethena 2025 to 2026 yields come from aggregators, not Ethena's transparency dashboard; the Ethena transparency page was not fetched.

## 3. Hyperliquid specifics: funding mechanics, spot hedge assets, fees, portfolio margin, HLP and vaults, HIP 3

### Takeaway
Hyperliquid pays funding hourly (1/8 of an 8 hour rate), with an 8 hour interest component of 0.01% (about 11% APR to shorts) and a 4% per hour cap; when the premium is small the rate pins to that baseline. Delta neutral hedging on venue is possible for HYPE and the Unit bridged BTC, ETH and SOL spot tokens, and portfolio margin (beta, accounts under $25M) lets spot BTC or HYPE collateralize the short. Tier 0 fees (spot taker 0.070%, perp taker 0.045%) make round trips cost about 0.23% of notional, so turnover must be low. HLP has earned roughly 15 to 25% over trailing windows but its profit is lumpy and its TVL has fallen sharply.

### Cited Findings
Funding mechanics
* Formula: Funding Rate F = Average Premium Index P + clamp(interest rate minus P, minus 0.0005, plus 0.0005); computed on an 8 hour basis and paid hourly at one eighth of the computed rate. [Hyperliquid docs, Funding](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding)
* Interest rate component: 0.01% every 8 hours (0.00125% per hour), stated as "11.6% APR paid to short". Cap: 4% per hour. Payment = position size x oracle price x funding rate (oracle price, not mark). Premium for standard perps = impact price difference / oracle price; for HIP 3 perps, premium = 0.5 x (impact bid + impact ask) / oracle price minus 1. Example in docs: 10 BTC long with $10,100 bid vs $10,000 spot gives 0.95% per hour. [Hyperliquid docs, Funding](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding)
* Hyperliquid funding is reported to be more volatile with sharper spikes than Binance and BitMEX (Q3 2025). [BitMEX Q3 2025 report, via search snippet](https://www.bitmex.com/blog/2025q3-derivatives-report)
* An aggregator claims "typical" HL rates between minus 0.01% and plus 0.01% per hour; LOW QUALITY SOURCE and inconsistent with the 0.00125% per hour baseline, so treat as unreliable. [eco.com, HL fees](https://eco.com/support/en/articles/15191998-hyperliquid-fees-explained-maker-taker-funding-and-withdrawal-in-2026)

Spot markets usable as the hedge leg
* Unit is a lock and mint bridge that mints uBTC, uETH, uSOL as HyperCore spot balances (and on HyperEVM), withdrawable to the origin chain; Unit controls the two main spot markets, UBTC and UETH, which "have already cleared billions in volume". [Delphi Digital](https://members.delphidigital.io/feed/hyperunit-the-infrastructure-powering-native-spot-on-hyperliquid); [Unit docs](https://docs.hyperunit.xyz/); [datawallet](https://www.datawallet.com/crypto/hyperunit-explained)
* Unit held about $707.72M (up 37.6% over 30 days) at an undated point in the search snippet. [datawallet/Delphi via search](https://www.datawallet.com/crypto/hyperunit-explained)
* HYPE has native spot; "buy HYPE spot and short the same amount in perps" is a common delta neutral pattern. [BitMEX blog](https://www.bitmex.com/blog/delta-neutral-hyperliquid-airdrop-opportunities); [neutral.trade](https://www.neutral.trade/blog/delta-neutral-fundamentals)

Portfolio margin
* Portfolio margin unifies spot and cross margin perps in one account; "users with account value under $25M can use BTC and HYPE as collateral"; HYPE LTV 65%, BTC LTV 50%; Hyperliquid says it explicitly enables the carry trade where a spot balance is offset by a short perp collateralized by that spot, with spot and perp PnL offsetting to protect against liquidation; idle borrowable assets earn yield. Hyperliquid's post says PM "has been live for six months and is now in beta with increased limits" (exact post date not confirmed, 2026). [Hyperliquid docs, Portfolio margin](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/portfolio-margin); [Hyperliquid on X](https://x.com/HyperliquidX/status/2069992300114296839)

Fees (docs as fetched October 2026)
* Perps: taker 0.045% at tier 0 down to 0.024% at tier 6 (over $7B 14 day volume); maker 0.015% at tier 0 falling to 0% at tier 4 (over $500M). Spot: taker 0.070% at tier 0 down to 0.025% at tier 6; maker 0.040% at tier 0 falling to 0% at tier 4. [Hyperliquid docs, Fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees)
* Maker rebates (negative fees) only by share of total maker volume: over 0.5% gets minus 0.001%, over 1.5% minus 0.002%, over 3.0% minus 0.003%. [Hyperliquid docs, Fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees)
* HYPE staking discounts: Wood (over 10 HYPE) 5%, Bronze (over 100) 10%, Silver (over 1,000) 15%, Gold (over 10,000) 20%, Platinum (over 100,000) 30%, Diamond (over 500,000) 40%. [Hyperliquid docs, Fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees)
* HIP 3 growth mode cuts protocol fees, rebates and volume contributions by 90%. [Hyperliquid docs, Fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees)

HLP and vaults
* HLP: $136.9M cumulative profit since its May 2023 launch; TVL peaked at $603.9M (September 2025) and fell to $268.6M by June 2026 (minus 55% in nine months). [CoinGecko](https://www.coingecko.com/learn/hyperliquid-hlp-vault-analysis)
* HLP event PnL: about plus $41.5M (~10% for depositors) over the 10 October 2025 crash weekend; plus $15M (5.8%) on 31 January 2026; these two events were ~41% of all time profit. Depositors saw "long periods with minimal returns between volatility events". [CoinGecko](https://www.coingecko.com/learn/hyperliquid-hlp-vault-analysis)
* HLP incidents: JELLYJELLY (26 March 2025) unrealized loss peaked at $12M to $13.5M, closed at about plus $703k after validators delisted the market; POPCAT (12 November 2025) left about $4.9M bad debt (under 1% of TVL), the third manipulation event against HLP that year. [CoinGecko](https://www.coingecko.com/learn/hyperliquid-hlp-vault-analysis)
* HLP returns: "roughly 10 to 25% annualised in most months" over trailing 12 months, ~22% net APR rolling 12 months to Q2 2026, ~16% in calmer mid 2025, drawdowns of 5% to 12% during fast directional moves. LOW QUALITY SOURCES. [vaultvision](https://vaultvision.tech/blog/hyperliquid-yield-guide); [datawallet](https://www.datawallet.com/crypto/hyperliquid-hlp-explained)

HIP 3
* HIP 3 (live since 13 October 2025) lets anyone deploy perps by staking 500,000 HYPE; markets include NVDA, TSLA, gold, crude, S&P 500. [CoinGecko HIP 3/4](https://www.coingecko.com/learn/hyperliquid-hip3-hip4-tokenized-stocks-and-prediction-markets); [Nansen](https://nansen.ai/post/what-is-hip-3-hyperliquid)
* HIP 3 open interest grew from ~$790M (January 2026) to a peak of $3.2B (June 2026) per Grayscale; ~$1.91B on 13 October 2026 (estimated from fills). TradeXYZ holds over 90% of HIP 3 OI; seven of HL's top ten markets by volume are now equities or commodities. [Yahoo Finance](https://finance.yahoo.com/markets/crypto/articles/hyperliquid-open-interest-tops-10b-132900873.html); [loris.tools](https://loris.tools/hip3)

### Inferences
* Derived from the docs formula: F equals the interest rate whenever the 8 hour premium sits within about minus 0.04% to plus 0.06%, so in calm markets HL shorts receive the baseline 0.01% per 8h, which is 10.95% simple per year (11.6% is the compounded figure). Below that band funding turns lower or negative.
* Cost math for a $100 to $1,000 bot at tier 0 (no staking discount): opening and closing both legs as taker costs 2 x (0.070% + 0.045%) = 0.23% of notional; as maker 2 x (0.040% + 0.015%) = 0.11%. At the 10.95% baseline (about 0.030% per day), break even holding time is about 7.7 days (taker) or 3.7 days (maker), before spread and slippage. On $1,000 notional the baseline is about $110 per year GROSS, and a taker round trip is about $2.30.
* Capital efficiency: without portfolio margin, spot sits in the spot account and the short needs separate USDC margin; at 2x short leverage the capital is 1.5x notional, so a 10.95% baseline becomes about 7.3% on capital. Portfolio margin with BTC or HYPE as collateral moves this toward 1x, but adds borrow and LTV liquidation rules to model.
* Viable on venue hedges: HYPE (native spot), BTC (UBTC), ETH (UETH), SOL (USOL). Most alt perps and all HIP 3 equity and commodity perps have no on venue spot, so carry there needs an off venue leg.
* HLP is an alternative to running a bot, but it is not a carry product: it is market making plus liquidation backstop, with lumpy event driven returns, manipulation tail risk, and a shrinking TVL that suggests depositors found the quiet period returns unattractive.

### Gaps
* HLP lockup period, user vault profit share and deposit minimums were not confirmed from primary docs within budget.
* Hyperliquid minimum order size and the impact notional per asset were not confirmed.
* Full list of Hyperliquid spot tokens with real liquidity (beyond HYPE, UBTC, UETH, USOL) and their spot spreads was not retrieved.
* Funding behavior on HIP 3 markets (levels, oracle off hours behavior for equities) was not found in a primary source.
* Portfolio margin borrow rates and liquidation thresholds were not extracted.

## 4. Cross venue funding arbitrage (Hyperliquid versus CEXs) for small operators

### Takeaway
Cross venue funding arb (short perp where funding is high, long perp or spot where it is low) is well documented and tooling is public, but rigorous reported net returns for small operators are scarce; the academic evidence says the profit is mostly the funding carry itself and is very sensitive to cost and venue assumptions. For $100 to $1,000, fixed frictions (two venue fees, transfers, rebalancing margin across venues) and the risk of one leg being liquidated or ADL'd while the other is not dominate.

### Cited Findings
* Hyperliquid settles hourly while Binance settles every 8 hours (some pairs hourly); the formulas differ, so spreads must be compared after converting to the same interval. [OneKey blog, Apr 2026](https://onekey.so/blog/ecosystem/hyperliquid-binance-funding-arbitrage-20260429/)
* Hyperliquid funding shows sharper spikes and more variability than BitMEX and Binance, which sit near the 0.01% baseline (Q3 2025). [BitMEX Q3 2025 report, via search snippet](https://www.bitmex.com/blog/2025q3-derivatives-report)
* Pindza (2026): CEX and DEX funding arbitrage returns are "highly assumption sensitive"; failure channels include funding spread compression, imperfect cross venue hedging, execution frictions, forced liquidation, and settlement or smart contract disruption; counterparty episodes hurt more than price crashes. [IDEAS/RePEc](https://ideas.repec.org/a/spr/digfin/v8y2026i3d10.1007_s42521-026-00213-3.html)
* Best case result in a 2025 CEX and DEX study: 115.9% in six months, 1.92% max drawdown, Drift XRP at 7x leverage (selected best of many, leveraged). [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S2096720925000818)
* Open source engines for cross exchange cash and carry and pure futures spread (CEX plus perp DEX) exist, e.g. the chihong0522 funding arb repo. [GitHub](https://github.com/chihong0522/funding-arb)

### Inferences
* Opportunity is concentrated in spikes: since both HL and Binance pin to the same ~11% baseline in calm conditions, the cross venue spread is near zero most of the time, and the edge comes from short lived HL spikes on volatile or newly listed assets, which are also the ones most exposed to manipulation, ADL and thin books.
* A cross venue bot doubles venue risk and splits capital, so each leg carries its own liquidation buffer; at $1,000 total, each leg might hold ~$500 with modest leverage, and a 0.2 to 0.3% round trip cost per leg consumes several days of a typical spread.
* Per the October 2025 USDe episode, collateral valuation on one venue can diverge from on-chain markets, which can liquidate one leg of a cross venue position on its own.

### Gaps
* No credible, dated, net of cost return reports from small retail operators running HL versus CEX funding arb were found; the OneKey guide was not fetched for numbers.
* No dataset of historical HL versus Binance funding spreads (frequency and size of exploitable spreads after fees) was retrieved.

## 5. Risks: auto deleveraging, oracle and liquidation, smart contract and bridge, capacity

### Takeaway
The dominant tail risks for a Hyperliquid carry bot are (a) ADL closing the profitable short leg during a crash, as happened at scale on 10 October 2025, leaving the spot leg unhedged; (b) manipulation and oracle events on thin markets (JELLY, POPCAT); (c) Unit bridge custody risk on the BTC, ETH, SOL spot leg; and (d) funding regime flips that turn carry negative for weeks.

### Cited Findings
* 10 October 2025: about $19B liquidated market wide in 24 hours, over $10B on Hyperliquid (largest of any venue). Hyperliquid triggered its first cross margin ADL in over two years; between 21:16 and 21:27 UTC there were $2,103,111,431 of observed liquidations and about 16 iterative ADL instances. [Wublock substack](https://wublock.substack.com/p/hyperliquid-activates-cross-margin); [arXiv 2512.01112](https://arxiv.org/abs/2512.01112)
* Chitra et al. (arXiv 2512.01112): Hyperliquid's production ADL overshot the minimum haircut needed to cover the shortfall; excess profit taken from winning traders estimated at $45.0M to $51.7M; Chitra's summary asks whether HL ADL'd "$650m of PNL" that it did not need to, "28x more than the minimal necessary". [arXiv 2512.01112](https://arxiv.org/abs/2512.01112); [Tarun Chitra on X](https://x.com/tarunchitra/status/1998451762232177041)
* A Hyperliquid co founder stated ADL does not transfer profits or losses to HLP. [KuCoin news](https://www.kucoin.com/news/flash/hyperliquid-co-founder-clarifies-adl-mechanism-does-not-transfer-profits-or-losses-to-hlp)
* Manipulation events on HL: JELLYJELLY (March 2025, HLP unrealized loss up to $13.5M, resolved by validator delisting) and POPCAT (November 2025, $4.9M HLP bad debt). [CoinGecko](https://www.coingecko.com/learn/hyperliquid-hlp-vault-analysis)
* Funding paid on HL uses the oracle price, and HIP 3 markets compute premium against a deployer defined oracle price. [Hyperliquid docs, Funding](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding)
* Venue oracle risk: USDe printed $0.65 on Binance on 10 to 11 October 2025 due to an exchange side oracle issue, while on-chain pools held near $0.99. [21Shares](https://www.21shares.com/en-eu/insights/why-did-ethenas-stablecoin-remain-stable-onchain-but-depegged-on-binance)
* BIS: margin spikes and liquidations during drawdowns are what limit arbitrage capital; Pindza: leverage and volatility regime dominate liquidation hazard. [BIS WP 1087](https://www.bis.org/publications/working-paper-1087-crypto-carry); [IDEAS/RePEc](https://ideas.repec.org/a/spr/digfin/v8y2026i3d10.1007_s42521-026-00213-3.html)
* Unit is a lock and mint bridge for BTC, ETH, SOL; spot uBTC/uETH/uSOL holders rely on Unit's custody and redemption. [Unit docs](https://docs.hyperunit.xyz/); [datawallet](https://www.datawallet.com/crypto/hyperunit-explained)
* Capacity: Ethena's yield fell from 35.2% peak (Q1 2024) to under 5% (September 2026) while its supply first grew to $14.8B then shrank by $8.3B after October 2025. [eco.com (LOW QUALITY)](https://eco.com/support/en/articles/15254002-ethena-usde-and-susde-2026-delta-neutral-yield); [Cointelegraph via TradingView](https://www.tradingview.com/news/cointelegraph:4bc2a9faa094b:0-ethena-s-usde-loses-8-3b-since-october-crash-amid-loss-of-confidence/)

### Inferences
* ADL is asymmetric against carry: in a crash the short leg is the winner, and winners are the ones ADL'd. The bot then holds unhedged spot exactly when price is falling fastest. A bot needs ADL detection (position size changing without its own order) and an immediate re hedge or spot exit.
* Keeping the short leg at low leverage and with portfolio margin reduces liquidation risk on rallies but does nothing for ADL, which hits by profit and leverage ranking.
* On venue carry on HYPE concentrates exposure: spot, perp, collateral (if PM with HYPE) and the venue itself are all correlated with Hyperliquid's health.
* Capacity is not a constraint at $100 to $1,000; fixed frictions and minimum sizes are.

### Gaps
* Hyperliquid's ADL ranking formula and liquidation docs were not fetched within budget.
* Unit's custody model (guardian or MPC set, number of signers, audits) and any incident history were not verified.
* No quantification of how often HL perps trade at a sustained discount that pushes funding below the clamp band (i.e. HL specific negative funding frequency) was obtained.
