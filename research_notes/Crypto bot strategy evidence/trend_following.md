# Trend Following, Time Series Momentum, Volatility Targeting and Trend Filtered Buy and Hold in Crypto

Scope note: notes compiled October 2026 for a small retail operator ($100 to $1000 per bot) running automated bots on Hyperliquid perpetuals. Every number below carries its source. Results without stated costs are flagged "NO COSTS". Per period Sharpe ratios (weekly, daily) are labelled as such; they are not annualized unless stated. Sample periods are given so pre 2021 evidence can be separated from 2022 to 2026 evidence.

Cost reference used in the inferences: Hyperliquid base tier (tier 0, under $5M 14 day volume) perp fees are 0.045% taker and 0.015% maker, so a taker round trip is about 9 bps before slippage; HYPE staking cuts this by 5% to 40% ([Hyperliquid docs, fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees)).

## 1. What do academic papers report for time series momentum and trend following in crypto?

### Takeaway
The founding papers (sample ending 2018) find strong, statistically significant time series momentum in BTC at 1 to 4 week horizons and cross sectional momentum at 1 to 4 weeks, but they report gross, per period numbers with no transaction costs and no tradable long/short P&L. Newer daily trend following papers with costs (Zarattini, Pagani, Barbon 2025) report BTC Sharpe around 1.5 net of fees with max drawdown near 19% versus more than 80% for holding, while newer tests of the raw weekly momentum effect on 2016 to 2023 data find it statistically indistinguishable from zero and negative after mid 2020.

### Cited Findings

