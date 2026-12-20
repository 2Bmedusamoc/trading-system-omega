---
name: strategy-review
description: Review a new or modified Trading System Ω strategy for interface compliance, causality, documentation and test coverage.
---
# Strategy review

- [ ] Subclasses `Strategy`, registered via `@register_strategy`, unique `strategy_id`.
- [ ] `StrategySpec` complete: hypothesis (with source), signal rule, exit rule, limitations.
- [ ] `Params` pydantic model with bounds and cross-field validators; defaults documented as
      illustrative with their origin.
- [ ] `_compute` uses only rolling/trailing operations or a forward-only loop; no `shift(-k)`,
      no centred windows, no full-sample statistics (mean/std/quantiles over the whole series).
- [ ] Weights in [0, 1]; NaN only during warm-up.
- [ ] Unit tests for the signal logic on hand-built series; causality test passes.
- [ ] `docs/strategies/<ID>.md` written; ROADMAP/CHANGELOG updated.
- [ ] First evaluation recorded in the experiment registry, including if negative.
