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

## STUDY-01 — first real-data study (2026-12-20)

Yahoo Finance daily, split+dividend adjusted, 11 ETFs (SPY QQQ IWM EFA EEM TLT IEF LQD GLD DBC
VNQ), downloaded and run on the owner's PC (Windows 11, Python 3.13). Development period
2006-02-06 → 2022-10-11; 12 walk-forward folds (train 4y / test 1y, embargo 5 days),
out-of-sample 2010-02 → 2022-02. Costs 2 bps commission + 3 bps spread + 3 bps slippage, 1/N
allocation, 25% cap per ETF. **Hold-out 2022-10-12 → 2026-12-18 not touched.**
240 training trials in total (108 + 108 + 24), counted by the DSR.

| Strategy (OOS, stitched) | Total return | CAGR | Vol | Sharpe | Max DD | PSR(0) | DSR (240 trials) |
|---|---|---|---|---|---|---|---|
| buy_and_hold (1/N, benchmark) | +174.7% | 8.8% | 10.3% | 0.88 | −21.7% | 1.00 | — |
| STRAT-001 momentum_trend | +88.2% | 5.4% | 6.3% | 0.87 | −10.3% | 1.00 | 0.27 |
| simple_momentum | +80.7% | 5.1% | 6.7% | 0.77 | −10.3% | 1.00 | 0.17 |
| STRAT-002 mean_reversion_zscore | +23.6% | 1.8% | 6.7% | 0.30 | −18.6% | 0.84 | 0.005 |

**Conclusion (research only).** No strategy beats equal-weight buy-and-hold on return, and
none is statistically significant after accounting for the number of trials (DSR ≪ 0.95).
STRAT-001 matches the benchmark's Sharpe with half the drawdown — essentially a
trend-following exposure filter, not alpha. STRAT-002 is weak on ETFs. Momentum parameters
switch regime around 2016 (fast 20 → 100): moderate stability. Negative result kept.

**Validity note.** The first official run of this study was invalid (engine bug: OHLC
comparisons without tolerance halted every backtest on Yahoo's float-noise bars; the
buy-and-hold benchmark was silently truncated). The numbers above come from a re-run on the
same data with a 1e-9 relative tolerance applied locally — the fix now in the repo (v0.4.1,
`tests/regression/test_real_data_float_noise.py`). A clean re-run with v0.4.1 is pending to
confirm them exactly.
