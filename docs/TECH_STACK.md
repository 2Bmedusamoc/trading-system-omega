# Technology stack (verified 2026-12-20 on PyPI)

| Package | Locked version | Licence | Why |
|---|---|---|---|
| Python | 3.12–3.13 (dev: 3.13.18) | PSF | Upper bound <3.14 until all deps publish wheels |
| numpy | 2.5.5 | BSD-3 | Numerics |
| pandas | 3.1.2 | BSD-3 | Time series. Note: pandas 3 datetime units vary (`as_unit("ns")` before `asi8`) |
| pyarrow | 26.0.1 | Apache-2.0 | Parquet I/O |
| duckdb | 2.0.1 | MIT | SQL over Parquet (no second copy) |
| pydantic | 2.14.4 | MIT | Validated, frozen config & metadata models |
| plotly | 7.2.0 | MIT | Interactive charts (report + UI) |
| streamlit (extra `ui`) | 1.68.0 | Apache-2.0 | Local dashboard |
| pytest (dev) | 9.2.0 | MIT | Tests |
| ruff (dev) | 0.17.8 | MIT | Lint + format |
| empyrical-reloaded (dev) | 0.7.3 | Apache-2.0 | Independent metric verification in tests |
| uv | 0.11.x | MIT/Apache-2.0 | Env, Python and lockfile management (`uv.lock`) |

Deliberately **not** installed yet (no current need): SciPy, statsmodels, scikit-learn, arch,
hmmlearn, ruptures, MLflow — see THIRD_PARTY_AUDIT.md (category D) and ROADMAP M9.
TOML configs use the standard library `tomllib` (no extra dependency).
