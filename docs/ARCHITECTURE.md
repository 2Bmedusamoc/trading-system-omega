# Architecture

```
 CSV / synthetic ──► data (normalise, provenance) ──► validation ──► Parquet store (+ DuckDB SQL view)
                                                                       │
                       indicators ──► features (causal)               ▼
                                         │                 backtesting engine (daily loop)
 strategies (target weight ∈ [0,1] at close t) ────────────►  OPEN t+1: fill pending order
                                                               (spread + slippage + commission,
                                                                liquidity cap, cash cap)
                                         risk engine ◄──────►  CLOSE t: mark-to-market, monitor,
                                  (clip / reject / halt)        review new target → order
                                                                       │
                                                                       ▼
                         analytics (metrics) ──► experiments (registry, walk-forward) ──► reporting / UI
```

## Module responsibilities

| Package | Responsibility |
|---|---|
| `core` | Canonical OHLCV schema, `DatasetMetadata`, `TransformationRecord`, exceptions |
| `config` | Frozen pydantic models: `CostModel`, `ExecutionModel`, `RiskLimits`, `BacktestConfig`; TOML loader; path resolution |
| `data` | CSV loader (alias detection, logged transformations), seeded synthetic generator, `DatasetStore` (raw copy, Parquet, JSON metadata, fingerprints, DuckDB query) |
| `validation` | `validate_ohlcv` → `ValidationReport` (ERROR blocks, WARNING surfaces) |
| `indicators` | Trailing indicators (returns, SMA/EMA, momentum, ROC, vol, ATR, z-score, Bollinger, skew/kurt, correlation, volume) |
| `features` | Named feature registry (decision inputs) and `labels.forward_returns` (evaluation only) |
| `strategies` | `Strategy` ABC, `StrategySpec`, registry; STRAT-001, STRAT-002, benchmarks |
| `portfolio` | `VirtualPortfolio`, `Fill` — cash/positions bookkeeping, long-only |
| `risk` | `RiskEngine` — limit clipping, duplicate-order guard, cash cap, state invariants, drawdown halt, emergency stop, data gate |
| `backtesting` | Daily event loop, round-trip extraction, provenance, benchmark runner |
| `analytics` | Metrics with sample-size guards; comparison table; PSR / Deflated Sharpe |
| `experiments` | Append-only registry; chronological split, walk-forward, sensitivity, block bootstrap |
| `reporting` | Plotly figures; self-contained HTML report |
| `ui` | Streamlit pages (Overview, Data, Strategies, Backtest, Performance, Experiments, System health) |

## Key contracts
- **Strategy → engine:** a `pd.Series` of target weights in [0, 1], one per bar, decided at the
  close (weight-centric contract, cf. FinRL-X; separation Alpha / Risk / Execution, cf. LEAN).
- **Causality:** strategies are evaluated once on the full history for speed; this is valid only
  because every registered strategy and feature passes truncation + future-perturbation tests.
- **Risk:** may reduce exposure or halt, never increase. Limits are frozen config.

## Extension points
New data provider → function returning a canonical frame + `DatasetMetadata` (no core change).
New strategy → subclass + `@register_strategy` (UI, CLI, tests pick it up).
New metric → `analytics/metrics.py`. Multi-asset → `run_portfolio_backtest` (one strategy per
instrument, allocations, concentration and gross-exposure limits; `run_backtest` wraps it).
