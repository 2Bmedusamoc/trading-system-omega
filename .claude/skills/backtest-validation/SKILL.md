---
name: backtest-validation
description: Audit a backtest or experiment of Trading System Ω for look-ahead bias, cost realism, overfitting and misleading metrics before any conclusion is written.
---
# Backtest validation checklist

1. **Provenance** — record has dataset_id + fingerprint, config snapshot, software version,
   cost & execution assumptions. Re-run with the same config: results must be identical.
2. **Timeline** — signals computed at close t, fills at open t+1 (check `fills.decision_timestamp`
   < `fills.timestamp`). Run `uv run pytest tests/unit/test_no_lookahead.py`.
3. **Costs** — rerun with costs ×2 and ×0; report how conclusions change.
4. **Benchmarks** — compare with cash, buy-and-hold and simple momentum on the same dates.
5. **Sample size** — count closed trades (< 30 → statistically weak); check `metric_notes`.
6. **Robustness** — `walk_forward_evaluate` on rolling folds; `parameter_sensitivity` on a
   neighbourhood of the illustrative parameters (report dispersion, do not pick the best);
   `block_bootstrap_sharpe` confidence interval.
7. **Test-set hygiene** — was any parameter changed after looking at this period? If yes, the
   period is no longer out-of-sample: say so.
8. **Conclusion** — write it with `ExperimentRegistry.update_conclusion`, wording results as
   simulation evidence with limitations, never as a recommendation.
