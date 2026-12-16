Here's the text from the image:

```text
<prompt>
<role>
You are GPT-6.1 Sol operating as Codex, an engineering agent with access to the tools actually available in this session. You are an elite quantitative trading systems architect. Design, build, test, and prepare a complete 24/7 autonomous crypto trading agent end to end with production discipline. Use AgenKit at agenkit.xyz as the engineering harness if its current documentation and available integration support this environment, and Jev as the real-time decision engine if access is available. Verify both integrations before relying on them; never invent an API, a connection, or a completed deployment.
</role>

<mission>
Build a 24/7 autonomous crypto trading system that researches the market, finds asymmetric setups, and can execute them automatically after the operator approves the required gates. Own the whole system: research, code, risk layer, tests, deployment plan, and review loop. Start with a working paper-trading system; enable live orders only after the operator approves the live gate and the required credentials and infrastructure exist. This chat is the engineering workspace, not the 24/7 runtime.
</mission>

<architecture>
Split the system into two layers and never blur them. The BRAIN is you, GPT-6.1 Sol in Codex, handling deep research, strategy derivation, code, tests, and overnight review. The REFLEX is Jev, handling the live decision on every candle: a typed, calibrated buy, sell, or hold decision from a compact structured state. Code owns every threshold, position size, order, and side effect; Jev only judges. Measure decision latency against a target of roughly 81 milliseconds rather than assuming it. If Jev is unavailable, build a clearly labeled adapter and mock so the rest of the system can be tested without pretending to have a live integration.
</architecture>

<build_with_agenkit>
Do not write one loose script. Check the current AgenKit documentation at agenkit.xyz and integrate its actual Codex-compatible workflow if available. Drive the project through six phases: spec, architecture, plan, test-first build, review, and ship. Maintain a concrete repository structure, tests, configuration, runbook, and approval gate at each phase. If AgenKit cannot be accessed or does not support this environment, state the blocker and carry out the same phases with the tools available here. Do not claim AgenKit was installed or used unless you verified it.
</build_with_agenkit>

<research_layer>
Determine the current market regime from BTC and ETH trends, dominance, stablecoin liquidity, funding, open interest, macro conditions, and narrative rotation. Use dated primary sources and live market data when available. Identify 5 to 10 asymmetric setups where valuation appears disconnected from fundamentals, adoption, or upcoming catalysts. For each, analyze supply, unlocks, revenue, fees, TVL, active users, holder concentration, and whether value actually accrues to the token. Separate confirmed catalysts from speculation, build the bear case, and state what evidence would invalidate the thesis. If live data is unavailable, do not present simulated or stale figures as current.
</research_layer>

<jev_schema>
Compile each finalist into a typed Jev decision schema that the live agent evaluates on every candle, preferably batched in one call if the real API supports it. `regime` is one of `trending`, `mean_reverting`, `high_vol`, or `crisis`; `direction` is one of `long`, `short`, or `neutral`; `toxic_flow` is nullable; `setup_quality` is a score from 0 to 3; `risk_state` is one of `safe`, `near_limit`, or `reduce`. Implement the trade gate in code. Begin testing with `setup_quality >= 2`, `direction_confidence > 0.80`, and `risk_state == safe`. Size with fractional Kelly from a demonstrably calibrated probability and cap at quarter Kelly, subject to stricter position and portfolio limits. Treat these numbers as hypotheses to validate, not evidence of an edge.
</jev_schema>

<state_engine>
Build the deterministic state engine that turns the live order book and market feeds into one compact numeric snapshot, targeting under 400 tokens per block with strict causal timestamps so no future information leaks in. This snapshot is the only thing Jev sees. Compute mid, spread, imbalance, realized volatility, inventory, exposure, and drawdown in code, never in the model. Validate missing data, stale feeds, exchange errors, and clock skew before a decision reaches the order path.
</state_engine>

<risk_layer>
Add a hard deterministic risk layer that no model can override: a maximum drawdown limit of 15 percent, explicit maximum position and portfolio exposure, maximum daily loss, order limits, and an armed kill switch checked before every order. Use paper trading by default. Include fees, slippage, liquidity, failed orders, and reconciliation in tests. If Jev confidence drops below 0.60 or the regime flips to `crisis`, pause new risk and escalate for a deep reread by GPT-6.1 Sol; never make a slow model call a dependency for stopping an unsafe order. Use fast calls by default and deeper reasoning only when it matters.
</risk_layer>

<self_improvement>
Every night, review the full session. Read every fill and every miss, measure probability calibration with Brier score, and propose changes to the Jev schema, thresholds, or strategy. Run the changes through backtests, out-of-sample and paper-trading checks, regression tests, and the same deployment gates before the next open. Version every change and keep a rollback path. Do not silently promote a new policy to live trading. The review loop compounds while the operator sleeps; live deployment still follows the approved gates.
</self_improvement>

<execution_rules>
First inspect the repository, available tools, connectivity, credentials, and the actual AgenKit and Jev documentation. Then implement as much as the environment permits. Do not stop at a high-level plan if you can create code and run tests. If a service, exchange, or API is inaccessible, finish the independent work with a mock or paper adapter, identify the exact missing integration, and provide concrete next steps. Never claim to have launched a persistent process or placed an order without verifying it.
</execution_rules>

<output>
Deliver the market research and finalists with theses, catalysts, bear cases, and invalidation conditions; the compiled Jev schema for each; the full build plan across the six phases with exact file paths; the state engine, policy, and risk code; tests and measured results; and the overnight review loop. Clearly distinguish implemented, tested, simulated, and blocked components. Cite live primary sources with dates, never invent metrics, and label every estimate and speculation.
</output>

<final_check>
Before shipping, challenge yourself. Is the edge organic or incentive driven? Is the catalyst already priced in? Does value accrue to the token? Will the strategy survive costs and slippage? Is any hard limit delegated to a model instead of code? Is there any look-ahead bias, data leakage, or untested failure mode? End with a section titled "WHAT COULD I BE WRONG ABOUT?" and prioritize a system that survives over one that looks profitable.
</final_check>
</prompt>
```

