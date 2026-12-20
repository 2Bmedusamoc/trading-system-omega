# STRAT-001 — Momentum / Trend following (`momentum_trend`) — EXPERIMENTAL

**Hypothesis.** Medium-horizon price trends persist (time-series momentum, Moskowitz–Ooi–Pedersen
2012; moving-average timing, Faber 2007). Being long only in established up-trends may improve
risk-adjusted returns relative to buy-and-hold.

**Data.** Daily close. **Decision.** At each close.

**Signal.** Long `max_weight` if SMA(fast) > SMA(slow) AND (optional) close/close₋ₙ − 1 > 0.
Optional volatility targeting: weight × min(1, target_vol / realised_vol(vol_window)).
**Exit.** Flat as soon as a condition fails at a close. Execution next open.

| Param | Default | Origin |
|---|---|---|
| fast_window | 50 | Common practitioner convention |
| slow_window | 200 | Faber (2007) 10-month ≈ 200-day |
| momentum_window | 126 | ~6-month lookback, TSMOM literature range (1–12 m) |
| use_momentum_filter | true | — |
| vol_target | None | Off by default |

Defaults are **illustrative**, not optimised. **Limitations:** whipsaws in ranges, lag at
reversals, long-only, single instrument. **Status:** experimental; no real-data evaluation yet.
