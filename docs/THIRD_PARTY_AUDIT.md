# Third-party audit

Checked 2026-12-20. Licences read from the repositories' LICENSE files (raw.githubusercontent.com)
and PyPI metadata. GitHub API stats (stars, issues) were not reachable from the build environment;
maintenance was judged from PyPI release dates. Category: A dependency · B architectural
inspiration · C reference implementation · D optional future · E rejected.

| Project | URL | License | Purpose | Integration status | Restrictions |
|---|---|---|---|---|---|
| numpy 2.5.5 | https://github.com/numpy/numpy | BSD-3 (+0BSD, MIT, Zlib, CC0 bundled parts) | Numerics | **A** installed | Keep notices if redistributed |
| pandas 3.1.2 | https://github.com/pandas-dev/pandas | BSD-3 | Time series | **A** installed | — |
| pyarrow 26.0.1 | https://github.com/apache/arrow | Apache-2.0 | Parquet | **A** installed | NOTICE file if redistributed |
| DuckDB 2.0.1 | https://github.com/duckdb/duckdb | MIT | SQL over Parquet | **A** installed | — |
| pydantic 2.14.4 | https://github.com/pydantic/pydantic | MIT | Config/metadata models | **A** installed | — |
| plotly 7.2.0 | https://github.com/plotly/plotly.py | MIT | Charts | **A** installed | Report pages load plotly.js from cdn.plot.ly |
| Streamlit 1.68.0 | https://github.com/streamlit/streamlit | Apache-2.0 | Dashboard | **A** installed (extra `ui`) | Usage telemetry disabled in `.streamlit/config.toml` |
| pytest 9.2.0 / ruff 0.17.8 | https://github.com/pytest-dev/pytest · https://github.com/astral-sh/ruff | MIT / MIT | Tests / lint | **A** dev only | — |
| QuantConnect LEAN | https://github.com/QuantConnect/Lean | Apache-2.0 | Event-driven engine; Algorithm Framework (Universe → Alpha → Portfolio Construction → Risk → Execution) | **B** inspiration (no code copied) | C#/.NET engine; too heavy to embed |
| FinRL-X (FinRL-Trading) | https://github.com/AI4Finance-Foundation/FinRL-Trading | Apache-2.0 | Weight-centric strategy→execution contract; layered data/strategy/backtest | **B** inspiration (no code copied) | Includes live-broker (Alpaca) layer — explicitly NOT reproduced |
| FinRL | https://github.com/AI4Finance-Foundation/FinRL | MIT | RL environments (state/action/reward design) | **D** future (M9+) | PyPI `finrl` last release 2024-04; RL out of scope for MVP |
| vectorbt 1.2.2 | https://github.com/polakowo/vectorbt | Apache-2.0 **+ Commons Clause** | Vectorised parameter sweeps, metrics, plots | **C** reference only — not a dependency | Commons Clause forbids "selling" a product whose value derives substantially from it; avoid to keep future options open |
| backtesting.py 0.6.6 | https://github.com/kernc/backtesting.py | AGPL-3.0 | Simple backtester | **E** rejected | AGPL copyleft incompatible with an undecided licence |
| backtrader | https://github.com/mementum/backtrader | GPL-3.0 | Event-driven backtester | **E** rejected | GPL; last PyPI release 2023-04 (unmaintained) |
| NautilusTrader 1.231 | https://github.com/nautechsystems/nautilus_trader | LGPL-3.0 | High-performance event-driven platform | **C** reference (order/fill modelling) | Heavy; live-trading oriented |
| zipline-reloaded 3.2.1 | https://github.com/stefan-jansen/zipline-reloaded | Apache-2.0 | Pipeline API, calendars | **C** reference / **D** | Heavy dependency tree (bundles, calendars) |
| bt 1.4.1 | https://github.com/pmorissette/bt | MIT | Tree-based allocation backtests (used by FinRL-X) | **D** future for multi-asset allocation | — |
| empyrical-reloaded 0.7.3 | https://github.com/stefan-jansen/empyrical-reloaded | Apache-2.0 | Independent metric verification | **A** dev-only (tests) | Pulls scipy, bottleneck, peewee<3.17.4 (dev env only) |
| QuantStats 0.0.86 | https://github.com/ranaroussi/quantstats | Apache-2.0 | Tear sheets | **D** optional report backend | Pre-1.0 API |
| arch 9.0.0 | https://github.com/bashtage/arch | NCSA (BSD-like) | GARCH, bootstrap | **D** for M9 volatility regimes | — |
| statsmodels 0.15.0 | https://github.com/statsmodels/statsmodels | BSD-3 | Cointegration, regressions | **D** for M9 stat-arb | — |
| scikit-learn 1.10.0 | https://github.com/scikit-learn/scikit-learn | BSD-3 | ML baselines | **D** for M9 | — |
| hmmlearn 0.3.3 | https://github.com/hmmlearn/hmmlearn | BSD | HMM regimes | **D** | Last release 2024-10; limited maintenance |
| ruptures 1.1.10 | https://github.com/deepcharles/ruptures | BSD-2 | Change-point detection | **D** | Requires Python <3.14 |
| pandas-ta 0.4.71b0 | https://github.com/twopirllc/pandas-ta | (no SPDX on PyPI) | Indicators | **E** rejected | Beta, unclear licence metadata |
| ta 0.11.0 | https://github.com/bukosabino/ta | MIT | Indicators | **E** not needed | Last release 2023-11 |
| TA-Lib | https://github.com/TA-Lib/ta-lib-python | BSD-2 | Indicators (C library) | **E** not needed | Native build on Windows is painful; our 21 indicators are short and tested |
| yfinance 1.9.0 | https://github.com/ranaroussi/yfinance | Apache-2.0 (library) | Daily history download | **A** optional extra `data` | Library pulls requests, curl_cffi, websockets, protobuf. DATA: Yahoo terms — personal/research use only, no redistribution; unofficial API that can break |
| Stooq | https://stooq.com | Website terms | Free daily history | **D** deferred | Requires an API key since ~March 2026 (pandas-datareader issue #1012) |
| pandera 0.37 | https://github.com/pandera-dev/pandera | MIT | DataFrame schema validation | **D** | Our checks are domain-specific; revisit if schemas multiply |
| MLflow 3.18 | https://github.com/mlflow/mlflow | Apache-2.0 | Experiment tracking | **D** | Our JSONL registry suffices; heavy server stack |

Transitive licences of installed packages: see `uv pip list` / `uv tree`; all are permissive
(MIT/BSD/Apache-2.0/PSF) as of this audit — re-check when adding dependencies.

**Data sources.** Synthetic data, user CSV files, and Yahoo Finance daily history downloaded on
the user's own machine (personal research use). Raw downloaded prices are git-ignored and never
leave that machine; study exports contain derived results only.
