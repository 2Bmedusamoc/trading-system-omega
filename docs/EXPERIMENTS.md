# Experiment log (summary)

Full records: `experiments/results/registry.jsonl`. All results below are on the **synthetic**
dataset `SYNTH_DAILY` (seed 42, 1,500 bars, fingerprint `165ea47c…`). They validate the code
path only and carry **no information about real markets**. Costs: 5 bps commission, 5 bps
spread, 5 bps slippage (hypothetical).

| Strategy | Total return | Sharpe | Max DD | Trades | Buy & hold (same period) | Conclusion |
|---|---|---|---|---|---|---|
| STRAT-001 momentum_trend (50/200/126) | −21.7% | −0.29 | −34.7% | 16 | −13.8% (Sharpe −0.02) | Underperforms; 3/4 walk-forward folds negative; negative across whole 3×3 grid |
| STRAT-002 mean_reversion_zscore (20, −2, 0) | +19.6% | 0.36 | −17.6% | 28 | −13.8% | Bootstrap 95% CI of Sharpe [−0.48, 1.13] includes 0; result sensitive to window/threshold; generator contains mean-reverting regimes by construction |

| STRAT-001 on 3-asset synthetic universe (1/N, cap 40%) | −18.8% | −0.45 | −29.1% | 57 | −9.0% (equal-weight) | PSR(0) 0.14 |
| STRAT-002 on 3-asset synthetic universe (1/N, cap 40%) | +8.8% | 0.28 | −12.7% | 86 | −9.0% (equal-weight) | PSR(0) 0.75 → DSR 0.51 after 2 trials on this universe: not significant |

Robustness detail (walk-forward, 3×3 sensitivity, cost ×0/×1/×2, bootstrap):
`reports/baseline_study/summary.md` (regenerate with `uv run python scripts/baseline_study.py`).

Negative results are kept on purpose.
