# Projet final MLOps – Votre application d'IA, de l'idée à la production (sujet libre)

> **Cours :** MLOps Fundamentals ·
> **Niveau :** Avancé ·
> **Travail :** en groupe de 2 ou 3 personnes ·
> **Durée :** fixée par le formateur (environ 25 à 35 h de travail par personne)
> **Prérequis :** l'ensemble de la formation (dépôt <https://github.com/mheni/MLOPS>) : Labs des Jours 3 à 5 (Git, environnements, pre-commit, EDA, pipeline ML, DVC, MLflow, Airflow) et Ateliers 04 à 09 des Jours 6 à 10 (Docker, Docker Compose, Kubernetes, registre MLflow et CI/CD, surveillance et dérive, entraînement continu)
> **Sujet :** **libre**, validé par le formateur ; quatre idées détaillées sont proposées (Télécom, Commerce, Santé, Industrie)
> **Plateformes :** 🪟 **Windows** (Docker Desktop + Kubernetes, PowerShell) ou 🐧 **Ubuntu** (Docker Engine + minikube, bash), au choix du groupe
> 
> **Droits d'auteur :** © 2026 Dr. Ing. Maher HENI. Tous droits réservés. Toute modification ou diffusion de cet énoncé est soumise à l'autorisation écrite de l'auteur.

---

## Table des matières

