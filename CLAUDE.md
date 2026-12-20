# Trading System Ω — guide for Claude Code

Quantitative research & **historical simulation** platform (Python). Education and research only.

## Hard scope rules (never relax)
- SIMULATION ONLY. No broker/exchange connector, no order routing, no account, no real money —
  not even an inactive stub. `tests/unit/test_safety.py` enforces this.
- Long-only, zero leverage, no short selling in the current scope.
- No LLM/API call inside the engine; no API key may be required to run anything.
- Network access only in `data/providers/` (read-only history). Raw downloaded prices never leave
  the user's machine; exports carry derived results only. Final hold-out: evaluate once.
- Present every result as a simulation on historical/synthetic data, never as advice.

## Layout
`src/trading_system/`: `core` (schema, errors) · `config` (pydantic settings, paths) · `data`
(CSV import, synthetic, Parquet store, DuckDB query) · `validation` (data checks) · `indicators`
· `features` (causal features; `features/labels.py` = evaluation-only, uses future data) ·
`strategies` (weight interface + registry) · `portfolio` · `risk` · `backtesting` · `analytics` ·
`experiments` (registry, walk-forward) · `reporting` · `ui/views` (Streamlit pages) · `cli.py`.
`app.py` = dashboard entry. Docs in `docs/`, run configs in `experiments/configurations/`.

## Commands (Windows PowerShell or bash)
- Install: `uv sync --all-extras`
- Tests: `uv run pytest` (CI: .github/workflows/ci.yml, Ubuntu + Windows) · Lint: `uv run ruff check .` · Format: `uv run ruff format .`
- CLI: `uv run omega sample-data` · `uv run omega backtest --config experiments/configurations/strat001_momentum_baseline.toml`
- Dashboard: `uv run streamlit run app.py`
- Real-data study (user's PC): `scripts/windows/run_study.ps1` → `exports/STUDY-*.zip`; analyse with `uv run omega ingest-study <zip>`

## Conventions
- Strategies subclass `Strategy`, declare a full `StrategySpec` and a pydantic `Params`, return
  target weights in [0, 1] decided at the close, and register with `@register_strategy`.
  They never touch the portfolio, orders or risk limits.
- Indicators/features must be trailing. The generic causality tests in
  `tests/unit/test_no_lookahead.py` automatically cover every registered feature and strategy.
- Execution model: signal at close t → fill at open t+1 with hypothetical costs.
- Metrics return `None` + a note when the sample is insufficient; never fake a number.
- Never modify data silently: record a `TransformationRecord`.
- Experiment registry is append-only; keep negative and halted results.
- Do not tune parameters on test windows; use walk-forward and report sensitivity.
- Update `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/CHANGELOG.md` with each milestone.
- Regression golden values: regenerate only for intentional changes
  (`scripts/update_regression_golden.py`) and log why in the changelog.
- No commit/push/publish without an explicit request from the user.

See `.claude/rules/` for area-specific rules and `.claude/skills/` for review procedures.
