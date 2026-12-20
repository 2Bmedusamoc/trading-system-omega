# Auto-critique (v0.4.0, 2026-12-20)

> SIMULATION UNIQUEMENT — aucune transaction réelle. Ce document critique honnêtement les
> demandes du propriétaire et le travail fait par Claude. À relire à chaque version.

## A. Critique des demandes

| Demande | Ce qui est juste | Risque / réserve | Décision |
|---|---|---|---|
| « Tout lancer via un .exe » | Un double-clic est plus simple que PowerShell | Un .exe non signé déclenche SmartScreen ; un .exe qui embarque tout Python + pandas + Streamlit pèserait ~300 Mo et serait plus dur à mettre à jour ; un .exe téléchargé est un vecteur classique de malware | `OmegaLauncher.exe` = petit menu (stdlib seule) qui pilote `uv` et le dépôt git ; construit par GitHub Actions à partir du code public, donc vérifiable ; les mises à jour passent par `git pull`, pas par un nouvel .exe |
| « Utiliser le bot sur TradingView » | TradingView est excellent pour visualiser, comparer et recevoir des alertes | Relier des alertes TradingView à un broker (webhook) = trading réel automatisé, hors périmètre ; le Strategy Tester de TradingView a son propre modèle (frais en %, sizing en % du capital, un seul symbole) et ne donnera pas exactement les mêmes chiffres | Export Pine Script v6 pour **analyse et alertes visuelles** seulement ; aucun webhook ; écarts documentés dans chaque fichier |
| « Entraîner le logiciel sur mon PC puis te renvoyer les données » | Bonne séparation : les données Yahoo restent chez toi, seuls des résultats dérivés reviennent | « Entraîner » ne veut pas dire « apprendre à gagner » : c'est choisir des paramètres sur le passé. Chaque aller-retour « j'améliore → je re-teste » sur les mêmes données augmente le risque de sur-apprentissage | Walk-forward, DSR qui compte tous les essais, hold-out final utilisable une seule fois et journalisé |
| « Données réelles au maximum » | Indispensable : rien n'est concluant sur données synthétiques | Une seule source (Yahoo, API non officielle, usage personnel) ; univers d'ETF survivants | Validation de données systématique ; 2e source à décider (OPEN-002) |
| « Résoudre toutes les limites » | Bon réflexe de suivi | Certaines limites sont voulues (pas de levier, pas de vente à découvert, pas de broker) et ne doivent pas être « résolues » | Registre `LIMITATIONS.md` qui distingue limites voulues et limites à traiter |
| « Toutes les autorisations » | Permet d'avancer sans attendre | Plus d'accès = plus de risque d'erreur non vue ; je ne m'en sers pas pour les actions irréversibles | Commits/push sur le dépôt uniquement ; rien n'est supprimé ; pas de secrets |

## B. Critique de mon propre travail

1. **La CI ne testait que des données synthétiques « propres ».** Résultat : la première étude
   réelle (STUDY-01) a été invalidée par un bug d'arrondi (comparaisons OHLC sans tolérance)
   et un benchmark tronqué sans alerte. Corrigé en v0.4.1 avec tests de régression ; leçon :
   tester sur des données réelles bruitées et faire échouer bruyamment plutôt que silencieusement.
   Résultat réel corrigé : aucune stratégie ne bat le buy-and-hold, aucune n'est significative.
2. **Moteur maison.** Bien testé (158 tests, causalité, golden values, métriques vérifiées contre
   empyrical), mais jamais comparé trade par trade à un moteur tiers.
3. **Pine Script non compilé.** Le bac à sable n'a pas accès à TradingView : les trois scripts
   sont générés et testés textuellement, mais doivent être collés dans le Pine Editor pour
   vérifier qu'ils compilent. La volatilité cible de STRAT-001 n'est pas traduite.
4. **Launcher .exe non testé à la main.** Il est construit par CI sur Windows ; seul un essai
   réel sur le PC confirmera l'expérience (SmartScreen, chemins avec espaces, installation d'uv).
5. **Stratégies classiques.** Momentum et retour à la moyenne sont des bases connues ; il serait
   surprenant qu'elles battent nettement un buy-and-hold après coûts sur des ETF liquides. Un
   résultat négatif est probable et sera conservé.
6. **Grilles petites mais multiples.** 9 + 9 + 2 combinaisons × plusieurs plis = des dizaines
   d'essais. Le DSR en tient compte, mais seulement pour les essais enregistrés localement.
7. **Coûts linéaires.** Corrects pour de petits montants sur des ETF liquides, optimistes sinon.
8. **Rythme.** Beaucoup de fonctionnalités en une journée : le code est testé mais n'a pas été
   relu par un humain. Une revue humaine reste nécessaire avant toute conclusion.

## C. Ce qui changerait mon avis
- Une stratégie dont le Sharpe hors échantillon reste positif sur la majorité des plis, avec un
  DSR > 0,95 et un hold-out cohérent, sur au moins deux sources de données.
- À l'inverse, un hold-out nettement pire que le walk-forward signalerait du sur-apprentissage.
