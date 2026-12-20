# Limitations register

Updated 2026-12-20 (v0.4.1). Two kinds: limits of the **project** (what the software does not
do or does approximately) and limits met by the **AI-assisted development environment**
(what Claude could not do or verify while building it).

## A. Project limitations

| # | Limitation | Impact | Mitigation / next step |
|---|---|---|---|
| P1 | First real study done (STUDY-01): no strategy beats 1/N buy-and-hold, none significant (DSR ≤ 0.27) | Current strategies have no demonstrated edge | New hypotheses must be pre-registered and counted in the DSR; hold-out kept for one final candidate |
| P1a | CI only uses clean synthetic data, so the OHLC float-noise bug reached the first real run | Real-data quirks can slip through | Regression test added; consider a small licensed real sample in CI |
| P1b | Single real-data source (Yahoo, unofficial API, personal use) | Data errors cannot be cross-checked; API may break | Second source (OPEN-002); data validation flags anomalies |
| P1c | ETF universe = ETFs that still exist today | Mild survivorship bias | Add delisted funds via CSV when available |
| P2 | Daily bars only; execution at next open | No intraday logic, no limit/stop orders | Acceptable for current research scope |
| P3 | Cost model is linear (bps) | Market impact for large orders under-estimated | Square-root impact model (future) |
| P4 | Liquidity = fraction of previous bar volume | Ignores intraday liquidity profile, auctions | Documented assumption |
| P5 | Taxes, borrow and FX not modelled; dividends only via adjusted prices; cash interest is a flat hypothetical rate | Results are pre-tax; non-USD investors bear FX risk | Yahoo adjusted prices include dividends; `cash_rate_annual` available; T-bill series planned |
| P6 | Long-only, no leverage (by design) | Cannot study long/short stat-arb yet | Out of scope until explicitly decided |
| P7 | Multi-asset: one strategy applied per instrument with fixed allocations | No cross-sectional ranking or optimiser | bt / Riskfolio-Lib evaluation (D) |
| P8 | Survivorship bias not handled (no delisting data model) | Universe backtests flatter results | Point-in-time universe files |
| P9 | Corporate actions only detected heuristically (extreme returns) | Unadjusted splits could pass as warnings | Require `adjustment` metadata on import |
| P10 | DSR counts trials per dataset fingerprint in the local registry only | Trials run elsewhere or deleted are not counted | Keep one registry; never delete records |
| P11 | Metrics verified vs empyrical for Sharpe/Sortino/vol/CAGR/MDD/Calmar/total return only | Trade statistics (win rate, PF, expectancy) not independently verified | Cross-check vs another engine |
| P12 | Dashboard tested headless (AppTest + screenshots), not by a human | UX issues possible | Use it and report friction |
| P13 | Single-process, in-memory | Large universes (thousands of assets, minute data) will be slow | DuckDB-based pipelines if needed |
| P14 | ML / regimes / stat-arb not implemented | — | ROADMAP M9 |
| P15 | Project licence not chosen | Redistribution unclear | Owner decision (OPEN-001) |
| P16 | Pine scripts generated but never compiled in TradingView; STRAT-001 `vol_target` not translated | Script may need small fixes; TradingView results differ from Omega (sizing, cost model, one symbol) | Owner pastes into Pine Editor and reports errors |
| P17 | `OmegaLauncher.exe` unsigned, needs git + internet for first setup | SmartScreen warning; no offline install | Code-signing certificate (cost) if ever distributed |
| P18 | TradingView alerts are visual only by design | No automation | Intentional: broker webhooks would be real trading (ADR-009) |

## B. Limits met during AI-assisted development

| # | Limit | Consequence | Workaround used |
|---|---|---|---|
| E1 | The Claude session cannot create GitHub repositories | Owner had to create `trading-system-omega` manually | Repository attached after creation |
| E2 | GitHub API limited to attached repos | Stars, issues, release history of LEAN/vectorbt/etc. not queried | Licences read from LICENSE files; maintenance from PyPI release dates |
| E3 | Network allow-list (e.g. cdn.plot.ly, Yahoo and most market-data sites blocked in the build sandbox) | Claude cannot download market data itself | Downloads run on the user's PC (`run_study.ps1` / Remote Control); exports come back as zips |
| E4 | Build sandbox is Linux; no Windows runtime | Windows could not be tested locally | Resolved: GitHub Actions runs the full suite on `windows-latest` (Python 3.12 & 3.13) — green on 2026-12-20 |
| E5 | Remote copy to the PC cannot write into `.claude/` folders | Rules/skills had to be extracted from the zip manually | Now delivered via the GitHub repo (`git clone`) |
| E6 | Claude memory is off for this project | No recall between sessions other than files | CLAUDE.md, docs/ and this register are the memory |
| E7 | Sandbox files expire after ~30 days | Unpushed work would be lost | Everything is pushed to GitHub |
| E8 | Academic papers cited from reference knowledge | DOIs not re-verified online | Verify before formal citation |
| E9 | No human interaction with the dashboard | Only automated checks | Owner review needed |
| E10 | Releases and tag pushes are refused for this Claude session | The .exe is built (workflow artifact) but cannot be published as a Release by Claude | Owner publishes a Release in the GitHub UI; the workflow then attaches the exe |
| E11 | uv fails with "os error 17" when started from the sandboxed Claude app (redirected %LOCALAPPDATA%) | First study run on the PC failed at install | Automatic retry with cache/temp in the user folder |
