# Entraîner le bot sur ton PC et renvoyer les résultats

> SIMULATION UNIQUEMENT — aucune transaction réelle. « Entraîner » = choisir les paramètres
> des stratégies sur le passé (walk-forward), puis les juger sur la période suivante jamais vue.

## 1. Récupérer / mettre à jour le projet
```powershell
cd "C:\Users\radio\CLAUDE PIS"
git clone https://github.com/2Bmedusamoc/trading-system-omega   # la 1re fois
cd trading-system-omega
git pull                                                          # les fois suivantes
```

## 2. Lancer l'étude (un seul script)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\run_study.ps1
```
Le script installe `uv` si besoin, installe les dépendances verrouillées dans `.venv`,
télécharge l'historique journalier réel des ETF de `studies\etf_core.toml` (Yahoo Finance,
usage personnel/recherche), entraîne les stratégies en walk-forward et crée
`exports\STUDY-<date>-<id>.zip`. L'Explorateur s'ouvre sur le fichier.

Durée typique : quelques minutes. Les données brutes restent sur ton PC (`data\`, ignoré par git).

## 3. Me renvoyer le résultat
Glisse le fichier `STUDY-….zip` dans la conversation du projet. Il contient uniquement des
résultats dérivés : métriques hors échantillon, paramètres choisis par fold, tous les essais,
courbes normalisées, manifeste des données (empreintes, dates, contrôles qualité), journal.
Aucun prix brut — conforme aux conditions d'utilisation de Yahoo.

De mon côté : `omega ingest-study <zip>` puis analyse et améliorations poussées sur GitHub.
Tu refais `git pull` et relances l'étude : c'est la boucle d'amélioration.

## 4. La période de « hold-out » (test final)
Les 20 % les plus récents de l'historique ne servent JAMAIS à l'entraînement. Quand une
version te paraît mûre, lance une seule fois :
```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\run_study.ps1 -Holdout
```
Chaque usage est journalisé ; une 2e évaluation de la même configuration est refusée, car le
test ne serait plus indépendant.

## Options
- Autres actifs : copie `studies\etf_core.toml`, change `tickers` et `name`, puis
  `-Config studies\mon_etude.toml`.
- Tes propres CSV (broker, autre fournisseur) : mets `TICKER.csv` dans `data\inbox\` et
  `provider = "csv_folder"`.
- Sans réseau : `-NoRefresh` réutilise les données déjà téléchargées.

## Lancer tout avec l'exécutable
Télécharge `OmegaLauncher.exe` depuis
https://github.com/2Bmedusamoc/trading-system-omega/releases/latest et place-le dans
`C:\Users\radio\CLAUDE PIS\` (à côté du dossier `trading-system-omega`) ou dans ce dossier.
Double-clic → menu (1 étude, 2 dashboard, 3 mise à jour, 4 hold-out, 5 tests, 6 exports,
7 export TradingView). Windows affichera un avertissement SmartScreen car l'exe n'est pas signé :
« Informations complémentaires » → « Exécuter quand même ».

## TradingView (analyse et alertes seulement)
Menu 7 (ou `uv run omega export-pine --all`) écrit `pine\omega_*.pine`. Dans TradingView :
Pine Editor → coller le fichier → « Ajouter au graphique » → onglet Strategy Tester.
Ne relie jamais les alertes à un broker par webhook : ce serait du trading réel automatisé.
