# Third-party notices

Trading System Ω does not vendor or copy third-party source code. It depends at install time on
the packages listed in `docs/THIRD_PARTY_AUDIT.md` (numpy, pandas, pyarrow, duckdb, pydantic,
plotly, streamlit and their transitive dependencies), each distributed under its own licence
(BSD-3-Clause, MIT, Apache-2.0). If this project is ever redistributed with those packages
bundled (e.g. as an installer), include their LICENSE and NOTICE files (Apache-2.0 §4).

Architectural ideas were studied, not copied, from QuantConnect LEAN (Apache-2.0) and FinRL-X
(Apache-2.0).
