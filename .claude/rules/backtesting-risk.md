---
paths: ["src/trading_system/backtesting/**", "src/trading_system/risk/**", "src/trading_system/portfolio/**"]
---
# Rules for the simulator, risk and portfolio
- Preserve the timeline: decision at close t, execution at open t+1; last-bar decisions expire.
- Every cost is a configurable, reported hypothesis (commission, spread, slippage, participation).
- Risk engine may only reduce exposure or halt; it never increases a requested weight.
- Any halt must raise `CircuitBreakerTripped` with a diagnostic dict.
- Invariants: cash >= 0, positions >= 0, equity == cash + positions × price.
- After changing behaviour, run the full suite; if golden regression values change, explain why
  in docs/CHANGELOG.md before regenerating them.
