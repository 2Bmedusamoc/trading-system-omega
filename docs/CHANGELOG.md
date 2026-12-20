# Changelog

## 0.4.1 — 2026-12-20
Fixes found by the first real-data study (see docs/EXPERIMENTS.md, STUDY-01).
- **Bug (blocking):** the risk engine and the engine's fast path compared OHLC without
  tolerance, so Yahoo's adjusted-price float noise (e.g. high=46.68211364746093 <
  close=46.68211364746094, 74 bars over 11 ETFs) halted every backtest: training found no
  valid parameters. One shared check `core.schema.ohlc_coherent` (relative tol 1e-9) is now
  used by the validator, the engine and the risk engine.
- **Bug (silent):** study benchmarks ignored halts and were truncated. A halted benchmark now
  stops the study with an error; training trials record `halted: <reason> at <date>`, folds
  get a `halt_reason` column, and the study log warns when folds fail.
- Launcher and `run_study.ps1` retry `uv sync` with cache/temp in the user folder after the
  "os error 17" (cross-drive move) seen when %LOCALAPPDATA% is redirected.
- Regression tests on noisy adjusted prices (163 tests).

## 0.4.0 — 2026-12-20
- **Windows launcher** `OmegaLauncher.exe` (`launcher/omega_launcher.py`, stdlib only): menu to
  run a study, open the dashboard, update (git pull + uv sync), run the hold-out (confirmation
  required), run tests, open exports, export Pine. Built by GitHub Actions on Windows with
  PyInstaller and attached to the GitHub Release (`.github/workflows/release.yml`). Unsigned.
- **TradingView export** (`omega export-pine`, `src/trading_system/export/`): Pine Script v6
  `strategy()` scripts for STRAT-001, STRAT-002 and simple momentum, with next-open fills
  (`process_orders_on_close=false`), costs folded into `commission_value`, `alert()` messages
  and a simulation disclaimer. No webhooks, no short entries. Generated files in `pine/`.
- `docs/SELF_REVIEW.md`: critique of the requests and of the work.
- 158 tests.

## 0.3.0 — 2026-12-20
- **Real data providers** (`data/providers/`): Yahoo Finance via yfinance (optional extra `data`,
  split+dividend adjusted), CSV folder provider; versioned downloads (`save_download`) never
  overwrite a previous version. Network access is confined to this package (safety test).
- **Walk-forward training** (`experiments/training.py`): grid search on each training window,
  evaluation on the next unseen window, stitched out-of-sample returns, parameter stability,
  every trial recorded.
- **Study pipeline** (`omega study`, `studies/etf_core.toml`): download → validate → dev/hold-out
  split → train → benchmarks → PSR/DSR → export zip of derived results only. Hold-out usage
  logged and protected. `omega ingest-study` to analyse exports.
- `scripts/windows/run_study.ps1`: one-click local run on Windows.
- Hypothetical interest on idle cash (`cash_rate_annual`, default 0).
- Engine fast path for bar validation (~10× faster on multi-asset runs).
- 146 tests.

## 0.2.0 — 2026-12-20
- **Multi-asset engine**: `run_portfolio_backtest` (one strategy per instrument, 1/N or custom
  allocations, per-position concentration cap, portfolio gross-exposure scaling, sells before
  buys, per-instrument calendars with carry-forward valuation). `run_backtest` is now a
  single-instrument wrapper; golden regression values unchanged (behaviour preserved).
- **Statistical significance**: Probabilistic Sharpe Ratio and Deflated Sharpe Ratio
  (Bailey & López de Prado); the registry now records `psr_0`, `dsr` and the number of trials
  on the same dataset fingerprint.
- **Purged K-fold with embargo** for overlapping labels.
- **Independent verification**: core metrics match empyrical-reloaded to 1e-9 (4 seeds).
- CLI: `sample-universe`, `portfolio-backtest`, `backtest --offline-report`.
- GitHub Actions CI: Ubuntu + Windows × Python 3.12/3.13, locked deps, ruff + pytest.
- `docs/LIMITATIONS.md` (project + development-environment limits).
- 139 tests.

## 0.1.0 — 2026-12-20 (first vertical slice)
- Project scaffolding with uv (Python 3.13), pyproject, uv.lock, ruff, pytest.
- Data layer: CSV loader with alias detection and logged transformations; seeded synthetic
  regime-switching generator; Parquet store with JSON provenance, SHA-256 fingerprints,
  tamper detection; DuckDB SQL view.
- Validation: 17 checks (errors vs warnings), never mutates data.
- Indicators (21) and feature registry (23) — all causal; evaluation-only forward labels.
- Strategy interface + registry; STRAT-001 momentum/trend; STRAT-002 z-score mean reversion;
  benchmarks cash / buy-and-hold / simple 12-month momentum.
- Daily backtester (signal at close, fill at next open), hypothetical costs, liquidity cap,
  whole shares, round-trip extraction, provenance.
- Independent risk engine with circuit breakers and diagnostics.
- Metrics with small-sample guards; experiment registry (append-only); walk-forward,
  sensitivity, block-bootstrap; HTML reports; CLI `omega`; Streamlit dashboard.
- 125 tests (unit, integration, regression, dashboard smoke).
- Bug found by tests during development: pandas 3 stores datetimes in µs by default, so
  `DatetimeIndex.asi8` arithmetic assumed ns and missed calendar gaps → fixed with
  `as_unit("ns")`.
- Golden regression values created (`tests/regression/golden_metrics.json`).
