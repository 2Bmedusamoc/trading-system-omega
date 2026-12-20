# Validation protocol

A strategy (or model) moves from EXPERIMENTAL to VALIDATED only after all steps pass on **real
historical data** with documented licence. Synthetic data can test code, never a hypothesis.

## 1. Code-level guarantees (automated, every commit)
- Causality: `tests/unit/test_no_lookahead.py` (truncation + future perturbation) for every
  registered feature and strategy.
- Timeline: fills at the next open after the decision bar; last-bar decisions expire.
- Accounting identities; long-only; cash ≥ 0; risk-engine halts.
- Regression golden metrics on the seeded synthetic dataset.

## 2. Research protocol
1. Write the hypothesis and illustrative parameters **before** running anything; record them.
2. Split chronologically: development period / final hold-out (≥ 30% of history, embargo ≥ the
   longest lookback). The hold-out is run **once**.
3. On the development period: walk-forward folds (rolling, test size ≥ 1 year), report the
   distribution of OOS metrics, not just the mean.
4. Parameter sensitivity on a neighbourhood grid; require stable sign and order of magnitude.
   Never pick the best cell.
5. Costs ×2 stress test; liquidity cap on.
6. Compare with cash, buy-and-hold and simple momentum on identical dates/costs.
7. Uncertainty: block-bootstrap Sharpe CI; ≥ 30 closed trades for trade statistics.
8. Multiple testing: count every variant tried (registry keeps them); apply a deflated Sharpe
   (planned M9) before claiming significance.
9. Record conclusion + limitations in the registry, including negative outcomes.

## 3. Metric conventions
Net-of-cost simple daily returns; annualisation factor 252; Sharpe with ddof=1 and rf=0 unless
configured; Sortino with downside deviation; drawdown on equity; metrics return `None` + note
when the sample is too small (vol/Sharpe < 20 obs; CAGR/Calmar < 126 obs).

## 4. Overlapping labels (ML, future)
Use purged K-fold with embargo (López de Prado 2018) when label horizons overlap; never random
shuffling of time series.
