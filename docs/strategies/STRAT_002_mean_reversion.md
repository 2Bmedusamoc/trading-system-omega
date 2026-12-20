# STRAT-002 — Mean reversion, rolling z-score (`mean_reversion_zscore`) — EXPERIMENTAL

**Hypothesis.** Short-horizon deviations below a rolling statistical reference partially revert
(short-term reversal; Lehmann 1990, Jegadeesh 1990), giving positive expectancy net of costs.

**Signal.** z = (close − SMA(window)) / STD(window) (sample std). Enter long `weight` when
z ≤ entry_z (and, optionally, close > SMA(trend_filter_window)).
**Exit.** z ≥ exit_z, or holding ≥ max_holding_bars. Forward-only state machine.

| Param | Default | Origin |
|---|---|---|
| window | 20 | Bollinger convention |
| entry_z | −2.0 | Bollinger 2σ convention |
| exit_z | 0.0 | Revert to mean |
| max_holding_bars | 20 | Time stop ≈ window |
| trend_filter_window | None | Off |

**Limitations:** no price stop (falling knives), cost-sensitive (frequent trades), single
instrument, z-score magnitude bounded for small windows ((n−1)/√n). **Status:** experimental.
