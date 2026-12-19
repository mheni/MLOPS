# MLOps Fundamentals – Supports de la formation

Supports pratiques de la formation **MLOps Fundamentals** : labs, ateliers guidés pas à pas, code complet, jeux de données et projet final. La formation mène d'un notebook de machine learning à une **application d'IA en production** qui se surveille et se corrige elle-même.

> **Auteur :** Dr. Ing. Maher HENI
> **Droits d'auteur :** © 2026 Dr. Ing. Maher HENI. Tous droits réservés. Toute modification ou diffusion de ces supports est soumise à l'autorisation écrite de l'auteur.

---

## Sommaire

- [Le parcours](#le-parcours)
- [Programme jour par jour](#programme-jour-par-jour)
- [Structure du dépôt](#structure-du-dépôt)
- [Prérequis](#prérequis)
- [Bien démarrer](#bien-démarrer)
- [Conventions des ateliers](#conventions-des-ateliers)
- [Projet final](#projet-final)
- [Jeux de données](#jeux-de-données)

---

## Le parcours

Les labs des Jours 3 à 5 posent les bases (code, données, modèle, suivi des expériences). À partir du Jour 6, une même application, un classifieur de fleurs **Iris**, sert de **fil rouge** : chaque atelier repart du précédent et ajoute une couche de la chaîne MLOps.

```mermaid
flowchart LR
    J3["Jour 3<br/>Git, environnement,<br/>EDA"] --> J4["Jour 4<br/>Pipeline ML,<br/>DVC"]
    J4 --> J5["Jour 5<br/>MLflow, CI,<br/>Airflow"]
    J5 --> J6["Jour 6<br/>Docker,<br/>Compose"]
    J6 --> J7["Jour 7<br/>Kubernetes"]
    J7 --> J8["Jour 8<br/>Registre MLflow,<br/>CI/CD"]
    J8 --> J9["Jour 9<br/>Surveillance,<br/>dérive"]
    J9 --> J10["Jour 10<br/>Entraînement continu,<br/>projet final"]
```

À la fin du parcours, l'application est conteneurisée, déployée sur Kubernetes par la CI/CD, servie depuis le registre MLflow, surveillée par Prometheus et Grafana, et réentraînée automatiquement lorsqu'une dérive est détectée.

---

## Programme jour par jour

Le dépôt contient le matériel pratique des **Jours 3 à 10**.

| Jour | Thème | Support | Dossier |
|---|---|---|---|
| **3** | Projet ML sur GitHub, environnement virtuel, hooks pre-commit | Lab 1 (PDF) | [`Jour3/`](Jour3/) |
| **3** | Analyse exploratoire, feature engineering, nettoyage des données | Lab 2 (PDF) | [`Jour3/`](Jour3/) |
| **4** | Construire et automatiser un pipeline ML de base | Lab 3 (PDF) | [`Jour4/`](Jour4/) |
| **4** | Versionnement des données et reproductibilité avec DVC | [Lab DVC (FR)](Jour4/Lab_DATA%20VERSION%20CONTROLE_DVC_package/lab2/Lab2_Data_Versioning_DVC_GoogleDrive_FR.md) · [(EN)](Jour4/Lab_DATA%20VERSION%20CONTROLE_DVC_package/lab2/Lab2_Data_Versioning_DVC_GoogleDrive.md) | [`Jour4/Lab_DATA VERSION CONTROLE_DVC_package/`](Jour4/Lab_DATA%20VERSION%20CONTROLE_DVC_package/) |
| **5** | Suivi d'expériences et gestion des modèles avec MLflow | Lab 5 (PDF) | [`Jour5/`](Jour5/) |
| **5** | Pipeline MLOps de bout en bout avec GitHub Actions | Challenge Lab 1 (PDF) + [corrigé](Jour5/Challenge_Lab1_Corrige_package/mlops_Lab/Challenge_Lab1_Corrige.md) | [`Jour5/Challenge_Lab1_Corrige_package/`](Jour5/Challenge_Lab1_Corrige_package/) |
| **5** | Automatiser et planifier des pipelines d'entraînement avec Apache Airflow | [Atelier 03](Jour5/Atelier03_Airflow_package/mlops-lab03/Atelier03_Airflow_MovieLens_Pipeline_ML.md) | [`Jour5/Atelier03_Airflow_package/`](Jour5/Atelier03_Airflow_package/) |
| **6** | Conteneuriser une application d'IA avec Docker | [Atelier 04](Jour6/Atelier%2004_Docker_package/mlops-docker-lab/Atelier04_Docker_Application_IA.md) | [`Jour6/Atelier 04_Docker_package/`](Jour6/Atelier%2004_Docker_package/) |
| **6** | Application d'IA multi-conteneurs avec Docker Compose | [Atelier 05](Jour6/Atelier05_Compose_package/mlops-compose-lab/Atelier05_Docker_Compose_Application_IA.md) | [`Jour6/Atelier05_Compose_package/`](Jour6/Atelier05_Compose_package/) |
| **7** | Automatiser l'application avec Kubernetes : pods, sondes, auto-guérison, mises à jour, autoscaling | [Atelier 06](jour7/mlops-k8s-lab/Atelier06_Kubernetes_Application_IA.md) | [`jour7/mlops-k8s-lab/`](jour7/mlops-k8s-lab/) |
| **8** | Registre de modèles MLflow et CI/CD avec GitHub Actions | [Atelier 07](jour8/mlops-cicd-lab/Atelier07_MLflow_Registry_CICD.md) | [`jour8/mlops-cicd-lab/`](jour8/mlops-cicd-lab/) |
| **9** | Surveillance : métriques, alertes et dérive des données (Prometheus, Grafana, Evidently) | [Atelier 08](jour9/mlops-monitoring-lab/Atelier08_Monitoring_Derive.md) | [`jour9/mlops-monitoring-lab/`](jour9/mlops-monitoring-lab/) |
| **10** | Entraînement continu : de l'alerte de dérive au nouveau modèle en production | [Atelier 09](jour10/mlops-ct-lab/Atelier09_Continuous_Training.md) | [`jour10/mlops-ct-lab/`](jour10/mlops-ct-lab/) |
| **10** | Projet final (sujet libre) | [Énoncé du projet](Projet_Final_MLOps_Sujet_Libre.md) | racine du dépôt |

Chaque atelier contient son **énoncé** (fichier `.md` à la racine de son dossier) et le **code complet** dans sa version finale (application, manifestes, scripts, tests, workflows).

---

## Structure du dépôt

```text
MLOPS/
├── README.md                              # ce fichier
├── Projet_Final_MLOps_Sujet_Libre.md      # énoncé du projet final
├── Data/                                  # jeux de données de la formation
├── Scripts/                               # notebooks d'exemple (EDA Titanic, pipeline ML)
├── Jour3/                                 # Labs 1 et 2 (PDF)
├── Jour4/                                 # Lab 3 (PDF) et Lab DVC
├── Jour5/                                 # Lab 5 MLflow, Challenge Lab 1, Atelier 03 Airflow
├── Jour6/                                 # Ateliers 04 (Docker) et 05 (Docker Compose)
├── jour7/mlops-k8s-lab/                   # Atelier 06 – Kubernetes
├── jour8/mlops-cicd-lab/                  # Atelier 07 – Registre MLflow et CI/CD
├── jour9/mlops-monitoring-lab/            # Atelier 08 – Surveillance et dérive
└── jour10/mlops-ct-lab/                   # Atelier 09 – Entraînement continu
```

---

## Prérequis

| Élément | Minimum | Conseillé |
|---|---|---|
| Mémoire | 8 Go | **16 Go** (les Ateliers 07 à 09 demandent 6 Go pour le seul cluster Kubernetes) |
| Disque libre | 20 Go | 40 Go |
| Système | 🪟 Windows 10/11 avec WSL 2, ou 🐧 Ubuntu 22.04 / 24.04 | |
| Python | 3.12 | |
| Outils | Git, VS Code, Docker (Docker Desktop sous Windows, Docker Engine sous Ubuntu) | |
| Kubernetes (Jours 7 à 10) | 🪟 Kubernetes intégré à Docker Desktop · 🐧 minikube | |
| Comptes | Un compte **GitHub** (dépôts privés, GitHub Actions, ghcr.io) | |

Les ateliers des Jours 7 à 10 donnent chaque commande en deux versions : **🪟 Windows (PowerShell)** et **🐧 Ubuntu (bash)**.

---

## Bien démarrer

### 1. Cloner le dépôt

**🪟 Windows (PowerShell) :**

```powershell
git clone https://github.com/mheni/MLOPS.git
cd MLOPS
```

**🐧 Ubuntu (bash) :**

```bash
git clone https://github.com/mheni/MLOPS.git
cd MLOPS
```

### 2. Travailler dans un dossier de travail séparé

Ne travaillez pas directement dans le dépôt cloné : gardez-le comme **référence** (version finale de chaque atelier) et faites les ateliers dans un dossier de travail à part.

À partir du Jour 6, chaque atelier **repart du dossier de l'atelier précédent**, rangé **à côté** de lui (par exemple, l'Atelier 06 copie `..\mlops-compose-lab`). Dans votre dossier de travail, les projets doivent donc être côte à côte :

```text
mlops-travail/
├── mlops-docker-lab/          # Atelier 04
├── mlops-compose-lab/         # Atelier 05
├── mlops-k8s-lab/             # Atelier 06
├── mlops-cicd-lab/            # Atelier 07
├── mlops-monitoring-lab/      # Atelier 08
└── mlops-ct-lab/              # Atelier 09
```

Vous créez chaque dossier en suivant l'énoncé de l'atelier. Pour **rattraper** un atelier, copiez sa version finale depuis le dépôt :

**🪟 Windows (PowerShell)**, depuis le dossier qui contient `MLOPS` :

```powershell
mkdir mlops-travail
robocopy "MLOPS\Jour6\Atelier05_Compose_package\mlops-compose-lab" "mlops-travail\mlops-compose-lab" /E
```

**🐧 Ubuntu (bash)**, depuis le dossier qui contient `MLOPS` :

```bash
mkdir -p mlops-travail
cp -r MLOPS/Jour6/Atelier05_Compose_package/mlops-compose-lab mlops-travail/
```

Remplacez le chemin par celui de l'atelier voulu (voir le tableau du programme).

> ℹ️ L'énoncé de l'**Atelier 09** demande de décompresser `Atelier09_CT_package.zip`. Dans ce dépôt, ce paquet correspond directement au dossier `jour10/mlops-ct-lab/` : copiez ce dossier au lieu de décompresser l'archive.

### 3. Les secrets ne sont jamais dans le dépôt

Les fichiers de secrets (`secret.env`, `grafana.env`, `github.env`, `.env`) ne sont **pas** fournis : chaque atelier explique comment les créer à partir des fichiers `.example`, et les fichiers `.gitignore` les excluent. Ne les committez jamais, même dans votre propre dépôt.

---

## Conventions des ateliers

Chaque tâche d'atelier suit la même structure :

| Section | Contenu |
|---|---|
| **Objectif** | Ce que vous saurez faire à la fin de la tâche |
| **Explication du concept** | Le pourquoi, avant le comment |
| **Instructions pas à pas** | Les étapes dans l'ordre |
| **Commandes** | Les fichiers à créer et les commandes à lancer (🪟 / 🐧) |
| **Résultats attendus** | Ce que vous devez observer, avec des valeurs concrètes |
| **Pourquoi est-ce important ?** | Le lien avec la pratique professionnelle |
| **Dépannage** | Les erreurs fréquentes, leur cause et leur solution |

Chaque atelier se termine par un **bilan** (compétences, récapitulatif des commandes), un **QCM** de 10 questions avec corrigé, des **questions de réflexion**, un **exercice final** et une **liste de contrôle**.

---

## Projet final

Le [**projet final**](Projet_Final_MLOps_Sujet_Libre.md) demande à chaque groupe (2 ou 3 personnes) de reconstruire toute la chaîne MLOps sur un **sujet de son choix**, validé par le formateur. Quatre idées sont détaillées, avec des jeux de données publics :

| Idée | Domaine | Problème |
|---|---|---|
| A | Télécom | Prévoir le départ des clients (churn) |
| B | Commerce en ligne | Prédire l'achat pendant une visite |
| C | Santé | Anticiper la réhospitalisation des patients diabétiques |
| D | Industrie | Maintenance prédictive d'une machine-outil |

Le dossier [`jour10/mlops-ct-lab/`](jour10/mlops-ct-lab/) (Atelier 09) est le meilleur point de départ : il contient la chaîne complète.

---

## Jeux de données

| Fichier | Description | Utilisation |
|---|---|---|
| [`Data/iris.data`](Data/iris.data) | Fleurs Iris : 150 exemples, 4 mesures, 3 espèces | Jeu du fil rouge (les ateliers le chargent directement depuis scikit-learn) |
| [`Data/titanic.csv`](Data/titanic.csv) | Passagers du Titanic et leur survie | Notebooks [`Scripts/eda_titanic.ipynb`](Scripts/eda_titanic.ipynb) et [`Scripts/ml_pipeline.ipynb`](Scripts/ml_pipeline.ipynb) |
| [`Data/winequality-red.csv`](Data/winequality-red.csv) | Vins rouges : 11 mesures physico-chimiques et une note de qualité | Jeu complémentaire pour s'exercer |
| [`Data/kc_house_data.csv`](Data/kc_house_data.csv) | Ventes de maisons du comté de King (2014-2015) | Jeu complémentaire pour s'exercer (régression) |
| [`Data/seeds_dataset.txt`](Data/seeds_dataset.txt) | Grains de blé : 7 mesures, 3 variétés | Jeu complémentaire pour s'exercer |

Les Ateliers 08 et 09 embarquent aussi leur propre copie du jeu Iris (`tests/iris.csv`) pour simuler le trafic de production. Pour le projet final, un jeu de données doit compter au moins 2 000 lignes (voir son énoncé).

---

© 2026 Dr. Ing. Maher HENI. Tous droits réservés.