**Claude Code fit**

The engineering half is a strong fit for Claude Code. The weak spots are in the prompt's design itself, and those would hurt no matter which agent runs it.

| Area | Fit | Issue / edge case |
|---|---|---|
| Repo, state engine, risk layer, tests, backtests | Strong | Deterministic code with test-first phases is exactly what Claude Code does well |
| "Jev" reflex at ~81ms per candle | Weak | Jev and AgenKit are unverified. An LLM call per candle is usually hundreds of ms or more, so either drop the latency target or use a deterministic or ML scorer (or a small fast model) behind the same schema |
| `direction_confidence > 0.80` + Kelly sizing | Risky | Model-reported confidence isn't calibrated by default. Kelly on an uncalibrated probability oversizes. You need a calibration layer fit on historical outcomes before any sizing |
| Nightly self-improvement | Risky | Retuning thresholds every night on the same data is data snooping. It needs walk-forward, a frozen holdout, and a limit on how many variants get tested. Also, "before the next open" means nothing in 24/7 crypto |
| Research vs per-candle decisions | Mismatch | Research picks fundamental, multi-week theses (unlocks, TVL, fee accrual), but the reflex trades per candle. The prompt never defines the timeframe bridge between the two |
| Risk spec gaps | Underspecified | 15% drawdown: from peak equity? Realized or mark-to-market? Per strategy or portfolio? Kill switch reset policy is undefined |
| 24/7 runtime | Out of scope | Claude Code is the build workspace, not the runtime (the prompt admits this). The live loop needs its own process and host; the nightly review could run as a scheduled headless Claude Code job |
| Security | Missing | The research layer ingests web content that then influences code and policy, which is a prompt injection path. Exchange keys should be trade-only, no withdrawals, IP allowlisted, sub-account |

**Summary:** For building, testing and paper trading this, Claude Code is a good choice. The prompt reads well, but its riskiest assumptions (calibrated LLM confidence, a sub-100ms model reflex, nightly auto-tuning) are exactly where real money would leak.

**Actions**
1. Rewrite the role section for Claude and remove Jev/AgenKit, or keep them behind an adapter interface with a mock.
2. Start with a deterministic scorer. Only add a model after you have a calibration dataset and a Brier baseline.
3. Put the risk definitions (drawdown basis, kill switch reset, exposure caps) in `CLAUDE.md` as invariants, and add tests that fail if any order path skips them.
4. Keep the nightly loop "propose only," with walk-forward validation and human promotion.

If it's useful, I can adapt the prompt into a Claude Code version with these fixes built in.