Liu and Tsyvinski, "Risks and Returns of Cryptocurrency" (NBER WP 24877; later Review of Financial Studies 2021)
- Sample: BTC 01/01/2011 to 05/31/2018, XRP 08/04/2013 to 05/31/2018, ETH 08/07/2015 to 05/31/2018, CoinDesk prices ([NBER w24877](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- BTC unconditional weekly mean return 3.79%, weekly SD 16.64%; BTC Sharpe 0.09 daily, 0.23 weekly, 0.31 monthly (per period, not annualized) ([NBER w24877](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- Daily TSMOM: a one SD rise in today's BTC return predicts +0.33% next day return (coefficient 0.06, t = 2.96, but bootstrapped t only 1.22); significant positive coefficients also at 5 and 6 day leads (0.07 and 0.08) ([NBER w24877, Table 14](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- Weekly TSMOM: this week's return predicts weeks 1, 2, 3, 4 ahead with coefficients 0.19, 0.22, 0.21, 0.09 (t = 3.73, 4.52, 4.26, 1.72; bootstrapped t = 2.17, 2.73, 2.47, 1.40); R squared only 0.03 to 0.05. One SD rise in this week's return implies +3.16%, +3.66%, +3.49%, +1.50% in the following weekly returns ([NBER w24877, Table 14](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- Quintile sort of BTC weeks by the current week's return (full sample): top quintile (formation return 27.44%) earns 11.22% the next week (t = 3.95, weekly Sharpe 0.45); bottom quintile (formation return minus 14.95%) still earns 2.60% the next week (weekly Sharpe 0.19); top minus bottom 8.62 points at 1 week, 11.28 at 2 weeks, 10.57 at 3 weeks, 5.18 at 4 weeks ([NBER w24877, Table 15](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- Restricted to 2013 onward the effect is "somewhat smaller": top quintile 7.18% next week (weekly Sharpe 0.34) versus bottom 2.83% (weekly Sharpe 0.22), spread 4.35 at 1 week and 7.87 at 2 weeks; the authors also report a strong effect when quintile cutoffs come from the first two years only (their out of sample check, Table 17) ([NBER w24877, Table 16 and text](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- NO COSTS: the paper reports return predictability and grouped returns, not a costed trading strategy ([NBER w24877](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).

Liu, Tsyvinski and Wu, "Common Risk Factors in Cryptocurrency" (NBER WP 25882; later Journal of Finance 2022), cross sectional, not time series
- Sample: coins from start of 2014 to end of 2018; universe grew from 109 coins in 2014 to 1,583 in 2018 ([NBER w25882](https://www.nber.org/system/files/working_papers/w25882/w25882.pdf)).
- Long top quintile, short bottom quintile weekly excess returns: 2.7% (1 week momentum), 3.3% (2 week), 4.1% (3 week), 2.5% (4 week); 8, 16, 50 and 100 week momentum not significant ([NBER w25882](https://www.nber.org/system/files/working_papers/w25882/w25882.pdf)).
- Momentum works mainly in large coins: below median size coins earn a statistically insignificant 0.6% weekly; three factor model (market, size, momentum) explains the cross section ([NBER w25882](https://www.nber.org/system/files/working_papers/w25882/w25882.pdf)).
- NO COSTS in the reported factor returns ([NBER w25882](https://www.nber.org/system/files/working_papers/w25882/w25882.pdf)).

Zarattini, Pagani and Barbon, "Catching Crypto Trends; A Tactical Approach for Bitcoin and Altcoins" (SSRN 5209907, April/May 2025), daily, costed
- Data from January 2010 to mid March 2025 covering 21,616 crypto assets, survivorship bias free; long only daily ensemble of Donchian breakout models on 9 lookbacks (5, 10, 20, 30, 60, 90, 150, 250, 360 days); entry on close above the lookback max, trailing stop at the higher of the prior stop or the channel midpoint; 25% annualized volatility target with a 200% leverage cap; costs tested at 0.10%, 0.25% and 0.50% ([CXO Advisory summary](https://www.cxoadvisory.com/technical-trading/crypto-asset-trend-following-strategies/)).
- BTC alone from January 2015: net of fee CAGR 30%, Sharpe 1.56, max drawdown 19%, versus drawdowns above 80% for passive holding ([Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends); [SSRN 5209907](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907)).
- Top 20 most liquid coins rotational portfolio: Sharpe above 1.5 net of fees, annualized alpha 10.8% versus BTC ([Concretum Group](https://concretumgroup.com/catching-crypto-trends-a-tactical-approach-for-bitcoin-and-altcoins/)); Concretum's newsletter gives CAGR 18%, max drawdown 11%, monthly rebalance for this portfolio ([Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)).
- Average rolling correlation with the SG Trend Index over the past decade about 7.4% ([Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)).
- Which cost level the headline numbers use, subperiod (2022 to 2025) results and the short side were not available in the accessible summaries (full paper not retrieved).

Grobys, "Cryptocurrency momentum has (not) its moments" (Financial Markets and Portfolio Management; online 2024, DOI dated 2025)
- Average raw momentum payoff 0.90% per week, statistically insignificant over the full sample; crypto momentum is subject to severe crashes, including minus 255.23% in December 2020; volatility scaling produces "impressive payoffs" before and after factor adjustment ([ResearchGate entry](https://www.researchgate.net/publication/380467146_Cryptocurrency_momentum_has_not_its_moments); [Springer](https://link.springer.com/article/10.1007/s11408-025-00474-9)).
- As summarized by Arefev (2026): top 30 coins by market cap, weekly, 2016 to 2023; marginally positive before July 2020 (1.74% per week), negative and insignificant after July 2020; on a broader 2,500 coin value weighted universe the factor is significantly negative (minus 3.40% per week) ([Arefev, SSRN 7405060](https://papers.ssrn.com/sol3/Delivery.cfm/7405060.pdf?abstractid=7405060&mirid=1)). Caution: Arefev labels this "raw TSMOM"; Grobys' work is usually about long/short momentum factors, and a minus 255% monthly crash implies a levered long/short construction, so whether this is pure time series momentum could not be verified (full paper paywalled).

Grobys and Shahzad, "Cryptocurrency Momentum: Is It an Illusion?" (International Journal of Finance and Economics, 2026, 31(2))
- Six crypto momentum strategies: realized variances follow power laws; tests suggest the population mean and variance of momentum realized variances are statistically not defined, so variance based performance metrics (Sharpe type) "are not informative" ([RePEc abstract](https://ideas.repec.org/a/wly/ijfiec/v31y2026i2p2180-2193.html)).

Huang, Sangiorgi and Urquhart, "Cryptocurrency Volume Weighted Time Series Momentum" (SSRN 4825389, December 2024)
- TSMOM signal from the volume weighted market return: 0.94% per day, annualized Sharpe 2.17; not explained by market, size and momentum factors, not subsumed by cross sectional or MAX momentum, not driven by wash trading ([SSRN 4825389](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4825389)). Cost treatment not stated in the abstract; treat as NO COSTS until verified.

Gbadebo, "Momentum Trading in Cryptocurrencies: A Comparative Study of Time Series and Cross Sectional Strategies" (Vilnius University Press journal, accepted April 2026)
- 8 coins (BTC, ETH, LTC, XRP, BNB, ADA, DOGE, SOL), daily, 1 January 2020 to 31 October 2025, multi horizon EMA signals with volatility normalization, long/short ([Gbadebo 2026](https://www.journals.vu.lt/BATP/en/article/download/44540/42590/138419)).
- TSMOM: annual return 31.96%, daily Sharpe 0.028 (paper annualizes with sqrt 252), max drawdown 45.5%; cross sectional: 14.59% annual, daily Sharpe 0.0128, max drawdown 55.0% ([Gbadebo 2026, Table 3](https://www.journals.vu.lt/BATP/en/article/download/44540/42590/138419)).
- TSMOM gains came mostly from 2021; "during downturn or choppy years (2022 to 2023), TS produces negative annual returns as trends collapse"; 2024 to 2025 modest positive ([Gbadebo 2026](https://www.journals.vu.lt/BATP/en/article/download/44540/42590/138419)).
- NO COSTS: the author states the analysis "does not incorporate transaction costs, slippage, funding rates, or liquidity constraints" and returns are gross ([Gbadebo 2026](https://www.journals.vu.lt/BATP/en/article/download/44540/42590/138419)).

Other academic technical trading evidence (pre 2020 samples)
- Hudson and Urquhart (Annals of Operations Research 2021) test almost 15,000 technical rules from five rule classes on two BTC markets and three other coins, find significant predictability and profitability in each class, and report breakeven transaction costs for most rules well above those seen in crypto markets ([Hudson and Urquhart, Springer](https://link.springer.com/article/10.1007/s10479-019-03357-1); [Reading repository PDF](https://centaur.reading.ac.uk/85715/8/Hudson-Urquhart2019_Article_TechnicalTradingAndCryptocurre.pdf)).
- Corbet et al. use one minute BTC closes and find moving average rules have predictive power ([ResearchGate, Corbet et al.](https://www.researchgate.net/publication/332399382_The_effectiveness_of_technical_trading_rules_in_cryptocurrency_markets)).

### Inferences
- The Liu and Tsyvinski weekly Sharpe of 0.45 for the top quintile is per week; annualized it would be roughly 0.45 x sqrt(52), about 3.2, but it is a conditional mean over selected weeks, not a strategy P&L, and it is gross. It should not be quoted as a strategy Sharpe.
- In the Liu and Tsyvinski BTC sample even the worst quintile of weeks was followed by a positive mean return (+2.60% full sample, +2.83% since 2013). For a perp bot this suggests that the short leg of a BTC TSMOM rule was historically a drag in a structurally rising asset; the documented edge is "long after strength, flat otherwise", not "short after weakness".
- The momentum horizon in crypto is short by traditional standards (1 to 4 weeks in the 2011 to 2018 data; 8 week and longer cross sectional lookbacks insignificant), which favours daily signals with lookbacks of days to a few months, as in the Zarattini ensemble.
- The strongest costed recent result (Zarattini et al.) works through a long only, volatility targeted, multi lookback ensemble; it is in sample on 2015 to March 2025 data published by a firm that sells research, so it is evidence that a design can work, not an independent confirmation.

### Gaps
- Could not retrieve the full Zarattini et al. paper: headline cost level, 2022 to 2025 subperiod returns, and long/short versus long only comparison are unknown.
- Could not verify whether Grobys (2024/2025) measures time series or cross sectional momentum; numbers come from search snippets and Arefev's secondary summary.
- Liu and Tsyvinski RFS published version tables may differ from the NBER working paper used here.
- No primary source found for the ETH or XRP strategy level TSMOM returns with costs.

## 2. Which timeframes work (intraday versus daily versus weekly)?

### Takeaway
Daily and weekly trend signals have the broadest and most cost robust evidence; intraday (30 minute to 6 hour) trend evidence exists but is mostly gross, from single vendors or unrefereed papers, and its sensitivity to fees is steep. No peer reviewed study found specifically shows that 1h or 4h breakout systems fail after costs while daily ones survive, but the available cost sensitivity tables point that way once turnover is accounted for.

### Cited Findings
- Weekly: BTC returns predict the next 1 to 3 weeks (t = 3.73 to 4.52, bootstrapped 2.17 to 2.73) with R squared 0.03 to 0.05, while daily lag 1 predictability is not significant on bootstrapped standard errors (bootstrapped t = 1.22); sample 2011 to May 2018 ([NBER w24877, Table 14](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).
- Daily: Zarattini et al. run daily closes with lookbacks from 5 to 360 days, costs tested at 10 to 50 bps per trade, and report BTC net Sharpe 1.56 from 2015 to March 2025 ([CXO Advisory](https://www.cxoadvisory.com/technical-trading/crypto-asset-trend-following-strategies/); [Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)).
- Intraday, academic: Shen, Urquhart and Wang (Financial Review 2022, 57(2)) find that the first half hour return (sessions defined by trading volume since BTC trades 24h) positively predicts the last half hour return, with the greatest predictability in high volume or high volatility sessions, and "substantial economic gains" especially in BTC downturns; the effect is attributed to liquidity provision ([University of Birmingham record](https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/)). Quantified net of fee numbers were not retrievable (paper PDF blocked).
- Intraday, practitioner: Concretum's ensemble of high frequency trend models on BTC (long/short, 20% vol target), 2018 to 2025, shows Sharpe "approximately 1.6" versus "just below 0.8" for vol targeted long only BTC; returns concentrate from Sunday about 7:00 PM New York time through the next ~24 hours ("Monday Asia Open Effect"), stronger after mid 2020; cost assumptions not specified (treat as gross) ([Concretum Group](https://concretumgroup.com/seasonality-in-bitcoin-intraday-trend-trading/)).
- Timeframe sweep with costs, unrefereed: AdaptiveTrend (Bui and Nguyen, Talyxion Research, arXiv 2602.11708, Feb 2026), 150+ Binance USDT perps, in sample 2021, out of sample January 2022 to December 2024, net of 4 bps per trade plus volume based slippage and funding. By bar size: H1 Sharpe 1.54 (max drawdown 21.3%, 847 trades per month, turnover 412%); H4 2.08 (15.6%, 213/month); H6 2.41 (12.7%, 142/month); H8 2.18; H12 1.91; D1 1.63 (19.4%, 41/month, turnover 52%) ([arXiv 2602.11708](https://arxiv.org/html/2602.11708v1)).
- Same paper, cost sensitivity at 142 trades per month: 0 bps return 48.2% Sharpe 2.87; 4 bps 40.5% / 2.41; 8 bps 33.1% / 2.01; 12 bps 26.3% / 1.62 ([arXiv 2602.11708](https://arxiv.org/html/2602.11708v1)).
- Red flags in that paper: three core parameters reoptimized monthly by grid search; the "fixed parameters" variant falls to Sharpe 1.34 and max drawdown 28.6%; reported BTC buy and hold over 2022 to 2024 is 12.6% annualized with Sharpe 0.17; a single small firm, not peer reviewed ([arXiv 2602.11708](https://arxiv.org/html/2602.11708v1)).
- Vendor blog, 4h BTCUSDT January 2020 to March 2026: base MACD Sharpe 0.814 (max drawdown 38.6%, 287 trades); adding RSI and a daily 200 period SMA filter Sharpe 1.318 (max drawdown 16.8%, 112 trades); the same logic on daily bars Sharpe 1.38; fee and slippage assumptions not disclosed, no buy and hold benchmark (NO COSTS, likely parameter selected after the fact) ([Coinquant](https://www.coinquant.ai/blog/macd-on-bitcoin-what-6-years-of-backtesting-actually-shows)).
- Hudson and Urquhart report breakeven costs for most of ~15,000 rules above typical crypto costs, using daily and intraday data on pre 2019 samples ([Hudson and Urquhart](https://link.springer.com/article/10.1007/s10479-019-03357-1)).
- Man Group notes that adding coins to a crypto trend portfolio stops helping beyond about 10 to 15 coins (about 10 for breakout models) because "transaction costs start to outweigh additional diversification benefits" ([Man Group, In Crypto We Trend, Dec 2024](https://www.man.com/insights/in-crypto-we-trend)).

### Inferences
- The AdaptiveTrend cost table implies about 0.1 Sharpe lost per extra bp per trade at 142 trades per month. Hyperliquid base taker fees are 4.5 bps per side ([Hyperliquid docs](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees)), already above that paper's 4 bps all in fee assumption before slippage, so a retail H1 to H6 system would sit at or below the 8 bps row (Sharpe about 2 in that paper, but that paper's level is likely inflated by monthly reoptimization). Turnover at H1 is about 6x H6 and 20x D1, so every extra bp costs an H1 system several times more.
- Gross intraday edges (Concretum seasonality, Shen et al.) are measured on liquid BTC; for a $100 to $1000 bot, fees are the binding constraint, not market impact, so maker execution (1.5 bps) versus taker (4.5 bps) can decide whether an intraday rule survives.
- Weekly and daily evidence is the only kind replicated by several independent groups (Liu and Tsyvinski, Hudson and Urquhart, Zarattini et al., Grayscale, several practitioner blogs); intraday evidence is thinner and mostly gross.

### Gaps
- No peer reviewed paper found that directly runs the same trend rule on 1h, 4h and daily crypto bars with realistic retail fees and shows the intraday version failing; the closest is the unrefereed AdaptiveTrend table, which shows daily (1.63) below H4 to H8, the opposite of the hypothesis, under a 4 bps fee and monthly reoptimization.
- Shen, Urquhart and Wang net of fee numbers could not be verified (PDF access denied).

## 3. Does volatility targeting or volatility scaling improve risk adjusted returns in crypto?

### Takeaway
Yes for drawdown and tail control, which is the most consistent finding: volatility scaling alone cuts BTC style 80% plus drawdowns to roughly 15% to 20% at low vol targets, and in at least one transparent decomposition it delivers most of the drawdown improvement attributed to "trend following". Evidence that it raises Sharpe is moderate (risk managed crypto momentum Sharpe 1.12 to 1.42 in one 2025 study), and one 2026 paper argues crypto momentum variance is so fat tailed that Sharpe comparisons are unreliable.

### Cited Findings
- Grobys: despite crashes as large as minus 255.23% (December 2020), "risk management via volatility scaling methods produces impressive payoffs both before and after factor risk adjustment" ([ResearchGate entry](https://www.researchgate.net/publication/380467146_Cryptocurrency_momentum_has_not_its_moments)).
- Finance Research Letters 2025 ("Cryptocurrency market risk managed momentum strategies"): risk management raises average weekly momentum returns from 3.18% to 3.47% and annualized Sharpe from 1.12 to 1.42; gains come from return enhancement rather than downside protection (search result snippet; abstract page blocked) ([ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S1544612325011377)).
- Blog backtest with stated costs (summitward.com, author not identified), BTC/ETH/SOL on Coinbase, 2017 to mid 2025, equal weight 1/3/12 month TSMOM long/short, 10% vol target, 1 to 4 bps costs: trend strategy CAGR 6.3%, Sharpe 0.79, max drawdown 14.6%, vol 8.1%; vol managed buy and hold with no trend signal CAGR 12.9%, Sharpe 1.24, max drawdown 19.9%; BTC buy and hold CAGR 73.5%, Sharpe 1.13, max drawdown 83.8%, vol 71.5% ([Summitward](https://summitward.com/learn/crypto-trend-following)).
- Same blog decomposition: buy and hold Sharpe 0.73 / max drawdown 84%; vol managed buy and hold 0.74 / 17%; raw trend without vol scaling 0.71 / 80%; full trend 0.79 / 15%; the trend signal added about 0.05 Sharpe and 2 points of drawdown on top of vol management. Bootstrap confidence interval for the strategy Sharpe spans roughly 0.1 to 1.5 ([Summitward](https://summitward.com/learn/crypto-trend-following); [Summitward vol targeting](https://summitward.com/learn/volatility-targeting)). Note an internal inconsistency: buy and hold Sharpe is 1.13 in one table and 0.73 in the other (likely BTC versus a basket), not explained in the extracted text.
- Same blog flags that annualizing crypto Sharpe with 252 days instead of 365 misstates Sharpe by about 17% ([Summitward](https://summitward.com/learn/crypto-trend-following)); Gbadebo (2026) annualizes with sqrt(252) ([Gbadebo 2026](https://www.journals.vu.lt/BATP/en/article/download/44540/42590/138419)).
- Zarattini et al. size positions to a 25% annual vol target with a 200% leverage cap; BTC net max drawdown 19% versus more than 80% passive ([CXO Advisory](https://www.cxoadvisory.com/technical-trading/crypto-asset-trend-following-strategies/); [Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)).
- Concretum's intraday study uses a vol targeted (20%) long only BTC benchmark with Sharpe "just below 0.8" over 2018 to 2025 ([Concretum Group](https://concretumgroup.com/seasonality-in-bitcoin-intraday-trend-trading/)).
- Man Group states that volatility targeting methods are effective at controlling risk in crypto (no figures given in the article) ([Man Group](https://www.man.com/insights/in-crypto-we-trend)).
- Grobys and Shahzad (2026): realized variances of crypto momentum strategies follow power laws with statistically undefined population mean and variance, so variance based performance metrics are "not informative" ([RePEc abstract](https://ideas.repec.org/a/wly/ijfiec/v31y2026i2p2180-2193.html)).
- Non crypto reference point: Moreira and Muir find volatility managed equity market portfolios raise the buy and hold Sharpe by about 25% and factor Sharpe ratios by 50% to 100% ([NBER w22208](https://www.nber.org/system/files/working_papers/w22208/w22208.pdf)).

### Inferences
- For a small perp bot, vol targeting is the cheapest, best supported risk tool: it needs one rolling volatility estimate and changes position size, not direction. Its main documented benefit is cutting drawdowns; any Sharpe uplift is smaller and less certain.
- A low vol target (10%) gives low CAGR (6% to 13% in the blog backtest) even when Sharpe is decent; on $100 to $1000 per bot the absolute P&L at such targets is small relative to fees and operational effort, so the operator faces a tradeoff between drawdown control and meaningful returns.
- Frequent rebalancing to a vol target generates turnover; on Hyperliquid this should be done with bands or at low frequency (daily) to keep fees from consuming the uplift.

### Gaps
- Could not access the FRL 2025 paper's sample, universe or cost treatment; numbers come from a search snippet.
- No peer reviewed study found that isolates the Sharpe effect of vol targeting on plain BTC buy and hold with costs over 2022 to 2026.
- Summitward's author and code are not identified; treat as a transparent but unvetted blog.

## 4. Trend filtered buy and hold (for example BTC above its 200 day moving average): CAGR, drawdown, Sharpe versus buy and hold, lag in bull markets

### Takeaway
Simple long/flat moving average filters on BTC have historically matched or modestly beaten buy and hold on CAGR and clearly beaten it on drawdown (roughly 35% to 58% versus 83%) and Sharpe (about 1.1 to 1.9 versus 1.0 to 1.3), but the edge is sensitive to the lookback (the 200 day was 9th of 11 lengths in one test), at least one test finds BTC's 200 day result not distinguishable from random timing, and costed numbers are rare.

### Cited Findings
- Grayscale Research: 50 day MA long/cash rule (long when price crosses above the 50 day average, cash when below), January 2012 to July 2023: Sharpe 1.9 versus 1.3 for buy and hold; outperformance largely from avoiding drawdowns in Q4 2021 and Q2 2022 ([Grayscale, The Trend is Your Friend](https://research.grayscale.com/reports/the-trend-is-your-friend-managing-bitcoins-volatility-with-momentum-signals), via search summary; page returned HTTP 429). BTC has had four extended drawdowns averaging 77% peak to trough on monthly data ([Grayscale on X](https://x.com/Grayscale/status/1881751160736166208)). Cost assumptions not retrieved.
- The Long Trend / Cestrian (BTC March 2011 to August 19, 2026; 11 MA lengths from 50 to 300 days): the 200 day rule "does beat simply holding" with Sharpe 1.12, but ranks 9th of 11; the 125 day has Sharpe 1.30; unlike the S&P 500, BTC's 200 day result did not beat "its own shuffled timing"; across 193 tickers the filter gave a shallower worst drawdown on 82% of names, average worst drawdown cut from minus 62% to minus 50% ([Cestrian Capital Research](https://www.cestriancapitalresearch.com/i-tried-to-debunk-the-200-day-moving-average-here-is-the-twist/); [The Long Trend](https://thelongtrend.substack.com/p/i-tried-to-debunk-the-200-day-moving)). BTC buy and hold Sharpe and cost assumptions for this test were not extracted.
- Systematic Strategies substack: monthly rule, long BTC if two 4 month trend conditions pass, else cash: CAGR 68.6% versus 59.8% buy and hold, vol 49.7% versus 66.2%, max drawdown 58.2% versus 83.4%, Sharpe 1.30 versus 1.04, 14 trades in the whole sample, robust across 12 to 20 week lookbacks. A daily three rule variant: CAGR 65.6%, vol 37.6%, max drawdown 35.5%, Sharpe 1.53, about 215 trades, 11 of 12 calendar years positive (2018 minus 16%). Costs not stated; exact sample period not extracted (12 calendar years) ([Systematic Strategies](https://systematicstrategies.substack.com/p/can-you-keep-bitcoins-upside-without)).
- Summitward: 200 day long/flat rule on BTC at a 10% vol target, 2017 to mid 2025, 1 to 4 bps costs: CAGR 6.2%, Sharpe 0.89, max drawdown 10.4% (versus BTC buy and hold CAGR 73.5%, Sharpe 1.13 in the same article) ([Summitward](https://summitward.com/learn/crypto-trend-following)).
- Quantpedia (Padysak and Vojtko), BTC on Gemini, November 26, 2015 to February 3, 2022: buying at a 10 day high (trend) cut drawdown well below buy and hold; combining "at 10 day max" and "at 10 day min" entries gave 98.43% annual return, 47.75% vol, 37.67% max drawdown versus buy and hold vol 74.35% and max drawdown 83.65% (costs not stated in the extracted content) ([Quantpedia](https://quantpedia.com/trend-following-and-mean-reversion-in-bitcoin/)).
- Zarattini et al. (daily Donchian ensemble, long only, vol targeted, net of fees, BTC from 2015): CAGR 30%, Sharpe 1.56, max drawdown 19% versus more than 80% passive ([Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)).
- Live product: Bitwise Trendwise Bitcoin and Treasuries Rotation Strategy ETF (BITC) is long/flat, 100% BTC futures or 100% Treasuries, on bitcoin's 10 day and 20 day EMA; inception March 20, 2023, current strategy adopted December 3, 2024, net expense ratio 0.85%. As of 9/29/2026 NAV returns: 3 months 5.93%, YTD 5.44%, 1 year minus 12.28%, 3 year 37.34%, since inception 27.99% ([BITC fund site](https://bitcetf.com/)). Third party pages describe the rule as 10 day and 200 day moving averages ([ETFdb](https://etfdb.com/etf/BITC/)), which conflicts with the issuer site; the issuer site is taken as authoritative.

### Inferences
- The filter's value is drawdown insurance: across sources, BTC max drawdown falls from about 83% to roughly 35% to 58% for unlevered long/flat rules, and to 10% to 20% when combined with vol targeting. CAGR gains over holding are small (single digits) or negative, and depend on which bear markets fall in the sample (2014, 2018, 2022).
- Lookback sensitivity (125 day Sharpe 1.30 versus 200 day 1.12) and the failure to beat shuffled timing mean the 200 day line is a convention, not an optimized or proven parameter; an ensemble of lookbacks (as in Zarattini et al.) is the more defensible choice.
- On Hyperliquid perps, a long/flat filter held for weeks pays funding while long; in strong bull phases funding is typically positive for longs, a cost the spot based backtests above do not include.

### Gaps
- No source found with a clean, costed, year by year table of the 200 day filter versus BTC buy and hold for 2023 to 2025 (the bull years where a filter is most likely to lag). A search summary claimed a 50/200 crossover returned +18% in 2023 versus BTC +155% and +5% in 2024 versus +73%, but the cited page did not contain those numbers, so they are excluded as unverified.
- No data on time in market or number of whipsaws for the 200 day BTC rule.
- BTC spot returns for the BITC reporting windows (to 9/29/2026) were not retrieved, so BITC versus BTC cannot be compared; BITC's 3 year and since inception figures mix the pre December 2024 strategy with the current one.

## 5. Evidence of decay: has crypto trend following weakened in 2022 to 2026?

### Takeaway
Mixed but leaning toward weaker: the raw weekly momentum effect documented through 2018 appears to have faded after mid 2020 in the most cited recent test, and 2022 to 2023 chop produced losses for gross daily TSMOM; however, costed daily trend systems with volatility targeting (Zarattini et al. through March 2025, AdaptiveTrend out of sample 2022 to 2024) still report positive risk adjusted results, and quant funds were the only positive fund category in 2025. True post publication out of sample evidence is scarce.

### Cited Findings
- Arefev (SSRN, posted September 8, 2026, "Time series Momentum in Cryptocurrency: A Published Edge that has Aged, regime dependence and Retail Feasibility (2016 to 2023)") stresses that Liu and Tsyvinski's sample ended in May 2018 before the current retail market structure; citing Grobys et al. (2025; 30 large caps, 2016 to 2023): raw effect 0.90% per week, not significant; 1.74% per week before July 2020; negative and insignificant after July 2020; significantly negative (minus 3.40% per week) on a 2,500 coin value weighted universe ([Arefev, SSRN 7405060](https://papers.ssrn.com/sol3/Delivery.cfm/7405060.pdf?abstractid=7405060&mirid=1)).
- Gbadebo (2026), daily EMA TSMOM on 8 coins: big 2021 gains, negative annual returns in 2022 and 2023 "as trends collapse", modest positive returns in 2024 to 2025, gross of costs ([Gbadebo 2026](https://www.journals.vu.lt/BATP/en/article/download/44540/42590/138419)).
- AdaptiveTrend, out of sample January 2022 to December 2024 with 4 bps fees, slippage and funding: Sharpe 2.41 overall but by regime bull Sharpe 3.42 (68.3% annualized), sideways 1.87 (18.7%), bear minus 0.31 (minus 4.2%) ([arXiv 2602.11708](https://arxiv.org/html/2602.11708v1)). Unrefereed, monthly reoptimized; see red flags above.
- Zarattini et al. sample runs to mid March 2025 and still reports BTC net Sharpe 1.56 from 2015 ([CXO Advisory](https://www.cxoadvisory.com/technical-trading/crypto-asset-trend-following-strategies/); [Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)); an independent replication exists but is paywalled ([Delphic Alpha, The Replicator](https://delphicalpha.substack.com/p/the-replicator-catching-crypto-trends)).
- Concretum finds the intraday "Monday Asia Open" trend effect became "substantially more pronounced" after mid 2020, i.e., not decaying in that specific intraday pattern through 2025 ([Concretum Group](https://concretumgroup.com/seasonality-in-bitcoin-intraday-trend-trading/)).
- Grobys and Shahzad (2026) argue crypto momentum performance metrics based on variance are not informative because of power law tails, so in sample Sharpe ratios may not carry over ([RePEc abstract](https://ideas.repec.org/a/wly/ijfiec/v31y2026i2p2180-2193.html)).
- Liu and Tsyvinski's own results already weakened from the full 2011 to 2018 sample (1 week top minus bottom spread 8.62) to the 2013 onward subsample (4.35) ([NBER w24877](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)).

### Inferences
- What seems to have decayed is the raw, short horizon (1 to 4 week) momentum anomaly measured as a gross long/short factor. What has not clearly decayed, on the available evidence, is slower, daily, volatility targeted trend following whose value is mostly avoiding long bear markets (2018, 2022). That is consistent with the source of the edge being crash avoidance rather than return prediction.
- Range bound years (2022 to 2023 chop, 2025 for BTC) are the stated failure mode; a retail bot should expect multi month flat or losing stretches even if the long run edge is real.
- Nearly all "recent" evidence is either gross, in sample, unrefereed, or produced by a party with a commercial interest; post publication tracking of a fixed rule (for example the Liu and Tsyvinski signal after 2018 or the Zarattini ensemble after March 2025) was not found in accessible form.

### Gaps
- Arefev's own retail feasibility results (fees, slippage, single exchange outcome) could not be read (HTTP 403).
- No accessible study tracks a fixed, pre specified crypto trend rule out of sample from its publication date to 2026.
- Delphic Alpha replication of Zarattini et al. is paywalled; whether it confirmed the results is unknown.

## 6. Practitioner evidence: crypto trend funds, published track records, CTA style results

### Takeaway
Published live track records are thin. Fund category data shows quant/directional crypto funds trailing BTC badly in a strong bull year (2024: about +54% versus BTC +120%) and holding up in a down year (2025: about flat versus BTC minus 6.3% and long only funds minus 15%). The one listed trend ETF (BITC) shows a 1 year loss of 12% to September 2026 and changed strategy in December 2024. Large managers (Man, Grayscale) publish qualitative support and in sample backtests rather than live crypto trend P&L.

### Cited Findings
- 2024: Galaxy VisionTrack Quant Directional Index +53.7%, Composite (130 crypto hedge funds) +40%, Fundamental +40.4%, Market Neutral +18.5%, versus BTC about +120% ([Hedgeweek](https://www.hedgeweek.com/bitcoin-surges-ahead-of-crypto-in-2024/)).
- 2025 (Crypto Fund Research, 84 funds): Algorithmic/Quant average +0.4%, median +3.2%, 15 of 26 funds positive; Multi strategy average minus 2.4%; Long only average minus 15.3%, 0 of 15 positive; Index/Tracker average minus 24.4%; BTC minus 6.3%; 63% of all funds lost money; median since inception Sharpe 1.17, median 12 month max drawdown minus 17.9% across funds ([Crypto Fund Research](https://cryptofundresearch.com/crypto-hedge-fund-performance/)). A search summary also cited a quant category median 12 month max drawdown of minus 8.9% versus minus 39.4% for long only, which the fetched page did not confirm.
- BITC (long/flat on 10 and 20 day EMA since December 3, 2024; 0.85% net expense): NAV 1 year to 9/29/2026 minus 12.28%, 3 year 37.34%, since March 2023 inception 27.99% ([BITC fund site](https://bitcetf.com/)).
- Man Group (December 19, 2024): crypto offers "fertile ground" for trend following; average pairwise coin correlation around 0.6 limits diversification; optimal Sharpe with about 10 to 15 coins for MA crossovers and about 10 for breakouts; explicitly a "simplified model with static, equal risk allocation"; no Sharpe or drawdown figures disclosed ([Man Group](https://www.man.com/insights/in-crypto-we-trend)).
- Grayscale Research publishes the 50 day MA backtest (Sharpe 1.9 versus 1.3, 2012 to July 2023) as a risk management idea, not a live track record ([Grayscale](https://research.grayscale.com/reports/the-trend-is-your-friend-managing-bitcoins-volatility-with-momentum-signals)).
- Concretum reports its crypto trend ensemble has about 7.4% average rolling correlation with the SG Trend Index, i.e., crypto trend is largely a separate return stream from traditional CTA trend ([Concretum substack](https://concretumgroup.substack.com/p/catching-crypto-trends)).

### Inferences
- The live data fits the backtests' shape: trend/quant approaches give up a large share of bull year upside (about 54% versus 120% in 2024) and protect in down years (about flat versus minus 6% to minus 15% in 2025). Over a full cycle that can beat cash comfortably, but beating BTC buy and hold depends on a deep bear market occurring in the window.
- Fund category averages mix trend, market making, arbitrage and other quant styles, so they are only an upper level sanity check, not a measure of pure trend following.
- For a retail operator the most relevant "live" benchmark is BITC: a simple long/flat EMA rule that lost about 12% over the year to September 2026, showing that trend filters can lose money in a choppy year even without leverage.

### Gaps
- No published audited track record of a pure crypto trend following fund or index (for example a "crypto CTA index") was found; VisionTrack index methodology and constituents were not reviewed.
- 2022 and 2023 returns for the VisionTrack Quant Directional Index were not found.
- BTC returns for the same BITC windows were not retrieved, so excess return versus BTC is unknown.
- No live track record found for any perp based trend bot at the $100 to $1000 scale.
