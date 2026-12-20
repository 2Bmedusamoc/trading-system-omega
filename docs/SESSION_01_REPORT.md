# Rapport de session 1 — 20 décembre 2026

> SIMULATION UNIQUEMENT. Aucun résultat ci-dessous n'est une recommandation d'investissement.

## 1. Audit du workspace
- Dossier Windows `C:\Users\radio\CLAUDE PIS` : contenait seulement `appearance.rs` (fichier
  vide, sans lien avec le projet, laissé intact). Aucun projet existant → nouveau projet créé dans
  `TRADING_SYSTEM_OMEGA\`.
- Construction et tests faits dans un conteneur Linux (Python 3.13.18, uv 0.11.32, git, Chrome
  headless) puis copie sur le PC. Le code n'utilise que `pathlib` et des dépendances avec wheels
  Windows ; **il n'a pas encore été exécuté sur Windows**.
- Git : dépôt initialisé, **aucun commit** (pas de demande explicite).
- Limite rencontrée : l'API GitHub n'était pas accessible depuis l'environnement ; licences lues
  directement dans les fichiers LICENSE et sur PyPI, maintenance jugée via les dates de release PyPI.

## 2. Recherche open source
27 paquets et 6 dépôts examinés (détail : `docs/THIRD_PARTY_AUDIT.md`, `docs/RESEARCH_SOURCES.md`).
- **A — dépendances** : numpy, pandas, pyarrow, duckdb, pydantic, plotly, streamlit, pytest, ruff.
- **B — inspiration** : LEAN (séparation Alpha / Risque / Exécution), FinRL-X (contrat par poids cibles).
- **C — référence** : vectorbt (Apache-2.0 + Commons Clause vérifiée → pas de dépendance),
  NautilusTrader, zipline-reloaded, empyrical-reloaded.
- **D — futur** : FinRL, arch, statsmodels, scikit-learn, hmmlearn, ruptures, bt, QuantStats, MLflow, pandera.
- **E — rejetés** : backtesting.py (AGPL), backtrader (GPL, non maintenu), pandas-ta (bêta,
  licence floue), ta (inactif), TA-Lib (build natif Windows).

## 3. Architecture retenue
Voir `docs/ARCHITECTURE.md` et `docs/DECISIONS.md` (11 ADR). Moteur journalier maison :
signal à la clôture t → exécution à l'ouverture t+1 avec coûts hypothétiques ; moteur de risque
indépendant ; Parquet + DuckDB ; registre d'expériences append-only.

## 4. Composants implémentés
`src/trading_system/` : core, config, data, validation, indicators, features, strategies,
portfolio, risk, backtesting, analytics, experiments, reporting, ui, cli. `app.py` (Streamlit,
7 pages). Configs TOML, scripts (étude de robustesse, golden values), CLAUDE.md, 3 règles,
3 skills, 13 documents.

## 5. Tests
- `uv run pytest` → **125 passed** (unitaires, intégration, régression, smoke tests des 7 pages).
- `uv run ruff check .` → OK ; `ruff format --check` → OK.
- Tests de non-fuite : chaque feature (23) et chaque stratégie enregistrée (5) est recalculée
  sur historique tronqué et avec futur perturbé.
- Bug réel trouvé par les tests : pandas 3 stocke les dates en microsecondes ; la détection de
  trous de calendrier était fausse → corrigé.
- Dashboard vérifié en headless (AppTest + captures d'écran Chrome) ; pas encore testé à la main.

## 6. Installation (Windows PowerShell)
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
cd "C:\Users\radio\CLAUDE PIS\TRADING_SYSTEM_OMEGA"
uv python install 3.13
uv sync --all-extras
uv run pytest
```

## 7. Lancement
```powershell
uv run omega sample-data --overwrite
uv run omega backtest --config experiments\configurations\strat001_momentum_baseline.toml
uv run streamlit run app.py      # http://localhost:8501
```

## 8. Limites actuelles
- Mono-actif ; pas de portefeuille multi-stratégies.
- Données réelles : aucune encore (CSV prêt, aucun fournisseur intégré).
- Pas de Deflated Sharpe ni de purged K-fold ; pas de ML, régimes, stat-arb.
- Métriques non vérifiées contre une bibliothèque indépendante (statut TESTED, pas VERIFIED).
- Liquidité modélisée simplement (part du volume de la veille) ; pas de gaps d'ouverture
  intraday ni de dividendes/intérêts sur le cash.
- Rapports HTML : plotly.js chargé depuis le CDN (option `--offline-report` pour l'embarquer).
- Licence du projet non choisie (OPEN-001).

## 9. Prochains jalons (priorité)
1. Importer un jeu de données réel sous licence claire et appliquer `VALIDATION_PROTOCOL.md`
   avec un hold-out gelé.
2. Vérifier les métriques contre empyrical-reloaded.
3. Moteur multi-actifs + limites de concentration.
4. Deflated Sharpe, purged K-fold.
5. Volatilité/régimes (GARCH, HMM, change points), puis stat-arb et ML.

## 10. Statut
| Statut | Éléments |
|---|---|
| Implemented + Tested | Données, validation, indicateurs/features, 2 stratégies + 3 benchmarks, backtester, risque, métriques, registre, walk-forward/sensibilité/bootstrap, rapports, CLI, dashboard |
| Verified | Aucun (pas de vérification indépendante encore) |
| Not implemented | Multi-actifs, ML, régimes, stat-arb, Deflated Sharpe, purged K-fold, fournisseur de données |
| Blocked | Rien de bloquant ; GitHub API indisponible depuis l'environnement (contourné) |

Résultats sur données **synthétiques** (vérification du code seulement) : STRAT-001 −21.7 %
(Sharpe −0.29), STRAT-002 +19.6 % (Sharpe 0.36, IC 95 % bootstrap [−0.48 ; 1.13]),
buy-and-hold −13.8 %. Aucune conclusion possible sur les marchés réels.
