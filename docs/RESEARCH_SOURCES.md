# Research source register

All consulted on 2026-12-20. External content was treated as untrusted data. Repositories and PyPI metadata were fetched live; academic references (papers/books) are cited from reference knowledge and were not re-downloaded — verify DOIs before formal citation.

| Source | URL | Nature | Contribution | Parts studied | Reliability | Limits | Decision |
|---|---|---|---|---|---|---|---|
| QuantConnect LEAN | https://github.com/QuantConnect/Lean · https://www.quantconnect.com/docs/ | Open-source engine (C#) | Separation Alpha / Portfolio construction / Risk / Execution; event-driven bar loop; fill models with slippage | README, LICENSE, Algorithm Framework concepts | High (industrial, widely used) | .NET; cloud-oriented | B: modules `strategies` / `risk` / `backtesting` mirror the separation |
| FinRL-X / FinRL-Trading | https://github.com/AI4Finance-Foundation/FinRL-Trading · arXiv:2603.21330 | Repo + paper | Weight-centric interface (target weights as sole contract), Pydantic settings, layered repo | README, architecture table, repo layout, LICENSE | Medium-high (academic, active) | Includes live broker layer | B: our `Strategy.target_weights` contract; broker layer excluded |
| FinRL | https://github.com/AI4Finance-Foundation/FinRL | Repo | RL environment design | LICENSE, README | Medium | PyPI release 2024 | D |
| vectorbt | https://github.com/polakowo/vectorbt · https://vectorbt.dev/ | Library | Vectorised sweeps, metrics catalogue | LICENSE.md (Commons Clause verified) | High technically | Licence restriction | C |
| DuckDB docs | https://duckdb.org/docs/ | Docs | `read_parquet`, views over files | Parquet integration | High | — | A |
| Streamlit docs | https://docs.streamlit.io/ | Docs | `st.navigation`/`st.Page` multipage, `AppTest` headless testing | API | High | — | A |
| PyPI JSON API | https://pypi.org/pypi/<pkg>/json | Registry metadata | Versions, licences, Python support, release dates for 27 packages | — | High | Licence fields sometimes empty | Used for TECH_STACK & audit |
| Moskowitz, Ooi, Pedersen (2012) "Time Series Momentum", J. Financial Economics 104(2) | https://doi.org/10.1016/j.jfineco.2011.11.003 | Academic paper | Hypothesis of STRAT-001 | Concept | High (peer-reviewed) | Futures, multi-asset, pre-2010 | Hypothesis source |
| Faber (2007) "A Quantitative Approach to Tactical Asset Allocation" | https://doi.org/10.2139/ssrn.962461 | Working paper | Moving-average trend filter convention | Concept | Medium | Published-in-sample risk | Illustrative 200-day convention |
| Bollinger, J. (2001) *Bollinger on Bollinger Bands* | — (book) | Book | 20-period / 2σ convention for STRAT-002 | Concept | Practitioner | Not a statistical test | Illustrative defaults |
| Lehmann (1990); Jegadeesh (1990) short-term reversal | https://doi.org/10.2307/2937816 · https://doi.org/10.1111/j.1540-6261.1990.tb05110.x | Academic papers | Hypothesis of STRAT-002 | Concept | High | Cross-sectional, pre-cost | Hypothesis source |
| López de Prado (2018) *Advances in Financial Machine Learning* | — (book) | Book | Purging/embargo, walk-forward, backtest overfitting | Methodology | High | — | Embargo implemented; purged K-fold planned |
| Bailey & López de Prado (2014) "The Deflated Sharpe Ratio" | https://doi.org/10.3905/jpm.2014.40.5.094 | Paper | Multiple-testing correction for Sharpe | Methodology | High | — | Planned (M9) |
| Wilder (1978) *New Concepts in Technical Trading Systems* | — (book) | Book | ATR definition & Wilder smoothing | Formula | Standard | — | Implemented |