- [1. Le principe du projet](#1-le-principe-du-projet)
- [2. Choisir son sujet](#2-choisir-son-sujet)
- [3. Quatre idées de sujets](#3-quatre-idées-de-sujets)
- [4. Technologies à utiliser](#4-technologies-à-utiliser)
- [5. Architecture de référence](#5-architecture-de-référence)
- [6. Travail demandé, phase par phase](#6-travail-demandé-phase-par-phase)
- [7. Exigences transverses](#7-exigences-transverses)
- [8. Scénario de démonstration imposé](#8-scénario-de-démonstration-imposé)
- [9. Pièges à éviter](#9-pièges-à-éviter)
- [10. Livrables](#10-livrables)
- [11. Organisation et calendrier](#11-organisation-et-calendrier)
- [12. Grille d'évaluation](#12-grille-dévaluation)
- [13. Bonus](#13-bonus)
- [Annexe A. Fiche de cadrage](#annexe-a-fiche-de-cadrage)
- [Annexe B. Correspondance avec la formation](#annexe-b-correspondance-avec-la-formation)
- [Annexe C. Liste de contrôle avant la remise](#annexe-c-liste-de-contrôle-avant-la-remise)

---

## 1. Le principe du projet

Pendant la formation, vous avez construit, atelier après atelier, la chaîne MLOps complète autour d'un problème volontairement simple (les fleurs Iris) : données versionnées, expériences suivies, modèle enregistré, application conteneurisée, déploiement sur Kubernetes, CI/CD, surveillance, détection de la dérive et entraînement continu.

Le projet consiste à **refaire cette chaîne sur un problème réel de votre choix**, dans le domaine qui vous intéresse, et à la faire fonctionner **de bout en bout** :

> Un utilisateur obtient une prédiction → le modèle servi est celui désigné par le registre MLflow → l'application est déployée sur Kubernetes par la CI/CD → elle est surveillée → quand les données changent, une alerte déclenche un réentraînement contrôlé → le nouveau modèle remplace l'ancien seulement s'il est meilleur.

**Règle de cohérence :** toutes les briques appartiennent à **une seule application** et sont **reliées entre elles**. Une brique isolée (un tableau de bord qui ne surveille rien, un workflow qui ne déploie rien, un modèle chargé depuis un fichier local au lieu du registre) ne rapporte pas de points.

Le code des ateliers est votre point de départ : vous pouvez le réutiliser librement. Le dossier **`jour10/mlops-ct-lab`** (Atelier 09) contient la chaîne la plus complète ; c'est le meilleur point de départ. **L'essentiel de la note porte sur l'adaptation à votre problème** et sur la **justification chiffrée** de vos choix (métriques, seuils, garde-fous).

---

## 2. Choisir son sujet

### 2.1 Conditions à respecter

Votre sujet est **libre**, à condition que le jeu de données :

| Condition | Pourquoi |
|---|---|
| Soit **tabulaire** et permette un apprentissage **supervisé** (classification ou régression) | C'est le type de problème traité pendant la formation |
| Contienne **au moins 2 000 lignes** (idéalement plus de 5 000) et **au moins 5 variables** | Il faut pouvoir réserver un flux de production simulé et mesurer une dérive |
| Soit **public**, avec une licence qui autorise l'usage pédagogique (citée dans le README) | Pas de données de votre entreprise ni de données personnelles réelles |
| Permette d'**imaginer une dérive réaliste** et un **retour de vérité terrain** | Ce sont les Phases 6 et 7 |
| Ait un **intérêt métier** que vous savez expliquer | La soutenance commence par le besoin, pas par la technique |

### 2.2 Validation

Chaque groupe remplit la **fiche de cadrage** (Annexe A) et la fait valider par le formateur **avant de commencer le développement** (jalon J1). Un sujet trop facile (précision proche de 100 % sans effort), trop petit ou sans scénario de dérive crédible sera refusé ou à revoir.

---

## 3. Quatre idées de sujets

Ces quatre idées sont **des exemples**, choisis pour leurs données publiques et leurs scénarios réalistes. Vous pouvez en prendre une telle quelle, l'adapter, ou proposer un autre domaine (finance, assurance, énergie, agriculture, transport, éducation…).

### Idée A – Télécom : prévoir le départ des clients (churn)

| Élément | Proposition |
|---|---|
| **Besoin métier** | Un opérateur veut repérer les clients sur le point de partir pour leur proposer une offre de fidélisation avant qu'ils résilient |
| **Données** | *Telco Customer Churn* (IBM, disponible sur Kaggle, OpenML et Hugging Face) : 7 043 clients, 21 colonnes (contrat, services, facturation, ancienneté) |
| **Cible** | `Churn` (oui / non) : environ 26,5 % de départs, classes déséquilibrées |
| **Métriques** | Rappel sur la classe « départ » (un client perdu coûte cher), précision, F1, PR-AUC ; **seuil de décision** choisi et justifié |
| **Scénario de dérive** | Une campagne de hausse de prix et une nouvelle offre fibre : `MonthlyCharges` augmente, la part des contrats mensuels et de la fibre change |
| **Vérité terrain** | On sait si un client est parti **un mois plus tard** : retour tardif, sur une partie des clients |
| **Pièges** | `customerID` à exclure ; `TotalCharges` contient quelques valeurs vides (clients tout récents) ; un rappel élevé se paie en précision : discutez du coût de chaque erreur |
| **Extension possible** | Explicabilité par client (SHAP) pour guider le conseiller ; recommandation d'action |

### Idée B – Commerce en ligne : prédire l'achat pendant une visite

| Élément | Proposition |
|---|---|
| **Besoin métier** | Un site marchand veut savoir, pendant une session, si le visiteur va acheter, pour adapter l'affichage (aide, code promo, chat) |
| **Données** | *Online Shoppers Purchasing Intention* (UCI) : 12 330 sessions, 17 variables (pages vues, durées, taux de rebond et de sortie, mois, jour spécial, type de visiteur) |
| **Cible** | `Revenue` (achat ou non) : environ 15,5 % d'achats |
| **Métriques** | F1, PR-AUC, rappel des acheteurs ; gain métier simulé (coût d'un code promo contre valeur d'une vente) |
| **Scénario de dérive** | La **saisonnalité** est dans les données : entraînez sur une partie de l'année, puis faites arriver en « production » les sessions de novembre (période des fêtes) |
| **Vérité terrain** | Connue **à la fin de la session** : retour très rapide, idéal pour l'entraînement continu |
| **Pièges** | `PageValues` est très prédictive : vérifiez qu'elle est bien disponible **au moment** où la prédiction doit être faite, sinon c'est une fuite d'information ; variables catégorielles (`Month`, `VisitorType`) à encoder dans le pipeline |
| **Extension possible** | Décision en temps réel (latence p95 mesurée sous charge) ; test A/B simulé |

### Idée C – Santé : anticiper la réhospitalisation des patients diabétiques

| Élément | Proposition |
|---|---|
| **Besoin métier** | Un réseau d'hôpitaux veut repérer, à la sortie, les patients à risque d'être réhospitalisés dans les 30 jours, pour renforcer leur suivi |
| **Données** | *Diabetes 130-US Hospitals for Years 1999-2008* (UCI) : 101 766 séjours, 47 variables (âge, durée du séjour, examens, médicaments, diagnostics, visites antérieures) |
| **Cible** | `readmitted` : réhospitalisation en moins de 30 jours (`<30`) contre le reste ; classe minoritaire |
| **Métriques** | Rappel de la classe à risque, PR-AUC, calibration des probabilités ; **analyse par segments** (âge, sexe, origine) |
| **Scénario de dérive** | Arrivée d'un nouvel hôpital avec une autre population (âge, types d'admission), ou changement de pratique (nouveaux médicaments) |
| **Vérité terrain** | Connue **30 jours après la sortie** |
| **Pièges** | Un même patient a **plusieurs séjours** (`patient_nbr`) : séparez par patient, sinon il se retrouve à l'entraînement et au test ; valeurs manquantes codées `?` ; variables quasi vides (`weight`) ; présence d'attributs sensibles (origine, sexe, âge) : équité à analyser |
| **Exigence éthique** | Le modèle est une **aide à la décision**, jamais un diagnostic : la recommandation doit être validée par un soignant, et le rapport doit le dire |

### Idée D – Industrie : maintenance prédictive

| Élément | Proposition |
|---|---|
| **Besoin métier** | Une usine veut prévoir les pannes d'une machine-outil à partir de ses capteurs, pour intervenir avant l'arrêt de la production |
| **Données** | *AI4I 2020 Predictive Maintenance* (UCI) : 10 000 relevés **synthétiques** mais réalistes ; température de l'air et du procédé, vitesse de rotation, couple, usure de l'outil, type de produit (L, M, H) |
| **Cible** | `Machine failure` : 339 pannes sur 10 000 (3,4 %), déséquilibre fort |
| **Métriques** | Rappel des pannes, PR-AUC, coût simulé (panne non vue contre intervention inutile) |
| **Scénario de dérive** | Un **été caniculaire** (températures en hausse), un changement de gamme de produits (plus de type H), ou un **capteur décalé** |
| **Vérité terrain** | La panne survient (ou non) peu après : retour rapide |
| **Pièges** | Les colonnes `TWF`, `HDF`, `PWF`, `OSF`, `RNF` décrivent **le type de panne** : les utiliser comme entrées est une fuite (elles définissent la cible) ; avec 3,4 % de pannes, la précision (accuracy) n'a aucun sens |
| **Extension possible** | Prédire aussi le **type** de panne (multi-classe) ; durée de vie restante de l'outil (régression) |

---

## 4. Technologies à utiliser

### 4.1 Obligatoires : celles de la formation

| Domaine | Technologies | Vu dans |
|---|---|---|
| Code et collaboration | Git, GitHub (dépôt **privé**, branches, pull requests, protection de `main`) | Jour 3, Lab 1 ; Jour 8, Atelier 07 |
| Environnement et qualité | Python 3.12, environnement virtuel, `requirements.txt` épinglés, **pre-commit**, **ruff**, **pytest** | Jour 3, Lab 1 ; Jour 8, Atelier 07 |
| Données | **EDA** (pandas, graphiques), nettoyage, feature engineering, **DVC** (`dvc.yaml`, remote) | Jour 3, Lab 2 ; Jour 4, Lab DVC |
| Modélisation | **scikit-learn** (pipeline de prétraitement + modèle), **au moins 2 algorithmes**, validation croisée, réglage des hyperparamètres | Jour 4, Lab 3 |
| Suivi et registre | **MLflow** : runs, paramètres, métriques, artefacts, comparaison, **registre avec alias** (`champion`, `challenger`, `previous`), barrière de qualité, retour arrière | Jour 5, Lab 5 ; Jour 8, Atelier 07 |
| Serving | API **FastAPI** (`/predict`, `/health`, `/metrics`) qui charge le **champion depuis le registre** | Jour 6, Atelier 04 ; Jour 8, Atelier 07 |
| Conteneurs | **Docker** (non-root, sans secret), **Docker Compose** (développement local) | Jour 6, Ateliers 04 et 05 |
| Orchestration | **Kubernetes** avec **Kustomize** : Deployments, StatefulSet, Services, ConfigMaps, Secrets, PVC, sondes, ressources, mise à jour progressive, HPA | Jour 7, Atelier 06 |
| CI/CD | **GitHub Actions** : lint, tests, construction et publication des images sur **ghcr.io**, déploiement par **runner auto-hébergé**, smoke test et retour arrière | Jour 5, Challenge Lab 1 ; Jour 8, Atelier 07 |
| Surveillance | **Prometheus**, **Grafana**, **Alertmanager**, métriques applicatives (`prometheus-client`) | Jour 9, Atelier 08 ; Jour 10, Atelier 09 |
| Dérive | Moniteur de dérive (tests KS / chi-deux, PSI), **seuils calibrés par simulation**, rapport **Evidently** | Jour 9, Atelier 08 |
| Entraînement continu | Vérité terrain (feedback), jeu de réentraînement récent, **déclenchement par alerte**, garde-fous | Jour 10, Atelier 09 |

### 4.2 Facultatives (bonus, section 13)

Orchestration du pipeline d'entraînement avec **Airflow** (Jour 5, Atelier 03), explicabilité **SHAP**, réglage avec **Optuna**, **XGBoost** ou LightGBM, interface **Streamlit** ou Gradio, **Ingress**, **Helm**, **Terraform** ou OpenTofu, assistant conversationnel (LLM, agents, RAG), déploiement canary, analyse d'équité approfondie.

Une technologie facultative n'est valorisée que si elle est **intégrée au flux principal** (règle de cohérence).

---

## 5. Architecture de référence

Adaptez les noms à votre domaine ; la structure est celle de l'Atelier 09 (`jour10/mlops-ct-lab`).

```mermaid
flowchart LR
    USER["Utilisateur<br/>(interface web)"] --> FE["frontend"]
    SIM["Générateur de trafic<br/>(flux de production + dérive)"] --> FE
    TRUTH["Vérité terrain simulée<br/>(feedback, avec retard)"] --> BE
    subgraph K8S["Cluster Kubernetes local"]
        subgraph APP["namespace de l'application"]
            FE --> BE["backend<br/>validation, feedback, /metrics"]
            BE --> MS["model-service<br/>champion du registre"]
            BE --> DB[("PostgreSQL<br/>prédictions + vraies valeurs")]
            DM["moniteur de dérive"] --> DB
        end
        MLF["MLflow<br/>suivi + registre"]
        subgraph MON["namespace monitoring"]
            PR["Prometheus"] --> AM["Alertmanager"] --> TR["déclencheur<br/>de réentraînement"]
            GR["Grafana"]
        end
        MS --> MLF
        DM --> MLF
    end
    TR -- "API GitHub" --> GHA["GitHub Actions"]
    GHA --> RUN["Runner auto-hébergé"]
    RUN --> MLF
    RUN --> MS
    DVC[("DVC<br/>données versionnées")] --> RUN
```

---

## 6. Travail demandé, phase par phase

Chaque phase se termine par des **preuves** (captures, sorties de commandes, liens MLflow ou GitHub) à placer dans le rapport.

### Phase 0 – Cadrage

- Remplir la **fiche de cadrage** (Annexe A) : besoin, utilisateurs, données, cible, métrique principale et **pourquoi**, scénario de dérive, délai de la vérité terrain, risques (éthiques, juridiques, techniques).
- Écrire 5 à 10 *user stories* classées par priorité (*Must, Should, Could, Won't*).
- **Preuve :** fiche validée par le formateur.

### Phase 1 – Environnement et dépôt

- Dépôt GitHub **privé**, formateur invité en lecture, `main` protégée (pull request obligatoire), structure claire (`app/`, `training/`, `data/`, `k8s/`, `k8s-monitoring/`, `scripts/`, `tests/`, `docs/`).
- Environnement Python 3.12 reproductible, dépendances épinglées, **pre-commit** (ruff, détection de secrets, fin de fichier) avec un échec volontaire démontré.
- Un script `scripts/check_env` (`.ps1` et `.sh`) qui vérifie les outils (Python, Git, Docker, `kubectl`, cluster, accès à GitHub) et **sort en erreur** si l'un manque.
- **Preuve :** sortie de `check_env`, capture d'une pull request, hook pre-commit bloquant.

### Phase 2 – Données

- **EDA** documentée : distributions, valeurs manquantes, déséquilibre, corrélations, **doublons**, variables suspectes de fuite.
- Script de préparation : nettoyage, renommage, encodage ou création de variables, puis **découpage en trois ensembles disjoints** :
  - `train` (≈ 40 %) et `test` (≈ 10 %) pour le modèle initial ;
  - `production_stream` (≈ 50 %), **jamais utilisé pour entraîner le modèle initial**, qui alimente le générateur de trafic et donc la vérité terrain.
- Découpage **stratifié** (classification) et, si une même entité apparaît plusieurs fois (client, patient, machine), **par groupe**.
- Versionnement avec **DVC** (`dvc.yaml` : `dvc repro` reconstruit tout) et tests (ensembles disjoints, proportions, absence de doublons entre ensembles).
- **Preuve :** notebook ou rapport d'EDA, sortie de `dvc repro`, tableau des tailles et proportions.

### Phase 3 – Modèle, expériences et registre

- **Pipeline scikit-learn** complet (prétraitement + modèle) : la même transformation à l'entraînement et en production.
- **Au moins 2 algorithmes** et **au moins 6 runs** suivis dans MLflow, avec validation croisée et métriques adaptées au déséquilibre.
- Choix du modèle **justifié** ; pour une classification binaire, **seuil de décision** choisi selon le coût des erreurs et **enregistré avec le modèle**.
- Enregistrement dans le **registre** (alias `champion`) avec, dans le run, les **données d'entraînement de référence** (pour la dérive).
- **Barrière de qualité** (`promote.py`) : minimum sur la métrique principale **et** pas de régression face au champion ; tests ML (MLflow temporaire).
- Une **fiche du modèle** (*model card*) : usage prévu, données, performances (globales et par segment), limites.
- **Preuve :** vue **Compare** de MLflow, page du modèle enregistré, sortie de `pytest`, fiche du modèle.

### Phase 4 – Application et déploiement

- Backend avec **validation des entrées** (bornes justifiées par l'EDA), enregistrement des prédictions, `POST /api/feedback`, `GET /api/labelled`.
- Service modèle qui charge le **champion depuis le registre** (jamais un fichier local).
- Interface web simple (formulaire, résultat, historique).
- **Docker Compose** pour le développement local, puis **Kubernetes** (Kustomize) : sondes, ressources, utilisateur non-root, Secrets, PVC, au moins 2 répliques de l'API, mise à jour progressive sans coupure démontrée, suppression d'un pod et reprise en moins de 60 s.
- Smoke test depuis le PC **et** dans le cluster (Job).
- **Preuve :** `kubectl get pods,svc,pvc -A`, sortie du smoke test, capture de l'interface, test de résilience.

### Phase 5 – CI/CD

- Workflow **CI** sur chaque pull request : ruff, tous les tests (**couverture ≥ 70 %** sur le code applicatif), validation des manifestes, construction des images.
- Workflow **CD** sur `main` : publication des images sur ghcr.io (tag = commit), déploiement par le runner auto-hébergé, smoke test, **retour arrière automatique**.
- Workflow **de publication de modèle** : entraîner, enregistrer, barrière, promotion, redémarrage, smoke test.
- **Preuve :** une pull request **rouge** (test cassé), un déploiement **vert**, un déploiement **annulé automatiquement**, un modèle **refusé** par la barrière.

### Phase 6 – Surveillance et dérive

- Métriques de **service** (débit, erreurs, latence p95), de **modèle** (prédictions par classe ou distribution des valeurs prédites, version servie) et de **performance réelle** (à partir de la vérité terrain).
- Tableau de bord **Grafana** provisionné (fichier JSON dans le dépôt) et **au moins 5 règles d'alerte** : service indisponible, erreurs, latence, dérive, baisse de performance réelle (+ surveillance du moniteur lui-même).
- **Moniteur de dérive** adapté à vos variables (numériques **et** catégorielles), avec des **seuils calibrés par simulation** : sur au moins 200 fenêtres, fausses alertes **≤ 5 %** en trafic normal et détection **≥ 90 %** pour votre scénario de dérive.
- Rapport **Evidently** pendant la dérive, comparé aux résultats de votre moniteur.
- **Preuve :** tableau de calibration, captures avant et pendant la dérive, page **Alerts** de Prometheus, rapport Evidently.

### Phase 7 – Entraînement continu

- Construction du jeu de réentraînement à partir des **données étiquetées récentes** (contrôles de quantité et d'équilibre).
- **Comparaison challenger / champion sur des données récentes**, pas sur l'ancien jeu de test (Atelier 09, Tâche 3).
- Chaîne **alerte → Alertmanager → déclencheur → workflow GitHub** avec garde-fous : liste blanche d'alertes, délai minimal, mode simulation, jeton limité à un dépôt et à la permission *Actions*.
- Démonstration d'une boucle **automatique** complète, et d'**au moins deux** garde-fous qui refusent d'agir.
- `RUNBOOK.md` pour les alertes de dérive et de performance.
- **Preuve :** historique du déclencheur, exécution GitHub démarrée par l'API, nouvelle version dans MLflow avec ses données, captures du tableau de bord avant, pendant et après.

---

## 7. Exigences transverses

| Thème | Exigence |
|---|---|
| **Secrets** | Aucun secret dans Git ni dans une image ; Secrets Kubernetes, secrets GitHub ; détection automatique par pre-commit ; jetons à durée courte et droits minimaux |
| **Traçabilité** | Pour chaque modèle en production : commit, image, run MLflow, version des données (DVC ou artefact), raison du déploiement (titre du workflow) |
| **Reproductibilité** | Graines fixées, versions épinglées, `dvc repro`, déploiement depuis un clone neuf en suivant le README |
| **Données et RGPD** | Données publiques uniquement ; minimisation (n'utiliser que les variables utiles) ; aucune donnée personnelle réelle |
| **Éthique** | Analyse de la performance **par segment** si des attributs sensibles existent ; limites du modèle écrites dans la fiche du modèle ; validation humaine des décisions à fort impact (obligatoire pour l'idée C) |
| **Plateformes** | Le README décrit l'installation et le lancement pour 🪟 Windows **et** 🐧 Ubuntu (scripts `.ps1` et `.sh`), comme dans les ateliers des Jours 7 à 10 |

---

## 8. Scénario de démonstration imposé

La soutenance comprend une **démonstration en direct**, sur l'application réellement déployée (une vidéo de 10 minutes au plus sert de secours en cas de panne technique) :

| # | Étape | Ce que le jury doit voir |
|---|---|---|
| 1 | Le besoin | En une minute : qui utilise l'application, pour quelle décision, quel coût d'erreur |
| 2 | Situation initiale | Pods en marche, champion v1 dans MLflow, tableau de bord « vert » |
| 3 | Une prédiction | Depuis l'interface : résultat, et la version du modèle qui l'a produit |
| 4 | Un changement de code | Une pull request → CI → fusion → déploiement automatique d'une nouvelle image |
| 5 | La dérive | Trafic dérivé : service sans erreur, mais dérive et baisse de performance réelle détectées, alertes **firing** |
| 6 | La correction automatique | Déclencheur → workflow → barrière acceptée → nouvelle version servie → dérive résolue |
| 7 | Un garde-fou | Une exécution refusée ; la production ne change pas |
| 8 | La traçabilité | Pour le modèle en production : données, run, commit, image, raison du déploiement |

---

## 9. Pièges à éviter

Ces pièges ont été rencontrés pendant la préparation des ateliers et des sujets. Ils faussent les résultats **sans aucun message d'erreur**.

| Piège | Conséquence | Parade |
|---|---|---|
| **Doublons** dans les données | Le même exemple à l'entraînement et au test : scores trop beaux | Les détecter pendant l'EDA, les supprimer **avant** le découpage |
| **Plusieurs lignes par entité** (client, patient, machine) | Fuite entre ensembles | Découpage **par groupe** |
| **Variable qui contient la réponse** (type de panne, information connue après coup) | Modèle parfait au test, inutile en production | Se demander pour chaque variable : « est-elle connue **au moment** de la prédiction ? » |
| **Flux de production tiré des données d'entraînement** | Le modèle « reconnaît » des exemples appris : la comparaison avec un modèle réentraîné devient fausse | Le générateur de trafic ne lit **que** `production_stream` |
| **Classes déséquilibrées** | Une bonne précision (accuracy) avec un modèle qui ignore la classe utile | Rappel, F1, PR-AUC ; stratification ; seuil de décision |
| **Beaucoup de variables testées pour la dérive** | Avec 10 tests à 5 %, environ 40 % de chances qu'au moins une variable soit signalée par hasard | Calibration par simulation (Phase 6) |
| **Petit jeu de comparaison récent** | Bruit de plusieurs points : la barrière accepte ou refuse au hasard | Justifier la taille de la fenêtre et les seuils ; mesurer la variabilité |
| **Ancien jeu de test pour comparer challenger et champion** | La barrière favorise toujours l'ancien modèle et bloque la correction | Holdout tiré des données **récentes** (Jour 10, Atelier 09) |
| **Prétraitement fait hors du pipeline** | Transformations différentes entre le notebook et l'API | Un seul `Pipeline` scikit-learn, enregistré dans MLflow |
| **MLflow 3.x dans Kubernetes** | `403 Invalid Host header` pour les appels internes au cluster | `MLFLOW_SERVER_ALLOWED_HOSTS` (Jour 8, Atelier 07, Tâche 2) |
| **Evidently 0.7.23 et pandas 3** | Erreur d'import | `pandas==2.3.3` dans un environnement séparé (Jour 9, Atelier 08, Tâche 6) |
| **HPA sans metrics-server** | La mise à l'échelle automatique ne fait rien | Jour 7, Atelier 06, Tâche 8 |
| **Mémoire** | Pods tués ou en attente | **16 Go** de RAM conseillés (8 Go au strict minimum en réduisant les répliques) ; 6 Go au moins pour le cluster |

---

## 10. Livrables

| Livrable | Contenu | Format |
|---|---|---|
| **Dépôt GitHub privé** | Code, données versionnées (DVC), manifestes, workflows, tests, configurations de surveillance ; tag `v1.0-remise` sur le commit rendu ; historique de commits de **tous** les membres | Accès en lecture pour le formateur |
| **`README.md`** | Présentation, architecture, prérequis, installation et lancement pas à pas pour 🪟 Windows **et** 🐧 Ubuntu, commandes de démonstration | Markdown, à la racine |
| **`RUNBOOK.md`** | Procédures pour chaque alerte | Markdown, à la racine |
| **Fiche du modèle** | Usage, données, performances globales et par segment, limites, risques | `docs/model_card.md` |
| **Rapport** | 15 à 25 pages : besoin, cadrage, données, modèle, architecture, déploiement, CI/CD, surveillance, calibration de la dérive, entraînement continu, sécurité et éthique, difficultés, limites, perspectives ; chaque choix **justifié par une mesure** | PDF ou Markdown dans `docs/` |
| **Soutenance** | 20 minutes (présentation + démonstration de la section 8), puis 10 minutes de questions | Diapositives + application en marche |

---

## 11. Organisation et calendrier

| Jalon | Contenu | Livrable intermédiaire |
|---|---|---|
| **J1** | Phase 0 et Phase 1 | Fiche de cadrage **validée**, dépôt, `check_env` vert |
| **J2** | Phases 2 et 3 | Données versionnées, modèles comparés dans MLflow, champion v1 |
| **J3** | Phase 4 | Application déployée sur Kubernetes, smoke test vert |
| **J4** | Phase 5 | CI/CD : pull request bloquée, déploiement et retour arrière automatiques |
| **J5** | Phase 6 | Tableau de bord, alertes, calibration de la dérive |
| **J6** | Phase 7 | Boucle d'entraînement continu automatique et garde-fous |
| **J7** | Finalisation | Rapport, README testé sur un poste neuf, répétition de la démonstration |
| **J8** | Soutenance | Démonstration et questions |

Les dates de chaque jalon sont **fixées par le formateur**.

**Rôles suggérés** (avec rotation possible) : *Data/ML Engineer* (données, modèle, MLflow), *Platform/DevOps Engineer* (Docker, Kubernetes, CI/CD), *SRE/QA* (tests, surveillance, alertes, runbook). Chaque membre doit pouvoir expliquer **toute** la chaîne pendant les questions.

**Règles :** toute source extérieure (code, article, exemple en ligne, assistant d'IA) est **citée** dans le rapport ; la réutilisation du code des ateliers est autorisée et attendue.

---

## 12. Grille d'évaluation

| Critère | Points | Pour la note maximale |
|---|---|---|
| **Cadrage et données** | 12 | Besoin clair, EDA rigoureuse, découpage sans fuite (doublons, groupes, flux de production), DVC, tests |
| **Modèle et MLflow** | 15 | Pipeline complet, ≥ 2 algorithmes et ≥ 6 runs comparés, métrique et seuil justifiés, registre avec alias, barrière testée, fiche du modèle |
| **Application, Docker, Compose** | 8 | Validation des entrées, feedback, images non-root sans secret, Compose fonctionnel |
| **Kubernetes** | 10 | Kustomize, sondes, ressources, Secrets, PVC, 2 répliques, mise à jour sans coupure, résilience démontrée |
| **Tests et qualité** | 8 | pre-commit, ruff, couverture ≥ 70 %, tests ML, smoke test en Job |
| **CI/CD** | 12 | CI sur pull request, images taguées, CD avec retour arrière, publication de modèle avec barrière |
| **Surveillance** | 10 | Métriques service / modèle / performance réelle, tableau de bord provisionné, ≥ 5 alertes pertinentes |
| **Dérive et vérité terrain** | 10 | Scénario crédible, seuils calibrés (fausses alertes ≤ 5 %, détection ≥ 90 %), rapport Evidently cohérent |
| **Entraînement continu** | 10 | Boucle automatique démontrée, ≥ 2 garde-fous démontrés, jeton limité, traçabilité complète |
| **Documentation, sécurité, soutenance** | 5 | README reproductible (Windows et Ubuntu), runbook, éthique traitée, démonstration fluide, réponses précises |
| **Total** | **100** | |
| Bonus | + 10 max. | Section 13 |

**Pénalités :** secret ou jeton dans l'historique Git (− 10) ; brique non reliée au flux principal (points de la brique non attribués) ; démonstration impossible et sans vidéo de secours (− 15) ; projet impossible à déployer en suivant le README (− 10).

---

## 13. Bonus

Au plus **10 points**, chaque extension n'étant comptée que si elle est **intégrée au flux principal** :

| Extension | Points max. |
|---|---|
| Pipeline d'entraînement orchestré par **Airflow** (déclenché par le workflow ou par la dérive) | 3 |
| **Explicabilité** (SHAP ou permutation) enregistrée dans MLflow et affichée dans l'interface | 3 |
| **Optuna** pour le réglage des hyperparamètres, avec les essais suivis dans MLflow | 2 |
| **Déploiement canary** : le challenger sert une partie du trafic avant la promotion | 3 |
| **Validation humaine** (environnement GitHub avec relecteur) avant la production, temps de rétablissement mesuré | 2 |
| **Ingress** et/ou **Helm** | 2 |
| **Terraform / OpenTofu** pour créer le namespace, les quotas et les volumes, avec `destroy` puis `apply` identique | 3 |
| **Assistant conversationnel** (LLM local ou par API, agents, RAG sur une documentation métier) qui **appelle l'API du modèle** et cite ses sources | 4 |
| **Analyse d'équité** approfondie avec seuils par segment et alerte associée | 2 |

---

## Annexe A. Fiche de cadrage

À remplir et faire valider au jalon J1 (une page maximum).

```text
Groupe : ......................................   Membres : ......................................

1. Domaine et besoin métier
   Qui utilise l'application ? Pour quelle décision ? Que se passe-t-il aujourd'hui sans elle ?

2. Données
   Nom, source (lien), licence, nombre de lignes et de variables, cible, déséquilibre éventuel.
   Une même entité apparaît-elle plusieurs fois ? Y a-t-il des doublons ? Des attributs sensibles ?

3. Problème ML
   Classification ou régression ? Métrique principale et pourquoi (coût d'un faux positif, d'un faux négatif) ?
   Performance minimale acceptable pour le métier ?

4. Scénario de dérive
   Qu'est-ce qui peut changer dans la réalité ? Quelles variables seraient touchées ? Comment le simuler ?

5. Vérité terrain
   Quand et comment connaît-on la bonne réponse ? Pour quelle part des prédictions ?

6. Risques
   Éthiques (biais, décisions à fort impact), juridiques (données), techniques (taille, mémoire, temps).

7. User stories prioritaires (Must / Should / Could)
```

---

## Annexe B. Correspondance avec la formation

Tous les chemins sont relatifs à la racine du dépôt de la formation (<https://github.com/mheni/MLOPS>).

| Besoin du projet | Où le retrouver | Dossier du dépôt |
|---|---|---|
| Dépôt, environnement, pre-commit | Jour 3, Lab 1 | `Jour3/Lab 1.pdf` |
| EDA, nettoyage, feature engineering | Jour 3, Lab 2 | `Jour3/Lab 2.pdf`, `Scripts/eda_titanic.ipynb` |
| Pipeline ML, sauvegarde du modèle | Jour 4, Lab 3 | `Jour4/Lab 3.pdf`, `Scripts/ml_pipeline.ipynb` |
| Versionnement des données, `dvc.yaml` | Jour 4, Lab DVC | `Jour4/Lab_DATA VERSION CONTROLE_DVC_package/` |
| Suivi d'expériences | Jour 5, Lab 5 ; Jour 8, Atelier 07, Tâche 3 | `Jour5/Lab 5.pdf` ; `jour8/mlops-cicd-lab/` |
| CI avec GitHub Actions | Jour 5, Challenge Lab 1 ; Jour 8, Atelier 07, Tâche 6 | `Jour5/Challenge_Lab1_Corrige_package/` ; `jour8/mlops-cicd-lab/` |
| Pipeline automatisé et planifié | Jour 5, Atelier 03 (Airflow) | `Jour5/Atelier03_Airflow_package/` |
| Image Docker du modèle | Jour 6, Atelier 04 | `Jour6/Atelier 04_Docker_package/` |
| Application multi-conteneurs | Jour 6, Atelier 05 | `Jour6/Atelier05_Compose_package/` |
| Kubernetes, sondes, Kustomize, HPA, scripts Windows et Ubuntu | Jour 7, Atelier 06 | `jour7/mlops-k8s-lab/` |
| Registre MLflow, barrière, CD, runner auto-hébergé, retour arrière | Jour 8, Atelier 07 | `jour8/mlops-cicd-lab/` |
| Métriques, Prometheus, Grafana, alertes, dérive, Evidently, calibration | Jour 9, Atelier 08 | `jour9/mlops-monitoring-lab/` |
| Vérité terrain, réentraînement sur données récentes, Alertmanager, déclencheur | Jour 10, Atelier 09 | `jour10/mlops-ct-lab/` |
| Jeux de données utilisés pendant la formation | — | `Data/` |

---|---|
| Dépôt, environnement, pre-commit | Jour 3, Lab 1 |
| EDA, nettoyage, feature engineering | Jour 3, Lab 2 |
| Pipeline ML, sauvegarde du modèle | Jour 4, Lab 3 |
| Versionnement des données, `dvc.yaml` | Jour 4, Lab DVC |
| Pipeline automatisé et planifié | Jour 5, Atelier 03 (Airflow) |
| Suivi d'expériences | Jour 5, Lab 5 ; Atelier 07, Tâche 3 |
| CI avec GitHub Actions | Jour 5, Challenge Lab 1 ; Atelier 07, Tâche 6 |
| Image Docker du modèle | Atelier 04 |
| Application multi-conteneurs | Atelier 05 |
| Kubernetes, sondes, Kustomize, HPA, scripts Windows et Ubuntu | Atelier 06 |
| Registre MLflow, barrière, CD, runner auto-hébergé, retour arrière | Atelier 07 |
| Métriques, Prometheus, Grafana, alertes, dérive, Evidently, calibration | Atelier 08 |
| Vérité terrain, réentraînement sur données récentes, Alertmanager, déclencheur | Atelier 09 |

---

## Annexe C. Liste de contrôle avant la remise

- [ ] La fiche de cadrage a été validée ; le sujet n'a pas changé depuis (ou le changement a été validé).
- [ ] Le dépôt est **privé**, le formateur y a accès, le tag `v1.0-remise` existe.
- [ ] Aucun secret dans l'historique : 🪟 `git log --all -p | Select-String "github_pat_|password="` ou 🐧 `git log --all -p | grep -E "github_pat_|password="` ne renvoie rien d'autre que des exemples.
- [ ] Un clone neuf se déploie en suivant **uniquement** le README, sous 🪟 Windows ou 🐧 Ubuntu.
- [ ] `dvc repro` reconstruit les données ; les tests vérifient l'absence de fuite entre ensembles.
- [ ] Le service modèle charge le **champion du registre**, jamais un fichier local.
- [ ] La CI est verte sur le dernier commit de `main` ; la couverture est d'au moins 70 %.
- [ ] Le rapport contient le tableau de calibration de la dérive et la justification de chaque seuil.
- [ ] Le scénario de démonstration (section 8) a été répété **de bout en bout** ; la vidéo de secours est prête.
- [ ] Après la soutenance : déclencheur remis en simulation, jetons révoqués, runner arrêté.
