# Architecture decision records

| ID | Date | Decision | Rationale | Status |
|---|---|---|---|---|
| ADR-001 | 2026-12-20 | Build our own lightweight daily event-driven engine instead of adopting a backtesting framework | vectorbt: Commons Clause; backtesting.py: AGPL; backtrader: GPL + unmaintained; LEAN/Nautilus: heavy and live-trading oriented. A ~300-line engine we fully test is cheaper to trust than to adapt | Accepted |
| ADR-002 | 2026-12-20 | Weight-centric strategy contract (target weight ∈ [0,1] decided at close) | Inspired by FinRL-X and LEAN's Alpha/Risk/Execution separation; keeps strategies unable to touch portfolio, orders or limits | Accepted |
| ADR-003 | 2026-12-20 | Execution at next open with hypothetical half-spread + slippage + commission; liquidity cap on decision-bar volume; whole shares by default | Removes look-ahead between signal and fill; every cost visible and configurable | Accepted |
| ADR-004 | 2026-12-20 | Parquet as the only data store, DuckDB as query engine over it, JSON for metadata | One copy of the data; human-readable provenance; SQL when needed; no server | Accepted |
| ADR-005 | 2026-12-20 | Vectorised strategy evaluation on full history, guarded by generic causality tests (truncation + future perturbation) | Speed of vectorised code with the safety of an event loop | Accepted |
| ADR-006 | 2026-12-20 | Indicators implemented in-house (pandas) rather than TA-Lib / pandas-ta | Short formulas, precise causality control, no native build on Windows, licence clarity | Accepted |
| ADR-007 | 2026-12-20 | Append-only JSONL experiment registry instead of MLflow | Zero infrastructure; keeps negative results; MLflow remains an option (D) | Accepted |
| ADR-008 | 2026-12-20 | uv + pyproject + uv.lock; Python 3.12–3.13 | Reproducible env on Windows without touching global Python | Accepted |
| ADR-009 | 2026-12-20 | No broker connector, not even an inactive stub; enforced by a test | Project scope; makes real execution technically impossible | Accepted |
| ADR-010 | 2026-12-20 | Metrics return `None` + reason under minimum sample sizes | Avoid misleading numbers | Accepted |
| ADR-011 | 2026-12-20 | No Claude Code hooks yet | No repetitive check yet justifies one; `uv run pytest` + `ruff` are fast enough to run manually. Revisit if CI is added | Accepted |
| ADR-012 | 2026-12-20 | Single-asset engine generalised to multi-asset; single-asset API kept as wrapper | One code path to test; golden values prove equivalence | Accepted |
| ADR-013 | 2026-12-20 | PSR/DSR implemented in-house with stdlib `NormalDist` | Short closed-form formulas; avoids SciPy as a runtime dependency | Accepted |
| ADR-014 | 2026-12-20 | empyrical-reloaded as a *dev-only* verification dependency | Independent reference for metrics without coupling runtime to it | Accepted |
| ADR-015 | 2026-12-20 | Versioned experiment records (JSON) in git, Parquet/HTML artefacts ignored | Negative results preserved in history; artefacts reproducible | Accepted |
| ADR-016 | 2026-12-20 | Network access only in `data/providers/` (read-only history downloads) | Keeps the engine offline and order-incapable; enforced by test | Accepted |
| ADR-017 | 2026-12-20 | Yahoo (yfinance) as first real-data source, run on the user's PC; exports contain derived results only | Free, long histories, adjusted prices; Yahoo terms = personal use, so no raw-data redistribution | Accepted |
| ADR-018 | 2026-12-20 | Final hold-out (last 20%) evaluated at most once per study config, logged | Preserves an independent test despite iterative improvement | Accepted |
| ADR-019 | 2026-12-20 | Stooq not integrated | Requires an API key since 2026 (pandas-datareader issue #1012) | Deferred |
| ADR-020 | 2026-12-20 | Launcher .exe is a thin stdlib menu around `uv` + git, built by GitHub Actions with PyInstaller | Small, auditable, updates via `git pull`; bundling the whole stack would be ~300 MB and opaque | Accepted |
| ADR-021 | 2026-12-20 | TradingView integration = Pine Script v6 export for analysis and `alert()` only; no webhook | Webhook → broker would be real automated trading (out of scope, ADR-009) | Accepted |
| OPEN-002 | 2026-12-20 | Second real-data source for cross-checking Yahoo | Needed to verify data quality (e.g. Tiingo/EODHD with key, or broker CSV exports) | Open |
| OPEN-001 | 2026-12-20 | Project licence | Not chosen (owner's decision). Until chosen, avoid copyleft and Commons-Clause dependencies | Open |
