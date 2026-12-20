# Roadmap & status

Legend: PROPOSED · PLANNED · IMPLEMENTED · TESTED · VERIFIED · BLOCKED · FAILED.
"TESTED" = automated tests pass. "VERIFIED" = additionally reviewed against an independent
reference (none yet).

| Milestone | Content | Status |
|---|---|---|
| M0 Audit & research | Workspace audit, licences, sources, architecture | IMPLEMENTED (docs) |
| M1 Foundation | pyproject/uv.lock, package, config, CLAUDE.md, rules, skills | TESTED |
| M2 Data engine | CSV import, synthetic, validation, Parquet/DuckDB, provenance, fingerprints | TESTED |
| M3 Quant foundation | 21 indicators, 23 features, labels, causality tests | TESTED |
| M4 Strategy engine | Interface, registry, STRAT-001, STRAT-002, 3 benchmarks | TESTED |
| M5 Backtesting | Close→next open, costs, liquidity, cash, positions, fills, equity | TESTED |
| M6 Risk & performance | Risk engine, circuit breakers, metrics, benchmark comparison, HTML report | TESTED |
| M7 Experiments | Registry, config snapshots, fingerprints, walk-forward, sensitivity, bootstrap | TESTED |
| M8 Dashboard | Streamlit 7 pages | TESTED (headless AppTest + screenshots); not yet used by a human |
| M9a Multi-asset engine | Portfolio simulation, concentration & gross limits | TESTED |
| M9b Significance | PSR, DSR, purged K-fold | TESTED |
| M9c Metrics verification | Core metrics vs empyrical-reloaded | VERIFIED (core metrics only) |
| M10 Real data & local training | Providers, walk-forward training, study export/ingest, hold-out guard | TESTED (offline); first real run pending |
| M11 Launcher & TradingView | OmegaLauncher.exe (CI build), Pine v6 export | TESTED (CI / text); human check pending |
| M9 Advanced research (rest) | Regimes, stat-arb, ML | PLANNED |

## Next priorities
Done in 0.2.0: CI, independent metric verification, deflated Sharpe & purged K-fold,
multi-asset engine.

1. **Real data**: import a licensed daily dataset (e.g. an index ETF CSV) and run the full
   VALIDATION_PROTOCOL on STRAT-001/002 with a frozen hold-out.
2. **Independent metric verification**: cross-check metrics against empyrical-reloaded on the
   same equity curves (would move analytics to VERIFIED).
3. **Multi-asset engine**: loop over instruments, portfolio-level gross exposure and
   concentration limits (portfolio is already instrument-keyed).
4. **Deflated Sharpe & purged K-fold** (López de Prado) for multiple-testing awareness.
5. **Volatility & regimes**: GARCH (arch), HMM (hmmlearn), change points (ruptures) as features.
6. **Stat-arb**: cointegration (statsmodels), pairs on multi-asset engine.
7. **ML baselines** (scikit-learn) through the same strategy interface and protocol.
8. CI (GitHub Actions on Windows + Linux) once the repo is under version control remotely.
