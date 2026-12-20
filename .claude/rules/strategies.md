---
paths: ["src/trading_system/strategies/**"]
---
# Rules for strategy code
- One strategy per module; subclass `Strategy`; complete `StrategySpec` (hypothesis, rules, limitations).
- Output = target weight in [0, 1] per bar, decided at the close. No access to future rows,
  portfolio, fills or risk limits.
- Default parameters must be literature conventions marked ILLUSTRATIVE — never values chosen
  because they maximised a backtest.
- Add a doc in `docs/strategies/` and unit tests; the causality test picks the strategy up
  automatically through the registry.
- Status stays `experimental` until it passes docs/VALIDATION_PROTOCOL.md.
