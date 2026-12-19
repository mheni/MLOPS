# Atelier 07 – Registre de modèles MLflow et CI/CD avec GitHub Actions

> **Cours :** MLOps Fundamentals · **Niveau :** Intermédiaire à avancé · **Durée estimée :** 4 h – 4 h 30
> **Prérequis :** Atelier 06 terminé (cluster Kubernetes local opérationnel, `kubectl`), un compte **GitHub**, **Git** installé, **Python 3.12** sur votre PC, au moins **6 Go** de mémoire pour le cluster
> **Fil rouge :** la même application Iris, dont le **modèle** est désormais géré par un registre MLflow (versions, alias, barrière de qualité) et dont le **code** est testé, construit, publié et déployé automatiquement par GitHub Actions
> **Plateformes :** 🪟 **Windows** : Docker Desktop (Kubernetes activé) + VS Code + PowerShell · 🐧 **Ubuntu** 22.04 / 24.04 : Docker Engine + minikube + VS Code + bash
> **Droits d'auteur :** © 2026 Dr. Ing. Maher HENI. Tous droits réservés. Toute modification ou diffusion de cet atelier est soumise à l'autorisation écrite de l'auteur.

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Préparer le projet, le cluster et le dépôt GitHub](#tâche-1-préparer-le-projet-le-cluster-et-le-dépôt-github)
- [Tâche 2. Déployer le serveur MLflow dans Kubernetes](#tâche-2-déployer-le-serveur-mlflow-dans-kubernetes)
- [Tâche 3. Suivre des expériences depuis votre PC](#tâche-3-suivre-des-expériences-depuis-votre-pc)
- [Tâche 4. Enregistrer les modèles et appliquer une barrière de qualité](#tâche-4-enregistrer-les-modèles-et-appliquer-une-barrière-de-qualité)
- [Tâche 5. Servir le modèle depuis le registre](#tâche-5-servir-le-modèle-depuis-le-registre)
- [Tâche 6. Intégration continue avec GitHub Actions](#tâche-6-intégration-continue-avec-github-actions)
- [Tâche 7. Déploiement continu avec un runner auto-hébergé](#tâche-7-déploiement-continu-avec-un-runner-auto-hébergé)
- [Tâche 8. Publier un nouveau modèle par pipeline et nettoyer](#tâche-8-publier-un-nouveau-modèle-par-pipeline-et-nettoyer)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

À l'Atelier 06, Kubernetes a automatisé l'**exploitation** de l'application : auto-guérison, mises à jour progressives, mise à l'échelle. Mais deux étapes restaient entièrement manuelles :

- **Le modèle** était entraîné pendant le `docker build` : impossible de savoir quels paramètres avaient produit le modèle en production, de comparer des essais, ou de changer de modèle sans reconstruire l'image.
- **Le code** était construit et déployé à la main depuis votre PC : rien ne garantissait que les tests avaient été lancés, ni que l'image déployée correspondait à un commit précis.

Cet atelier sépare et automatise **deux cycles de vie** :

| | Cycle de vie du **code** | Cycle de vie du **modèle** |
|---|---|---|
| Déclencheur | Un `git push` sur `main` | Une demande de nouveau modèle (nouvelles données, nouvel algorithme) |
| Outil | **GitHub Actions** (CI/CD) + registre d'images **ghcr.io** | **MLflow** : suivi des expériences + **registre de modèles** |
| Version | Image taguée avec le commit (`sha-1a2b3c4`) | Version de modèle (`iris-classifier` v1, v2…) et **alias** (`champion`, `challenger`, `previous`) |
| Contrôle qualité | Lint, tests unitaires, tests ML, smoke test après déploiement | **Barrière de qualité** : le challenger doit battre le champion |
| Retour arrière | `kubectl rollout undo` automatique si le smoke test échoue | Déplacer l'alias `champion` vers la version précédente |

Le lien entre les deux : le **service modèle** ne contient plus de modèle. Au démarrage, il demande au registre MLflow « quelle version porte l'alias `champion` ? » et la télécharge. Changer de modèle ne demande donc **aucune reconstruction d'image**.

### Architecture

```mermaid
flowchart LR
    subgraph GH["GitHub"]
        REPO["Dépôt privé<br/>mlops-cicd-lab"]
        GHA["GitHub Actions<br/>runners hébergés"]
        GHCR[("ghcr.io<br/>images taguées sha-…")]
        REPO --> GHA --> GHCR
    end
    subgraph PC["Votre PC"]
        DEV["VS Code + Git<br/>scripts training/"]
        RUN["Runner auto-hébergé<br/>label iris-lab"]
        subgraph K8S["Cluster Kubernetes (Docker Desktop ou minikube)"]
            subgraph NSM["namespace mlflow"]
                MLF["Serveur MLflow<br/>UI + registre :30500"]
                MDB[("PostgreSQL MLflow<br/>+ volume artefacts")]
                MLF --> MDB
            end
            subgraph NSI["namespace iris"]
                FE["frontend :30080"] --> BE["backend"] --> MS["model-service"]
                BE --> DB[("PostgreSQL app")]
            end
            MS -- "charge models:/iris-classifier@champion" --> MLF
        end
    end
    DEV -- "git push" --> REPO
    DEV -- "train.py / promote.py" --> MLF
    GHA -- "job deploy" --> RUN
    RUN -- "kubectl apply -k" --> NSI
    GHCR -- "images" --> NSI
```

| Composant | Où ? | Rôle |
|---|---|---|
| Serveur **MLflow** | Kubernetes, namespace `mlflow`, NodePort **30500** | Interface web, API de suivi, **registre de modèles**, stockage des fichiers de modèles (artefacts) |
| PostgreSQL MLflow | Kubernetes, namespace `mlflow` | Expériences, runs, métriques, versions et alias des modèles |
| Application Iris | Kubernetes, namespace `iris`, NodePort **30080** | Celle de l'Atelier 06 ; le `model-service` lit le registre |
| Scripts `training/` | Votre PC (puis le runner) | Entraîner, enregistrer, promouvoir, revenir en arrière |
| **GitHub Actions** (runners hébergés) | Cloud GitHub | Lint, tests, construction et publication des images |
| **ghcr.io** | Cloud GitHub | Registre d'images Docker (GitHub Container Registry) |
| **Runner auto-hébergé** | Votre PC | Exécute les jobs qui doivent atteindre votre cluster local (déploiement, publication de modèle) |

### Windows ou Ubuntu

Comme à l'Atelier 06, l'atelier se réalise au choix sous **Windows** ou sous **Ubuntu** ; les fichiers et les résultats sont les mêmes.

| | 🪟 Windows | 🐧 Ubuntu |
|---|---|---|
| Cluster | Kubernetes de **Docker Desktop** (contexte `docker-desktop`) | **minikube** (contexte `minikube`) |
| Terminal et scripts | PowerShell, `scripts/*.ps1` | bash, `scripts/*.sh` |
| Images construites localement | Visibles directement par le cluster | Construites **dans** minikube (`eval $(minikube docker-env)`) |
| MLflow depuis le PC | `http://localhost:30500` | `http://<IP minikube>:30500` |
| Application depuis le PC | `http://localhost:30080` | `http://<IP minikube>:30080` |
| Environnement Python | `py -3.12 -m venv .venv` puis `.\.venv\Scripts\Activate.ps1` | `python3 -m venv .venv` puis `source .venv/bin/activate` |
| Runner GitHub auto-hébergé | `config.cmd` / `run.cmd`, **PowerShell 7** requis | `config.sh` / `run.sh` |

Dans chaque tâche, les commandes sont données **deux fois** : **🪟 Sur Windows (PowerShell)** et **🐧 Sur Ubuntu (bash)**. Quand elles sont strictement identiques, un seul bloc est marqué **🪟 🐧 Windows et Ubuntu**. Les fichiers des workflows GitHub Actions sont **communs** aux deux plateformes.

### Vocabulaire

| Terme | Définition simple |
|---|---|
| **Expérience** / **run** (MLflow) | Une expérience regroupe des essais ; un **run** est un essai d'entraînement, avec ses **paramètres**, ses **métriques** et ses **artefacts** (fichiers produits, dont le modèle) |
| **Suivi (tracking)** | Enregistrer automatiquement chaque run dans le serveur MLflow pour pouvoir les comparer et les reproduire |
| **Registre de modèles** | Catalogue des modèles « officiels » : un **modèle enregistré** (`iris-classifier`) a des **versions** numérotées (1, 2, 3…), chacune liée au run qui l'a produite |
| **Alias** | Étiquette mobile qui pointe vers **une** version : `champion` (en production), `challenger` (candidat), `previous` (pour le retour arrière). On déploie un alias, pas un numéro |
| **Tag de version** | Information libre sur une version ; ici `validation_status` : `pending`, `approved`, `rejected`, `rolled_back` |
| **Barrière de qualité** | Contrôle automatique qui autorise ou refuse une promotion (précision minimale, pas de régression) |
| **skops** | Format d'enregistrement **sûr** des modèles scikit-learn, utilisé par défaut par MLflow : contrairement à `pickle`, charger un fichier ne peut pas exécuter de code arbitraire |
| **CI** (intégration continue) | À chaque push : lint, tests, construction. Un échec bloque la suite |
| **CD** (déploiement continu) | Après une CI réussie sur `main` : déploiement automatique, vérification, retour arrière si besoin |
| **Workflow** / **job** / **step** | Un workflow GitHub Actions (fichier YAML dans `.github/workflows/`) contient des jobs, eux-mêmes composés d'étapes |
| **Runner** | Machine qui exécute un job : **hébergé** (machine virtuelle fournie par GitHub) ou **auto-hébergé** (votre PC) |
| **ghcr.io** | GitHub Container Registry : registre d'images Docker lié à votre compte GitHub |
| **`GITHUB_TOKEN`** | Jeton créé automatiquement pour chaque exécution d'un workflow, avec les permissions déclarées dans le fichier |
| **Secret** / **variable** (GitHub) | Valeurs stockées dans les réglages du dépôt et injectées dans les workflows ; les secrets sont masqués dans les journaux |
| **PAT** | *Personal Access Token* : jeton personnel GitHub à droits limités (ici, lire les paquets) |
| **Overlay Kustomize** | Petit `kustomization.yaml` qui réutilise une base (`k8s/`) en modifiant quelques éléments (ici, les images) |

### Les deux pipelines

```mermaid
sequenceDiagram
    participant D as Développeur
    participant G as GitHub Actions (hébergé)
    participant R as ghcr.io
    participant S as Runner auto-hébergé (PC)
    participant K as Cluster (namespace iris)
    D->>G: git push sur main
    G->>G: job test : ruff, pytest (backend + ML), kustomize
    G->>R: job build : 3 images taguées sha-xxxxxxx
    G->>S: job deploy (si CD_ENABLED)
    S->>K: kubectl apply -k (overlay avec les images ghcr.io)
    S->>K: Job smoke-test
    alt smoke test en échec
        S->>K: kubectl rollout undo (composants modifiés)
    end
```

```mermaid
sequenceDiagram
    participant U as Vous (bouton Run workflow)
    participant S as Runner auto-hébergé (PC)
    participant M as Registre MLflow
    participant K as model-service
    U->>S: workflow Model release (algorithme, paramètres)
    S->>M: train.py : nouvelle version, alias challenger
    S->>M: promote.py : challenger meilleur que champion ?
    alt rejeté
        M-->>S: tag rejected, le pipeline s'arrête (production inchangée)
    else approuvé
        S->>M: alias champion -> nouvelle version, previous -> ancienne
        S->>K: kubectl rollout restart (les pods chargent le nouveau champion)
        S->>K: smoke test (rollback du modèle si échec)
    end
```

### Objectifs pédagogiques

1. Déployer un serveur MLflow (PostgreSQL + artefacts) dans Kubernetes et le sécuriser (hôtes autorisés, utilisateur non-root).
2. Suivre et comparer des expériences d'entraînement.
3. Utiliser le **registre de modèles** : versions, **alias**, tags, barrière de qualité, retour arrière.
4. Découpler le **code** (image) du **modèle** (registre) : servir le `champion` sans reconstruire l'image.
5. Écrire une **CI** GitHub Actions : lint, tests unitaires, tests ML, validation des manifestes, construction et publication d'images sur ghcr.io.
6. Mettre en place un **CD** vers un cluster local avec un runner auto-hébergé, un smoke test et un **retour arrière automatique**.
7. Automatiser la **publication d'un modèle** (entraînement → barrière → promotion → déploiement → test).

### Base technique

| Composant | Version / remarque |
|---|---|
| Cluster | 🪟 Kubernetes de Docker Desktop · 🐧 minikube (pilote `docker`), avec **6 Go** de mémoire |
| MLflow | **3.18.2** (serveur : image `mlops-mlflow:3.18.2` ; service modèle : `mlflow-skinny`, le client léger) |
| scikit-learn | **1.6.1**, identique à l'entraînement et dans l'image du service modèle |
| Format des modèles | **skops** (défaut de MLflow 3.x pour scikit-learn) |
| CI/CD | GitHub Actions : `actions/checkout@v7`, `actions/setup-python@v7`, `astral-sh/setup-uv@v7`, `docker/build-push-action@v7`, `azure/setup-kubectl@v5` |
| Registre d'images | `ghcr.io/<votre-login>/iris-frontend`, `iris-backend`, `iris-model-service` |
| Linter | `ruff` (configuration dans `pyproject.toml`) |

> ⚠️ Les mots de passe sont des valeurs d'exemple pour un **environnement local d'apprentissage**. Le serveur MLflow de cet atelier **n'a pas d'authentification** : il ne doit être accessible que depuis votre PC.

### Livrables

- Un dépôt GitHub **privé** `mlops-cicd-lab` avec le code, les manifestes et deux workflows.
- Un serveur MLflow dans le namespace `mlflow`, avec au moins 4 runs comparés et un modèle `iris-classifier` ayant plusieurs versions, les alias `champion` et `previous`, et une version `rejected`.
- Une exécution **verte** du workflow `CI-CD` (test, build, deploy), une exécution **rouge** bloquée par les tests, et un déploiement annulé automatiquement par le smoke test.
- Une exécution du workflow `Model release` refusée par la barrière de qualité et une acceptée.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Arborescence finale

```text
mlops-cicd-lab/
├── .github/workflows/
│   ├── ci-cd.yml                     # test -> build/push -> deploy (runner auto-hébergé)
│   └── model-release.yml             # train -> barrière -> promotion -> redémarrage -> test
├── .gitignore
├── pyproject.toml                    # configuration de ruff
├── app/
│   ├── frontend/                     # inchangé (Atelier 06)
│   ├── backend/                      # inchangé (Atelier 06)
│   └── model-service/                # charge le "champion" depuis MLflow (Tâche 5)
├── training/
│   ├── requirements.txt
│   ├── iris_data.py                  # découpage train/test commun
│   ├── train.py                      # entraînement + suivi + enregistrement (challenger)
│   ├── promote.py                    # barrière de qualité -> champion
│   ├── rollback.py                   # retour au modèle précédent
│   └── tests/                        # tests ML (MLflow temporaire)
├── mlflow/                           # image du serveur MLflow
│   ├── Dockerfile
│   └── requirements.txt
├── k8s-mlflow/                       # manifestes du serveur MLflow (namespace mlflow)
├── k8s/                              # manifestes de l'application (namespace iris)
├── scripts/
│   ├── build-images.ps1 / .sh
│   ├── deploy-mlflow.ps1 / .sh
│   ├── deploy.ps1 / .sh
│   ├── status.ps1 / .sh
│   ├── smoke-test-in-cluster.ps1 / .sh
│   ├── teardown.ps1 / .sh
│   └── cd_deploy.py                  # étape CD (Python : identique Windows/Ubuntu)
└── tests/
    ├── smoke_test.py
    └── load_test.py
```

> ℹ️ **ZIP compagnon :** tous les fichiers sont fournis dans leur version finale, sauf `k8s/secret.env` et `k8s-mlflow/secret.env` (créés à partir des fichiers `.example`).

---

## Tâche 1. Préparer le projet, le cluster et le dépôt GitHub

### Objectif

Créer le projet à partir de l'Atelier 06, repartir d'un cluster propre avec assez de mémoire, et publier le projet dans un dépôt GitHub **privé**.

### Explication du concept

Le projet reprend l'Atelier 06 (application + manifestes + scripts) et ajoute trois dossiers : `training/` (cycle de vie du modèle), `mlflow/` et `k8s-mlflow/` (serveur MLflow), plus `.github/workflows/` (CI/CD). Les éléments propres à l'Atelier 06 qui ne servent plus sont supprimés : l'énoncé, le HPA, le correctif de metrics-server et le `train.py` du service modèle (l'entraînement quitte l'image).

Le dépôt doit être **privé** : à la Tâche 7, un runner installé sur votre PC exécutera les jobs de ce dépôt. Dans un dépôt public, n'importe qui pourrait proposer une *pull request* dont le code s'exécuterait sur votre machine.

MLflow ajoute environ 1 Go de mémoire au cluster : il faut **6 Go** pour l'ensemble. Sous Ubuntu, la mémoire d'un cluster minikube existant ne peut pas être modifiée : on le recrée.

### Instructions pas à pas

1. Repartir d'un cluster propre :
   - **🪟 Windows :** Docker Desktop → **Settings → Resources** : au moins **6 Go** de mémoire ; supprimer l'application de l'Atelier 06 (namespace `iris`).
   - **🐧 Ubuntu :** recréer minikube avec 6 Go (le cluster de l'Atelier 06 est supprimé).
2. Copier le projet de l'Atelier 06 dans `mlops-cicd-lab`, supprimer les fichiers inutiles, créer les nouveaux dossiers.
3. Créer `pyproject.toml` et remplacer `.gitignore`.
4. Créer un dépôt **privé** vide `mlops-cicd-lab` sur GitHub (bouton **New repository**, sans README ni `.gitignore`), puis y pousser le projet.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl config current-context                    # docker-desktop
kubectl delete namespace iris --ignore-not-found  # application de l'Atelier 06

cd ..
robocopy mlops-k8s-lab mlops-cicd-lab /E /XD .git venv .venv __pycache__ .pytest_cache
cd mlops-cicd-lab
code .
Remove-Item Atelier06_Kubernetes_Application_IA.md, k8s\extras\hpa-model-service.yaml, k8s\extras\metrics-server-insecure-tls.json, app\model-service\train.py -ErrorAction SilentlyContinue
mkdir training\tests, mlflow, k8s-mlflow, .github\workflows

git --version
git init -b main
```

**🐧 Sur Ubuntu (bash) :**

```bash
minikube delete                                   # le cluster de l'Atelier 06 (4 Go) est supprimé
minikube start --driver=docker --cpus=2 --memory=6144
kubectl config current-context                    # minikube

cd ..
rsync -a --exclude .git --exclude venv --exclude .venv --exclude __pycache__ --exclude .pytest_cache mlops-k8s-lab/ mlops-cicd-lab/
cd mlops-cicd-lab
code .
rm -f Atelier06_Kubernetes_Application_IA.md k8s/extras/hpa-model-service.yaml k8s/extras/metrics-server-insecure-tls.json app/model-service/train.py
mkdir -p training/tests mlflow k8s-mlflow .github/workflows

git --version
git init -b main
```

`pyproject.toml` (configuration du linter `ruff`, utilisé par la CI) :

```toml
# Configuration of the linter used in CI:  ruff check .
[tool.ruff]
line-length = 120
target-version = "py312"
extend-exclude = ["build"]

[tool.ruff.lint]
select = ["E", "F", "W"]
```

`.gitignore` (remplace celui de l'Atelier 06) :

```text
# Secrets (copy the *.example files)
k8s/secret.env
k8s-mlflow/secret.env
.env
# Python
venv/
.venv/
__pycache__/
*.pyc
.pytest_cache/
.ruff_cache/
# MLflow local files (when a test or a script runs without a server)
mlruns/
mlartifacts/
mlflow.db
# Generated by scripts/cd_deploy.py
build/
```

Premier commit et publication. Remplacez `<votre-login>` par votre identifiant GitHub ; à la première connexion, Git ouvre une fenêtre d'authentification GitHub (ou demande un jeton).

**🪟 🐧 Windows et Ubuntu** (commandes identiques en PowerShell et en bash) :

```powershell
git config --global user.name "Votre Nom"          # si ce n'est pas déjà fait
git config --global user.email "vous@exemple.com"
git add .
git status --short
git commit -m "Atelier 07: base Kubernetes de l'Atelier 06"
git remote add origin https://github.com/<votre-login>/mlops-cicd-lab.git
git push -u origin main
```

### Résultats attendus

- 🪟 `namespace "iris" deleted` (ou rien si l'Atelier 06 a déjà été nettoyé). 🐧 `minikube start` se termine par `Done!`.
- Le dossier `mlops-cicd-lab` contient `app/`, `k8s/`, `scripts/`, `tests/`, et les dossiers vides `training/`, `mlflow/`, `k8s-mlflow/`, `.github/workflows/`.
- `git status --short` ne liste **ni** `k8s/secret.env` **ni** de dossier `venv` ; `git push` se termine par `branch 'main' set up to track 'origin/main'`.
- Sur GitHub, le dépôt affiche le cadenas **Private** et contient vos fichiers.

### Pourquoi est-ce important ?

Un dépôt Git est le point de départ de toute automatisation : chaque version du code a un identifiant (le commit), et c'est ce commit qui étiquettera les images. Choisir un dépôt privé dès le début évite une faille classique des runners auto-hébergés.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `git: command not found` / `git n'est pas reconnu` | Git absent | 🪟 `winget install --id Git.Git -e` puis rouvrez le terminal · 🐧 `sudo apt install git` |
| `remote: Repository not found` | Mauvais login ou dépôt non créé | Vérifiez l'URL ; créez le dépôt sur GitHub (vide) |
| `Authentication failed` | Mot de passe GitHub refusé (non accepté pour Git) | Utilisez la fenêtre de connexion GitHub, ou un jeton (PAT) à la place du mot de passe |
| `k8s/secret.env` apparaît dans `git status` | `.gitignore` non remplacé | Remplacez-le ; `git rm --cached k8s/secret.env` |
| 🐧 `minikube start` : mémoire insuffisante | PC avec moins de 8 Go | Essayez `--memory=5120`, fermez les autres applications |
| 🪟 Impossible de régler 6 Go | Docker Desktop avec WSL 2 : mémoire gérée par WSL | Réglez `memory=6GB` dans `%UserProfile%\.wslconfig` (section `[wsl2]`), puis `wsl --shutdown` et relancez Docker Desktop |

---

## Tâche 2. Déployer le serveur MLflow dans Kubernetes

### Objectif

Construire l'image du serveur MLflow et le déployer dans le namespace `mlflow`, avec sa base PostgreSQL et un volume pour les fichiers de modèles.

### Explication du concept

Le serveur MLflow joue trois rôles : **interface web**, **API** de suivi et de registre, et **proxy des artefacts**. Avec `--serve-artifacts`, les fichiers de modèles transitent **par le serveur**, qui les range sur son volume `/mlartifacts` : les clients (votre PC, le runner, le service modèle) n'ont besoin que de l'adresse du serveur, jamais d'un accès direct au stockage. Les métadonnées (runs, métriques, versions, alias) vont dans PostgreSQL.

Quatre réglages méritent une explication :

| Réglage | Pourquoi |
|---|---|
| `MLFLOW_SERVER_ALLOWED_HOSTS` | MLflow refuse par défaut les requêtes dont l'en-tête `Host` n'est ni `localhost` ni une IP privée (protection contre le *DNS rebinding*). Le service modèle appelle `http://mlflow.mlflow:5000` : sans cette variable, il recevrait `403 Invalid Host header`. La liste autorise les noms internes du Service, `localhost` et les IP privées, et rien d'autre |
| `MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false` | MLflow 3.x lance par défaut un exécuteur de tâches de fond (une dizaine de processus, environ 3 Go de mémoire) dont cet atelier n'a pas besoin. Désactivé, le serveur tient dans environ 500 Mo |
| `MLFLOW_DISABLE_TELEMETRY=true` | Désactive l'envoi de statistiques d'usage anonymes à MLflow |
| `strategy: Recreate` | Le volume des artefacts est `ReadWriteOnce` : un seul pod peut l'utiliser. Lors d'une mise à jour, l'ancien pod est arrêté **avant** de créer le nouveau |

Deux **initContainers** préparent le démarrage : `fix-permissions` donne le volume (créé par `root`) à l'utilisateur `mlflow` (uid 10001), et `wait-for-db` attend PostgreSQL, car MLflow crée ses tables au premier démarrage.

### Instructions pas à pas

1. Créer `mlflow/requirements.txt` et `mlflow/Dockerfile`, puis construire l'image `mlops-mlflow:3.18.2`.
2. Créer les manifestes `k8s-mlflow/` et le fichier `k8s-mlflow/secret.env`.
3. Créer les scripts `deploy-mlflow`, puis déployer.
4. Ouvrir l'interface MLflow.

### Commandes

`mlflow/requirements.txt` :

```text
mlflow==3.18.2
psycopg2-binary==2.9.13
```

`mlflow/Dockerfile` :

```dockerfile
# MLflow tracking server + Model Registry (PostgreSQL backend, artifacts on a volume).
#   docker build -t mlops-mlflow:3.18.2 mlflow
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MLFLOW_DISABLE_TELEMETRY=true \
    MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

RUN useradd --create-home --uid 10001 mlflow \
 && mkdir -p /mlartifacts \
 && chown 10001:10001 /mlartifacts
USER 10001
WORKDIR /home/mlflow

EXPOSE 5000

# The full command line (database URI, artifact storage...) is given by Kubernetes.
CMD ["mlflow", "server", "--host", "0.0.0.0", "--port", "5000"]
```

`k8s-mlflow/00-namespace.yaml` :

```yaml
# MLflow (tracking + Model Registry) lives in its own namespace: it is shared
# infrastructure, independent from the application in the "iris" namespace.
apiVersion: v1
kind: Namespace
metadata:
  name: mlflow
```

`k8s-mlflow/secret.env.example` :

```text
POSTGRES_USER=mlflow
POSTGRES_PASSWORD=change_me_please
POSTGRES_DB=mlflow
```

`k8s-mlflow/10-mlflow-db.yaml` :

```yaml
# PostgreSQL for MLflow: experiments, runs, metrics, registered models, aliases.
apiVersion: v1
kind: Service
metadata:
  name: mlflow-db
  labels:
    app: mlflow-db
spec:
  clusterIP: None
  selector:
    app: mlflow-db
  ports:
    - name: postgres
      port: 5432
      targetPort: postgres
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: mlflow-db
  labels:
    app: mlflow-db
spec:
  serviceName: mlflow-db
  replicas: 1
  selector:
    matchLabels:
      app: mlflow-db
  template:
    metadata:
      labels:
        app: mlflow-db
    spec:
      containers:
        - name: postgres
          image: postgres:16-alpine
          ports:
            - name: postgres
              containerPort: 5432
          envFrom:
            - secretRef:
                name: mlflow-db-secret
          env:
            - name: PGDATA
              value: /var/lib/postgresql/data/pgdata
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
          readinessProbe:
            exec:
              command: ["sh", "-c", "pg_isready -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\""]
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            exec:
              command: ["sh", "-c", "pg_isready -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\""]
            initialDelaySeconds: 30
            periodSeconds: 10
            failureThreshold: 6
          resources:
            requests:
              cpu: 50m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
```

`k8s-mlflow/20-mlflow-server.yaml` :

```yaml
# MLflow server: web UI + REST API + Model Registry + artifact proxy.
# Model files are stored on a persistent volume and served THROUGH the server
# (--serve-artifacts): clients only need the server URL, no direct storage access.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: mlflow-artifacts
  labels:
    app: mlflow
spec:
  accessModes: ["ReadWriteOnce"]
  resources:
    requests:
      storage: 2Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mlflow
  labels:
    app: mlflow
spec:
  replicas: 1
  strategy:
    type: Recreate              # ReadWriteOnce volume: never two pods at the same time
  selector:
    matchLabels:
      app: mlflow
  template:
    metadata:
      labels:
        app: mlflow
    spec:
      initContainers:
        # The volume is created owned by root: give it to the "mlflow" user (uid 10001).
        - name: fix-permissions
          image: mlops-mlflow:3.18.2
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "chown -R 10001:10001 /mlartifacts"]
          securityContext:
            runAsUser: 0
          volumeMounts:
            - name: artifacts
              mountPath: /mlartifacts
        # Wait for PostgreSQL (MLflow creates its tables at the first start).
        - name: wait-for-db
          image: mlops-mlflow:3.18.2
          imagePullPolicy: IfNotPresent
          command:
            - python
            - -c
            - |
              import socket, time
              while True:
                  try:
                      socket.create_connection(("mlflow-db", 5432), timeout=2).close()
                      print("OK mlflow-db:5432", flush=True)
                      break
                  except OSError as exc:
                      print("waiting for mlflow-db -", type(exc).__name__, flush=True)
                      time.sleep(2)
      containers:
        - name: mlflow
          image: mlops-mlflow:3.18.2
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 5000
          env:
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: mlflow-db-secret
                  key: POSTGRES_USER
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: mlflow-db-secret
                  key: POSTGRES_PASSWORD
            - name: POSTGRES_DB
              valueFrom:
                secretKeyRef:
                  name: mlflow-db-secret
                  key: POSTGRES_DB
            - name: BACKEND_STORE_URI
              value: postgresql+psycopg2://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@mlflow-db:5432/$(POSTGRES_DB)
            # MLflow rejects unknown "Host" headers (protection against DNS rebinding).
            # Allowed: the in-cluster names of the Service, and localhost / private IPs
            # used from your PC (NodePort 30500).
            - name: MLFLOW_SERVER_ALLOWED_HOSTS
              value: "mlflow,mlflow:*,mlflow.mlflow,mlflow.mlflow:*,mlflow.mlflow.svc,mlflow.mlflow.svc:*,mlflow.mlflow.svc.cluster.local:*,localhost,localhost:*,127.0.0.1:*,192.168.*,10.*,172.*"
          args:
            - mlflow
            - server
            - --host=0.0.0.0
            - --port=5000
            - --workers=1
            - --backend-store-uri=$(BACKEND_STORE_URI)
            - --default-artifact-root=mlflow-artifacts:/
            - --artifacts-destination=/mlartifacts
            - --serve-artifacts
          volumeMounts:
            - name: artifacts
              mountPath: /mlartifacts
          startupProbe:                 # first start: creation of the database tables
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 20
            timeoutSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
      volumes:
        - name: artifacts
          persistentVolumeClaim:
            claimName: mlflow-artifacts
---
# NodePort 30500: MLflow UI and API from your PC (Windows: localhost:30500, Ubuntu: <minikube ip>:30500).
# Inside the cluster: http://mlflow.mlflow:5000
apiVersion: v1
kind: Service
metadata:
  name: mlflow
  labels:
    app: mlflow
spec:
  type: NodePort
  selector:
    app: mlflow
  ports:
    - name: http
      port: 5000
      targetPort: http
      nodePort: 30500
```

`k8s-mlflow/kustomization.yaml` :

```yaml
# MLflow tracking server + Model Registry.
#   kubectl apply -f k8s-mlflow/00-namespace.yaml   (once)
#   kubectl apply -k k8s-mlflow
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: mlflow

labels:
  - pairs:
      app.kubernetes.io/part-of: mlflow
    includeSelectors: false

resources:
  - 10-mlflow-db.yaml
  - 20-mlflow-server.yaml

secretGenerator:
  - name: mlflow-db-secret
    envs:
      - secret.env

images:
  - name: mlops-mlflow
    newTag: "3.18.2"
```

**🪟 Sur Windows** — `scripts/deploy-mlflow.ps1` :

```powershell
<#
.SYNOPSIS
  Deploy (or update) the MLflow server in the "mlflow" namespace and wait until it is ready.
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    if (-not (Test-Path "k8s-mlflow/secret.env")) {
        Copy-Item "k8s-mlflow/secret.env.example" "k8s-mlflow/secret.env"
        Write-Warning "k8s-mlflow/secret.env created from secret.env.example: change the password."
    }

    Invoke-Step "Namespace mlflow" { kubectl apply -f k8s-mlflow/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s-mlflow)" { kubectl apply -k k8s-mlflow }
    Invoke-Step "Waiting for statefulset/mlflow-db" { kubectl -n mlflow rollout status statefulset/mlflow-db --timeout=180s }
    Invoke-Step "Waiting for deployment/mlflow" { kubectl -n mlflow rollout status deployment/mlflow --timeout=300s }

    kubectl -n mlflow get pods,svc,pvc
    Write-Host "MLflow ready: http://localhost:30500" -ForegroundColor Green
    Write-Host 'For the training scripts:  $env:MLFLOW_TRACKING_URI = "http://localhost:30500"'
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/deploy-mlflow.sh` :

```bash
#!/usr/bin/env bash
# Deploy (or update) the MLflow server in the "mlflow" namespace.   Usage: ./scripts/deploy-mlflow.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f k8s-mlflow/secret.env ]; then
  cp k8s-mlflow/secret.env.example k8s-mlflow/secret.env
  echo "WARNING: k8s-mlflow/secret.env created from secret.env.example: change the password."
fi

echo "==> Namespace mlflow";  kubectl apply -f k8s-mlflow/00-namespace.yaml
echo "==> Manifests";         kubectl apply -k k8s-mlflow
echo "==> Waiting for statefulset/mlflow-db"
kubectl -n mlflow rollout status statefulset/mlflow-db --timeout=180s
echo "==> Waiting for deployment/mlflow"
kubectl -n mlflow rollout status deployment/mlflow --timeout=300s

kubectl -n mlflow get pods,svc,pvc
if [ "$(kubectl config current-context)" = "minikube" ]; then
  url="http://$(minikube ip):30500"
else
  url="http://localhost:30500"
fi
echo "MLflow ready: $url"
echo "For the training scripts:  export MLFLOW_TRACKING_URI=$url"
```

Construire l'image et déployer :

**🪟 Sur Windows (PowerShell) :**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
docker build -t mlops-mlflow:3.18.2 mlflow
Copy-Item k8s-mlflow\secret.env.example k8s-mlflow\secret.env
code k8s-mlflow\secret.env                         # changez le mot de passe
.\scripts\deploy-mlflow.ps1
kubectl -n mlflow logs deploy/mlflow --tail 5
Start-Process http://localhost:30500
```

**🐧 Sur Ubuntu (bash) :**

```bash
chmod +x scripts/*.sh
eval $(minikube docker-env)                        # construire DANS minikube
docker build -t mlops-mlflow:3.18.2 mlflow
cp k8s-mlflow/secret.env.example k8s-mlflow/secret.env
code k8s-mlflow/secret.env                         # changez le mot de passe
./scripts/deploy-mlflow.sh
kubectl -n mlflow logs deploy/mlflow --tail 5
xdg-open "http://$(minikube ip):30500"
```

### Résultats attendus

- Le build installe MLflow 3.18.2 (premier build : quelques minutes) ; `docker images mlops-mlflow` affiche le tag `3.18.2`.
- `deployment "mlflow" successfully rolled out` ; `kubectl -n mlflow get pods` affiche `mlflow-db-0` et `mlflow-…` en `1/1 Running` ; les PVC `data-mlflow-db-0` et `mlflow-artifacts` sont `Bound`.
- Le pod `mlflow` passe par `Init:0/2`, `Init:1/2`, puis `Running` ; son premier démarrage prend 30 à 60 secondes (création des tables).
- Les journaux contiennent `Uvicorn running on http://0.0.0.0:5000`.
- L'interface MLflow s'ouvre ; l'onglet **Experiments** contient l'expérience `Default`, l'onglet **Models** est vide.

### Pourquoi est-ce important ?

Un serveur de suivi **partagé** (et non des fichiers `mlruns/` sur chaque PC) est ce qui permet à une équipe, à la CI et à la production de voir les mêmes expériences et les mêmes modèles. C'est la « source de vérité » des modèles, comme Git l'est pour le code.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Pod `mlflow` en `Init:1/2` pendant longtemps | PostgreSQL MLflow pas prêt | `kubectl -n mlflow logs deploy/mlflow -c wait-for-db` ; `kubectl -n mlflow get pods` |
| `CrashLoopBackOff`, journaux `password authentication failed` | `secret.env` modifié après la création du volume | `kubectl delete namespace mlflow`, puis relancez le script |
| `OOMKilled` | Exécuteur de tâches actif ou mémoire trop basse | Vérifiez `MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false` dans le Dockerfile, reconstruisez |
| `PermissionError: … /mlartifacts` | initContainer `fix-permissions` absent | Recopiez `20-mlflow-server.yaml` en entier |
| `ErrImagePull` sur `mlops-mlflow:3.18.2` | Image absente du moteur du cluster | 🐧 `eval $(minikube docker-env)` puis reconstruisez · 🪟 vérifiez `docker images mlops-mlflow` |
| Page `localhost:30500` / `<IP minikube>:30500` injoignable | Service absent ou réseau | `kubectl -n mlflow get svc mlflow` ; sinon `kubectl -n mlflow port-forward svc/mlflow 5000:5000` et utilisez `http://localhost:5000` |

---

## Tâche 3. Suivre des expériences depuis votre PC

### Objectif

Créer l'environnement d'entraînement sur votre PC, lancer plusieurs entraînements suivis par MLflow et les comparer dans l'interface.

### Explication du concept

`train.py` entraîne un modèle et enregistre dans MLflow, au sein de l'expérience `iris-classifier` :

- les **paramètres** (`model_type`, `n_estimators`, `C`…) avec `mlflow.log_params` ;
- les **métriques** sur le jeu de test (`test_accuracy`, `test_f1_macro`) avec `mlflow.log_metrics` ;
- le **modèle** lui-même (artefact) avec `mlflow.sklearn.log_model`, accompagné de sa **signature** (forme des entrées et des sorties) et d'un exemple d'entrée.

Le client MLflow trouve le serveur grâce à la variable d'environnement **`MLFLOW_TRACKING_URI`**. Le découpage train/test est fixé dans `iris_data.py` (`random_state=42`) : tous les modèles sont évalués sur **les mêmes** 30 fleurs, condition indispensable pour les comparer. Les étiquettes sont les **noms** des espèces : le modèle prédit directement `setosa`, `versicolor` ou `virginica`.

MLflow enregistre les modèles scikit-learn au format **skops** : contrairement à `pickle`, charger un fichier skops ne peut pas exécuter de code caché. Les types que skops ne connaît pas doivent être déclarés « de confiance » : c'est le rôle de `TRUSTED_TYPES` pour la structure interne des forêts aléatoires.

Dans cette tâche, l'option `--no-register` limite l'enregistrement au **suivi** : rien n'entre encore dans le registre.

### Instructions pas à pas

1. Créer `training/requirements.txt`, `training/iris_data.py` et `training/train.py`.
2. Créer et activer un environnement virtuel Python 3.12, installer les dépendances.
3. Définir `MLFLOW_TRACKING_URI`.
4. Lancer quatre entraînements avec des paramètres différents.
5. Les comparer dans l'interface MLflow.

### Commandes

`training/requirements.txt` :

```text
# Training environment (your PC, the CI runner and the self-hosted runner).
# scikit-learn is pinned to the SAME version as the model-service image:
# a model must be loaded with the version that created it.
mlflow==3.18.2
scikit-learn==1.6.1
pytest>=8.0
```

`training/iris_data.py` :

```python
"""Iris dataset with a FIXED train/test split, shared by train.py and promote.py.

The labels are the species NAMES ("setosa", ...): the model predicts names directly,
so the serving code needs no extra mapping file.
"""
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def load_splits():
    """Return X_train, X_test, y_train, y_test (always the same split)."""
    iris = load_iris()
    labels = iris.target_names[iris.target]
    return train_test_split(iris.data, labels, test_size=0.2, random_state=42, stratify=labels)
```

`training/train.py` :

```python
"""Train an Iris classifier, track the run in MLflow and register a new model version.

The new version receives the alias "challenger". It does NOT go to production:
promote.py decides (quality gate).

Usage:
    python train.py --model logreg
    python train.py --model rf --n-estimators 200 --max-depth 3
    python train.py --model rf --no-register          # tracking only

The MLflow server is given by the MLFLOW_TRACKING_URI environment variable.
"""
import argparse
import sys

import mlflow
import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.models import infer_signature
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

from iris_data import load_splits

EXPERIMENT = "iris-classifier"
MODEL_NAME = "iris-classifier"


# MLflow saves scikit-learn models with "skops", a SAFE format (unlike pickle, loading a
# file cannot run arbitrary code). Types that skops does not trust by default must be
# listed explicitly: here, the internal tree structure of random forests.
TRUSTED_TYPES = {"rf": ["sklearn.tree._tree.Tree"], "logreg": None}


def build_model(args):
    if args.model == "rf":
        params = {"n_estimators": args.n_estimators, "max_depth": args.max_depth, "random_state": 42}
        return RandomForestClassifier(**params), params
    params = {"C": args.C, "max_iter": 1000, "random_state": 42}
    return LogisticRegression(**params), params


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Train and register an Iris classifier")
    parser.add_argument("--model", choices=["rf", "logreg"], default="logreg")
    parser.add_argument("--n-estimators", type=int, default=100)
    parser.add_argument("--max-depth", type=int, default=None)
    parser.add_argument("--C", type=float, default=1.0)
    parser.add_argument("--no-register", action="store_true", help="track the run without registering")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    X_train, X_test, y_train, y_test = load_splits()
    model, params = build_model(args)

    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(run_name=f"{args.model}") as run:
        mlflow.log_param("model_type", type(model).__name__)
        mlflow.log_params(params)

        model.fit(X_train, y_train)
        predictions = model.predict(X_test)
        metrics = {
            "test_accuracy": accuracy_score(y_test, predictions),
            "test_f1_macro": f1_score(y_test, predictions, average="macro"),
        }
        mlflow.log_metrics(metrics)

        signature = infer_signature(X_train, model.predict(X_train))
        info = mlflow.sklearn.log_model(
            model,
            name="model",
            signature=signature,
            input_example=X_train[:3],
            skops_trusted_types=TRUSTED_TYPES[args.model],
            registered_model_name=None if args.no_register else MODEL_NAME,
        )

        print(f"Run {run.info.run_id}: {type(model).__name__} {params}")
        print(f"Test accuracy: {metrics['test_accuracy']:.3f} | F1 macro: {metrics['test_f1_macro']:.3f}")

    if args.no_register:
        return None

    version = info.registered_model_version
    client = MlflowClient()
    client.set_model_version_tag(MODEL_NAME, version, "validation_status", "pending")
    client.set_registered_model_alias(MODEL_NAME, "challenger", version)
    print(f"Registered {MODEL_NAME} version {version} with alias 'challenger'")
    return version


if __name__ == "__main__":
    main(sys.argv[1:])
```

**🪟 Sur Windows (PowerShell) :**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r training/requirements.txt

$env:MLFLOW_TRACKING_URI = "http://localhost:30500"   # à refaire dans chaque nouveau terminal
$env:MLFLOW_DISABLE_TELEMETRY = "true"

cd training
python train.py --model rf --no-register
python train.py --model rf --n-estimators 10 --max-depth 2 --no-register
python train.py --model logreg --C 0.01 --no-register
python train.py --model logreg --C 1.0 --no-register
cd ..
```

**🐧 Sur Ubuntu (bash) :**

```bash
sudo apt install -y python3-venv                    # si absent
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r training/requirements.txt

export MLFLOW_TRACKING_URI="http://$(minikube ip):30500"   # à refaire dans chaque nouveau terminal
export MLFLOW_DISABLE_TELEMETRY=true

cd training
python train.py --model rf --no-register
python train.py --model rf --n-estimators 10 --max-depth 2 --no-register
python train.py --model logreg --C 0.01 --no-register
python train.py --model logreg --C 1.0 --no-register
cd ..
```

Dans l'interface MLflow : **Experiments → iris-classifier**, cochez les quatre runs, puis **Compare**. Ajoutez la colonne `test_accuracy` dans la liste des runs et triez.

### Résultats attendus

- Chaque commande affiche `View run … at: http://…:30500/#/experiments/…`, puis `Test accuracy`.
- Précisions sur le jeu de test : `rf` (100 arbres) **0.900**, `rf` 10 arbres profondeur 2 **0.933**, `logreg` C=0.01 **0.800**, `logreg` C=1.0 **0.967**.
- L'expérience `iris-classifier` contient 4 runs nommés `rf` ou `logreg`. Dans un run : onglet **Parameters**, **Metrics**, et **Artifacts** → dossier du modèle avec `MLmodel`, la signature et le fichier `.skops`.
- La vue **Compare** affiche les paramètres côte à côte et un graphique des métriques.
- L'onglet **Models** est toujours vide (`--no-register`).

### Pourquoi est-ce important ?

Sans suivi, la question « quels paramètres ont donné ce modèle ? » n'a pas de réponse fiable. Le suivi rend chaque modèle **traçable** (run, paramètres, données, code) et **comparable**, ce qui est la base d'une décision de mise en production.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ConnectionError` / `Max retries exceeded` | `MLFLOW_TRACKING_URI` absente ou serveur arrêté | Redéfinissez la variable dans ce terminal ; `kubectl -n mlflow get pods` |
| `403 … Invalid Host header` | Adresse non autorisée par le serveur | Utilisez `localhost` (🪟) ou l'IP de minikube (🐧), pas un nom personnalisé |
| 🪟 `py : Le terme 'py' n'est pas reconnu` | Lanceur Python absent | Installez Python 3.12 depuis python.org (case « py launcher ») ou `winget install Python.Python.3.12` |
| 🪟 `Activate.ps1 cannot be loaded` | Politique d'exécution | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| 🐧 `error: externally-managed-environment` | `pip` lancé hors de l'environnement virtuel | `source .venv/bin/activate`, puis relancez |
| `UntrustedTypesFoundException` | Type non déclaré pour skops | Vérifiez `TRUSTED_TYPES` et le paramètre `skops_trusted_types` dans `train.py` |
| `OptimizeWarning: Unknown solver options` | Avertissement de SciPy | Sans conséquence |

---

## Tâche 4. Enregistrer les modèles et appliquer une barrière de qualité

### Objectif

Enregistrer des versions du modèle dans le registre, les promouvoir automatiquement avec une barrière de qualité, refuser un mauvais modèle, et tester tout cela sans serveur avec `pytest`.

### Explication du concept

Sans `--no-register`, `train.py` crée une **nouvelle version** du modèle enregistré `iris-classifier`, lui met le tag `validation_status=pending` et l'alias **`challenger`**. Une version enregistrée n'est **pas** en production : c'est l'alias **`champion`** qui désigne le modèle servi.

`promote.py` est la **barrière de qualité**. Il **réévalue** le challenger et le champion sur le jeu de test (sans se fier aveuglément aux métriques enregistrées), puis applique deux règles :

1. précision du challenger ≥ `--min-accuracy` (0,9 par défaut) ;
2. précision du challenger ≥ précision du champion (pas de régression).

S'il accepte : `champion` → challenger, `previous` → ancien champion, tag `approved`, **code de sortie 0**. S'il refuse : tag `rejected`, champion inchangé, **code de sortie 1**. Ce code de sortie est essentiel : dans un pipeline CI/CD, une étape qui renvoie 1 **arrête** le pipeline.

`rollback.py` déplace `champion` vers la version `previous` (ou `--to-version N`).

Les tests `training/tests/test_training.py` vérifient ces règles contre un **MLflow temporaire** (fichier SQLite dans un dossier temporaire) : ils tournent sans serveur, donc aussi dans la CI (Tâche 6).

### Instructions pas à pas

1. Créer `training/promote.py`, `training/rollback.py` et les tests.
2. Lancer les tests ML en local.
3. Enregistrer un premier modèle et le promouvoir (version 1).
4. Enregistrer un meilleur modèle et le promouvoir (version 2).
5. Enregistrer un mauvais modèle : il doit être refusé (version 3).
6. Observer versions, alias et tags dans l'interface MLflow.

### Commandes

`training/promote.py` :

```python
"""Quality gate: promote the "challenger" model version to "champion" if it is good enough.

Rules (both must pass):
  1. challenger accuracy on the test set >= --min-accuracy
  2. challenger accuracy >= current champion accuracy (no regression)

On success: alias "champion" -> challenger, alias "previous" -> old champion (for rollback),
            tag validation_status=approved, exit code 0.
On failure: tag validation_status=rejected, champion unchanged, exit code 1
            (a CI/CD step that runs this script stops the pipeline).

Usage:  python promote.py --min-accuracy 0.9
"""
import argparse
import sys

import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from sklearn.metrics import accuracy_score

from iris_data import load_splits

MODEL_NAME = "iris-classifier"


def get_version(client, alias):
    try:
        return client.get_model_version_by_alias(MODEL_NAME, alias)
    except MlflowException:
        return None


def evaluate(version, X_test, y_test):
    """Re-evaluate a registered version on the test set (do not trust logged metrics blindly)."""
    model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version.version}")
    return accuracy_score(y_test, model.predict(X_test))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Promote challenger to champion (quality gate)")
    parser.add_argument("--min-accuracy", type=float, default=0.9)
    args = parser.parse_args(argv)

    client = MlflowClient()
    _, X_test, _, y_test = load_splits()

    challenger = get_version(client, "challenger")
    if challenger is None:
        print("No model version with alias 'challenger': run train.py first.")
        return 1
    champion = get_version(client, "champion")

    challenger_acc = evaluate(challenger, X_test, y_test)
    print(f"Challenger: version {challenger.version}, accuracy {challenger_acc:.3f}")

    reasons = []
    if challenger_acc < args.min_accuracy:
        reasons.append(f"accuracy {challenger_acc:.3f} < minimum {args.min_accuracy:.3f}")
    if champion is not None and champion.version != challenger.version:
        champion_acc = evaluate(champion, X_test, y_test)
        print(f"Champion:   version {champion.version}, accuracy {champion_acc:.3f}")
        if challenger_acc < champion_acc:
            reasons.append(f"accuracy {challenger_acc:.3f} < champion {champion_acc:.3f}")
    else:
        print("Champion:   none yet")

    if reasons:
        client.set_model_version_tag(MODEL_NAME, challenger.version, "validation_status", "rejected")
        print("REJECTED: " + "; ".join(reasons))
        return 1

    if champion is not None and champion.version != challenger.version:
        client.set_registered_model_alias(MODEL_NAME, "previous", champion.version)
    client.set_registered_model_alias(MODEL_NAME, "champion", challenger.version)
    client.set_model_version_tag(MODEL_NAME, challenger.version, "validation_status", "approved")
    print(f"APPROVED: version {challenger.version} is now 'champion'")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

`training/rollback.py` :

```python
"""Move the "champion" alias back to the "previous" version (or to --to-version N).

After this, restart the model service so that its pods load the champion again:
    kubectl -n iris rollout restart deployment/model-service
"""
import argparse
import sys

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

MODEL_NAME = "iris-classifier"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Roll the champion alias back")
    parser.add_argument("--to-version", help="version to restore (default: alias 'previous')")
    args = parser.parse_args(argv)

    client = MlflowClient()
    try:
        current = client.get_model_version_by_alias(MODEL_NAME, "champion")
        target = args.to_version or client.get_model_version_by_alias(MODEL_NAME, "previous").version
    except MlflowException as exc:
        print(f"Rollback impossible: {exc}")
        return 1

    client.set_registered_model_alias(MODEL_NAME, "champion", target)
    client.set_registered_model_alias(MODEL_NAME, "previous", current.version)
    client.set_model_version_tag(MODEL_NAME, current.version, "validation_status", "rolled_back")
    client.set_model_version_tag(MODEL_NAME, target, "validation_status", "approved")
    print(f"'champion' moved from version {current.version} to version {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

`training/tests/conftest.py` :

```python
import sys
from pathlib import Path

# Make train.py, promote.py, rollback.py and iris_data.py importable from the tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
```

`training/tests/test_training.py` :

```python
"""End-to-end test of train.py + promote.py + rollback.py against a TEMPORARY MLflow
(SQLite file in a temporary folder): no server needed, so it also runs in CI.

Run from the training folder:  python -m pytest -q
"""
import mlflow
import pytest
from mlflow import MlflowClient

import promote
import rollback
import train


@pytest.fixture(autouse=True)
def local_mlflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)                       # artifacts go to tmp_path/mlruns
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    yield


def aliases(version):
    return MlflowClient().get_model_version(train.MODEL_NAME, version).aliases


def test_train_registers_a_challenger():
    version = train.main(["--model", "logreg"])
    assert version == 1
    assert "challenger" in aliases(1)


def test_first_good_model_becomes_champion():
    train.main(["--model", "logreg"])
    assert promote.main(["--min-accuracy", "0.9"]) == 0
    assert "champion" in aliases(1)


def test_worse_model_is_rejected_and_champion_kept():
    train.main(["--model", "logreg"])                 # accuracy 0.967
    promote.main([])
    train.main(["--model", "rf"])                     # accuracy 0.900 -> worse
    assert promote.main([]) == 1
    assert "champion" in aliases(1)
    tags = MlflowClient().get_model_version(train.MODEL_NAME, 2).tags
    assert tags["validation_status"] == "rejected"


def test_too_low_accuracy_is_rejected():
    train.main(["--model", "rf", "--n-estimators", "1", "--max-depth", "1"])
    assert promote.main(["--min-accuracy", "0.99"]) == 1


def test_rollback_restores_previous_champion():
    train.main(["--model", "rf"])                     # v1, 0.900
    promote.main([])
    train.main(["--model", "logreg"])                 # v2, 0.967 -> champion, v1 -> previous
    assert promote.main([]) == 0
    assert "champion" in aliases(2) and "previous" in aliases(1)
    assert rollback.main([]) == 0
    assert "champion" in aliases(1) and "previous" in aliases(2)
    tags = {v: MlflowClient().get_model_version(train.MODEL_NAME, v).tags["validation_status"] for v in (1, 2)}
    assert tags == {1: "approved", 2: "rolled_back"}
```

L'environnement virtuel doit être actif et `MLFLOW_TRACKING_URI` définie (Tâche 3).

**🪟 Sur Windows (PowerShell) :**

```powershell
cd training
python -m pytest -q

python train.py --model rf
python promote.py
python train.py --model logreg
python promote.py
python train.py --model rf --n-estimators 1 --max-depth 1
python promote.py
echo "Code de sortie : $LASTEXITCODE"
cd ..
```

**🐧 Sur Ubuntu (bash) :**

```bash
cd training
python -m pytest -q

python train.py --model rf
python promote.py
python train.py --model logreg
python promote.py
python train.py --model rf --n-estimators 1 --max-depth 1
python promote.py
echo "Code de sortie : $?"
cd ..
```

Dans l'interface MLflow : onglet **Models → iris-classifier**. Observez la colonne **Aliases** et, dans chaque version, les **Tags** et le lien vers le run d'origine.

### Résultats attendus

- `pytest` : `5 passed` (enregistrement, première promotion, rejet d'un modèle moins bon, seuil minimal, retour arrière), en une trentaine de secondes.
- Version 1 (`rf`, 0.900) : `Registered iris-classifier version 1 with alias 'challenger'`, puis `Champion: none yet` et `APPROVED: version 1 is now 'champion'`.
- Version 2 (`logreg`, 0.967) : `Champion: version 1, accuracy 0.900` puis `APPROVED: version 2 is now 'champion'`.
- Version 3 (1 arbre, profondeur 1, 0.667) : `REJECTED: accuracy 0.667 < minimum 0.900; accuracy 0.667 < champion 0.967` et `Code de sortie : 1`.
- Dans **Models** : version 1 avec l'alias `previous` et le tag `approved`, version 2 avec `champion` et `approved`, version 3 avec `challenger` et `rejected`.

### Pourquoi est-ce important ?

Le registre répond à la question « **quel** modèle est en production, **pourquoi**, et **lequel** remettre en cas de problème ? ». La barrière de qualité remplace un jugement humain fragile (« il a l'air meilleur ») par une règle explicite, testée, et applicable automatiquement.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: No module named 'iris_data'` | Script lancé depuis un autre dossier | `cd training` avant `python train.py` / `pytest` |
| `No model version with alias 'challenger'` | Aucun enregistrement | Lancez `train.py` **sans** `--no-register` |
| `RESOURCE_DOES_NOT_EXIST: Registered Model … not found` | Registre vide | Même solution |
| Tests : `database is locked` | Antivirus / dossier synchronisé (OneDrive) | Lancez le projet depuis un dossier non synchronisé |
| Le champion n'a pas changé alors que les précisions sont égales | Comportement normal | La règle est « ≥ » : un challenger **égal** est accepté |

---

## Tâche 5. Servir le modèle depuis le registre

### Objectif

Modifier le service modèle pour qu'il charge le `champion` depuis MLflow, déployer l'application, puis changer de modèle en production **sans reconstruire d'image**.

### Explication du concept

Le service modèle ne contient plus de modèle. Au démarrage, il :

1. demande au registre quelle **version** porte l'alias `champion` (`get_model_version_by_alias`) ;
2. charge **cette version précise** (`models:/iris-classifier/<n°>`) : le numéro réellement servi est connu et affiché par `/health` ;
3. réessaie pendant une minute si le registre n'est pas encore joignable, puis s'arrête (Kubernetes le redémarrera).

Le modèle est chargé **une fois**, au démarrage. Pour servir un nouveau champion, on **redémarre** les pods : `kubectl rollout restart` remplace les pods un par un (mise à jour progressive de l'Atelier 06), sans coupure. On sépare ainsi :

| Changement | Action |
|---|---|
| Nouveau **code** | Nouvelle image → nouveau tag → mise à jour du Deployment (Tâche 7) |
| Nouveau **modèle** | Déplacer l'alias `champion` → `rollout restart` (Tâche 8) |

L'image utilise **`mlflow-skinny`**, le client léger de MLflow (sans le serveur ni l'interface) : environ 300 Mo de dépendances au lieu de 760 Mo. `pandas` est ajouté car `mlflow.sklearn` en a besoin même avec le client léger. La configuration (adresse du registre, nom du modèle, alias) vient d'une ConfigMap : un service de **test** pourrait servir l'alias `challenger` avec la même image.

Les images de l'application prennent le tag **`local`** : ce sont les images construites sur votre PC. À la Tâche 7, la CD les remplacera par les images de ghcr.io.

### Instructions pas à pas

1. Remplacer `requirements.txt`, `Dockerfile`, `.dockerignore` et `app/main.py` du service modèle.
2. Mettre à jour `k8s/20-model-service.yaml`, `k8s/kustomization.yaml` et le tag des images (`local`) dans `30-backend.yaml`, `40-frontend.yaml` et `extras/smoke-test-job.yaml`.
3. Mettre à jour les scripts `build-images` et `status`.
4. Construire les images et déployer l'application.
5. Vérifier la version servie, revenir à la version précédente, puis revenir à la version 2.

### Commandes

`app/model-service/requirements.txt` :

```text
# Serving image: the LIGHT MLflow client (mlflow-skinny) is enough to read the registry.
# scikit-learn and skops are pinned to the versions used for training;
# pandas is needed by mlflow.sklearn even with mlflow-skinny.
mlflow-skinny==3.18.2
scikit-learn==1.6.1
skops==0.16.0
pandas==3.1.2
fastapi>=0.115,<1.0
uvicorn>=0.30,<1.0
```

`app/model-service/app/main.py` :

```python
"""Iris classifier served as a REST API with FastAPI.

The model is NOT inside the image any more: at startup, the service asks the MLflow
Model Registry which version carries the alias MODEL_ALIAS (default "champion"),
then downloads and loads that version. Changing the alias + restarting the pods
deploys another model WITHOUT rebuilding the image.

Environment variables:
    MLFLOW_TRACKING_URI   e.g. http://mlflow.mlflow:5000
    MODEL_NAME            default "iris-classifier"
    MODEL_ALIAS           default "champion"
"""
import os
import socket
import time

import mlflow.sklearn
import sklearn
from fastapi import FastAPI
from mlflow import MlflowClient
from pydantic import BaseModel, Field

MODEL_NAME = os.getenv("MODEL_NAME", "iris-classifier")
MODEL_ALIAS = os.getenv("MODEL_ALIAS", "champion")


def load_from_registry(retries: int = 30, delay: float = 2.0):
    """Resolve the alias to a version number, then load THAT version (traceability)."""
    client = MlflowClient()
    for attempt in range(1, retries + 1):
        try:
            version = client.get_model_version_by_alias(MODEL_NAME, MODEL_ALIAS)
            model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version.version}")
            run = client.get_run(version.run_id)
            print(f"[registry] loaded {MODEL_NAME} version {version.version} (alias {MODEL_ALIAS})", flush=True)
            return model, version, run
        except Exception as exc:  # registry not reachable yet, alias missing...
            print(f"[registry] attempt {attempt}/{retries} failed: {type(exc).__name__}: {exc}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Cannot load models:/{MODEL_NAME}@{MODEL_ALIAS} from the registry")


# Loaded ONCE at startup: if the registry or the alias is missing, the app refuses to start.
model, model_version, run = load_from_registry()
CLASS_NAMES = [str(c) for c in model.classes_]

app = FastAPI(title="Iris classifier", version="2.0.0")


class IrisFeatures(BaseModel):
    sepal_length: float = Field(gt=0, lt=20, description="Sepal length in cm", examples=[5.1])
    sepal_width: float = Field(gt=0, lt=20, description="Sepal width in cm", examples=[3.5])
    petal_length: float = Field(gt=0, lt=20, description="Petal length in cm", examples=[1.4])
    petal_width: float = Field(gt=0, lt=20, description="Petal width in cm", examples=[0.2])


@app.get("/")
def root():
    return {"message": "Iris classifier API. See /docs for the interactive documentation."}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_name": MODEL_NAME,
        "model_alias": MODEL_ALIAS,
        "model_version": model_version.version,
        "model": type(model).__name__,
        "run_id": model_version.run_id,
        "test_accuracy": run.data.metrics.get("test_accuracy"),
        "sklearn_version": sklearn.__version__,
        "pod": socket.gethostname(),
    }


@app.post("/predict")
def predict(features: IrisFeatures):
    row = [[features.sepal_length, features.sepal_width,
            features.petal_length, features.petal_width]]
    label = str(model.predict(row)[0])
    proba = model.predict_proba(row)[0]
    return {
        "prediction": label,
        "class_id": CLASS_NAMES.index(label),
        "probabilities": {name: round(float(p), 3) for name, p in zip(CLASS_NAMES, proba)},
    }
```

`app/model-service/Dockerfile` :

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MLFLOW_DISABLE_TELEMETRY=true

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Only the API code: the model is downloaded from the MLflow registry at startup.
COPY app ./app

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`app/model-service/.dockerignore` :

```text
.git
.gitignore
venv/
.venv/
__pycache__/
*.pyc
.pytest_cache/
*.md
```

`k8s/20-model-service.yaml` :

```yaml
# C3 - Model service (FastAPI): loads the "champion" model from the MLflow Model Registry
# at startup. Stateless, so a Deployment with 2 replicas.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: model-service
  labels:
    app: model-service
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1            # at most 1 extra pod during an update
      maxUnavailable: 0      # never fewer ready pods than "replicas"
  selector:
    matchLabels:
      app: model-service
  template:
    metadata:
      labels:
        app: model-service
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: model-service
          image: iris-model-service:local
          imagePullPolicy: IfNotPresent
          envFrom:
            - configMapRef:
                name: model-config           # MLFLOW_TRACKING_URI, MODEL_NAME, MODEL_ALIAS
          ports:
            - name: http
              containerPort: 8000
          startupProbe:                    # download + load of the model from MLflow (with retries)
            httpGet:
              path: /health
              port: http
            periodSeconds: 3
            failureThreshold: 40
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
          lifecycle:
            preStop:                           # let the Service stop sending traffic BEFORE the pod stops
              exec:
                command: ["sleep", "5"]
          securityContext:
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: model-service
  labels:
    app: model-service
spec:
  type: ClusterIP            # internal only (no port on your PC)
  selector:
    app: model-service
  ports:
    - name: http
      port: 8000
      targetPort: http
```

`k8s/kustomization.yaml` :

```yaml
# Kustomize: assembles all the manifests of the application.
#   kubectl apply -f k8s/00-namespace.yaml   -> once, before the first deployment
#   kubectl apply -k k8s        -> create / update everything (idempotent)
#   kubectl delete -k k8s       -> delete the application, KEEP the database PVC   (~ docker compose down)
#   kubectl delete ns iris      -> delete EVERYTHING, data included                 (~ docker compose down -v)
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: iris

labels:
  - pairs:
      app.kubernetes.io/part-of: iris-app
    includeSelectors: false

# The namespace (00-namespace.yaml) is deliberately NOT listed here: see above.
resources:
  - 10-db.yaml
  - 20-model-service.yaml
  - 30-backend.yaml
  - 40-frontend.yaml

# Secret built from k8s/secret.env (NOT committed: copy secret.env.example).
# Kustomize adds a hash suffix to the name: when the content changes, the pods
# that use it are automatically restarted (rolling update).
secretGenerator:
  - name: postgres-secret
    envs:
      - secret.env

configMapGenerator:
  - name: backend-config
    literals:
      - MODEL_SERVICE_URL=http://model-service:8000
  # Where the model service finds its model: the MLflow registry (other namespace)
  - name: model-config
    literals:
      - MLFLOW_TRACKING_URI=http://mlflow.mlflow:5000
      - MODEL_NAME=iris-classifier
      - MODEL_ALIAS=champion
      - MLFLOW_DISABLE_TELEMETRY=true
  - name: frontend-nginx
    files:
      - default.conf=config/nginx.conf

# Images built on your PC (tag "local"). The CD pipeline (Tâche 7) replaces them with
# the images published by CI on ghcr.io, tagged with the commit (sha-xxxxxxx).
images:
  - name: iris-frontend
    newTag: local
  - name: iris-backend
    newTag: local
  - name: iris-model-service
    newTag: local
```

Dans `k8s/30-backend.yaml` (2 fois), `k8s/40-frontend.yaml` et `k8s/extras/smoke-test-job.yaml`, remplacez le tag `1.0` des images par `local` : `iris-backend:local`, `iris-frontend:local`.

**🪟 Sur Windows** — `scripts/build-images.ps1` :

```powershell
<#
.SYNOPSIS
  Build the images of the lab (application + MLflow server) for the local cluster.
.EXAMPLE
  .\scripts\build-images.ps1
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)   # run from the mlops-k8s-lab folder
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    Invoke-Step "iris-frontend:local" { docker build -t iris-frontend:local app/frontend }
    Invoke-Step "iris-backend:local" { docker build -t iris-backend:local app/backend }
    Invoke-Step "iris-model-service:local" { docker build -t iris-model-service:local app/model-service }
    Invoke-Step "mlops-mlflow:3.18.2 (MLflow server)" { docker build -t mlops-mlflow:3.18.2 mlflow }

    docker images --filter "reference=iris-*"
    docker images --filter "reference=mlops-mlflow"
    Write-Host "Images ready. With kind: kind load docker-image <image>. With minikube: minikube image load <image>." -ForegroundColor Green
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/build-images.sh` :

```bash
#!/usr/bin/env bash
# Build the images of the lab (application + MLflow server).   Usage: ./scripts/build-images.sh
set -euo pipefail
cd "$(dirname "$0")/.."            # run from the mlops-k8s-lab folder

# With minikube, the cluster has its OWN Docker engine: build the images inside it
# (same effect as running: eval $(minikube docker-env) before the script)
if [ "$(kubectl config current-context 2>/dev/null)" = "minikube" ] && [ -z "${MINIKUBE_ACTIVE_DOCKERD:-}" ]; then
  echo "==> minikube detected: building inside the minikube Docker engine"
  eval "$(minikube docker-env)"
fi

echo "==> iris-frontend:local";       docker build -t iris-frontend:local app/frontend
echo "==> iris-backend:local";        docker build -t iris-backend:local app/backend
echo "==> iris-model-service:local";  docker build -t iris-model-service:local app/model-service
echo "==> mlops-mlflow:3.18.2 (MLflow server)"
docker build -t mlops-mlflow:3.18.2 mlflow

docker images --filter "reference=iris-*"
docker images --filter "reference=mlops-mlflow"
echo "Images ready. With kind instead of minikube: kind load docker-image <image>."
```

**🪟 Sur Windows** — `scripts/status.ps1` :

```powershell
<#
.SYNOPSIS
  Show the state of MLflow and of the application (pods, images, volumes, recent events).
#>
Write-Host "--- MLflow (namespace mlflow) ---" -ForegroundColor Cyan
kubectl -n mlflow get pods,svc,pvc
Write-Host "--- Application (namespace iris) ---" -ForegroundColor Cyan
kubectl -n iris get deployments,statefulsets -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get deployments -o jsonpath="{range .items[*]}{.metadata.name}{'  '}{.spec.template.spec.containers[0].image}{'\n'}{end}"
kubectl -n iris get services,pvc
Write-Host "--- Last 10 events ---" -ForegroundColor Cyan
kubectl -n iris get events --sort-by=.lastTimestamp | Select-Object -Last 10
```

**🐧 Sur Ubuntu** — `scripts/status.sh` :

```bash
#!/usr/bin/env bash
# Show the state of MLflow and of the application (pods, images, volumes, recent events).
echo "--- MLflow (namespace mlflow) ---"
kubectl -n mlflow get pods,svc,pvc
echo "--- Application (namespace iris) ---"
kubectl -n iris get deployments,statefulsets -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get deployments -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.spec.template.spec.containers[0].image}{"\n"}{end}'
kubectl -n iris get services,pvc
echo "--- Last 10 events ---"
kubectl -n iris get events --sort-by=.lastTimestamp | tail -n 10
```

Construire, déployer et changer de modèle (environnement virtuel actif, `MLFLOW_TRACKING_URI` définie) :

**🪟 Sur Windows (PowerShell) :**

```powershell
.\scripts\build-images.ps1
.\scripts\deploy.ps1
.\scripts\status.ps1

$health = "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
kubectl -n iris exec deploy/backend -- python -c $health
python tests/smoke_test.py

# Retour au modèle précédent (version 1)
python training/rollback.py
kubectl -n iris rollout restart deployment/model-service
kubectl -n iris rollout status deployment/model-service
kubectl -n iris exec deploy/backend -- python -c $health

# Retour à la version 2
python training/rollback.py --to-version 2
kubectl -n iris rollout restart deployment/model-service
kubectl -n iris rollout status deployment/model-service
kubectl -n iris exec deploy/backend -- python -c $health
```

**🐧 Sur Ubuntu (bash) :**

```bash
eval $(minikube docker-env)
./scripts/build-images.sh
./scripts/deploy.sh
./scripts/status.sh
export BASE_URL="http://$(minikube ip):30080"

health="import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
kubectl -n iris exec deploy/backend -- python -c "$health"
python tests/smoke_test.py

# Retour au modèle précédent (version 1)
python training/rollback.py
kubectl -n iris rollout restart deployment/model-service
kubectl -n iris rollout status deployment/model-service
kubectl -n iris exec deploy/backend -- python -c "$health"

# Retour à la version 2
python training/rollback.py --to-version 2
kubectl -n iris rollout restart deployment/model-service
kubectl -n iris rollout status deployment/model-service
kubectl -n iris exec deploy/backend -- python -c "$health"
```

### Résultats attendus

- `build-images` construit `iris-frontend:local`, `iris-backend:local`, `iris-model-service:local` et `mlops-mlflow:3.18.2` (ce dernier vient du cache).
- `deploy` : les quatre composants `successfully rolled out` ; `status` montre les images `iris-…:local`.
- `/health` : `"model_alias": "champion"`, `"model_version": "2"`, `"model": "LogisticRegression"`, `"test_accuracy": 0.9666…`, et le nom du pod.
- `smoke_test.py` : `ALL TESTS PASSED`.
- Après `rollback.py` : `'champion' moved from version 2 to version 1` ; après le redémarrage, `/health` affiche `"model_version": "1"` et `RandomForestClassifier`. Aucune image n'a été reconstruite.
- Après `--to-version 2` : de nouveau la version 2. Dans MLflow, la version 2 est `champion` avec le tag `approved`, la version 1 porte l'alias `previous` et le tag `rolled_back` (elle a quitté la production).

### Pourquoi est-ce important ?

Découpler code et modèle permet à deux équipes (développement, data science) de livrer à leur rythme, et rend le retour arrière d'un modèle **instantané**. La contrepartie : le registre devient une dépendance de production. S'il est indisponible, les pods déjà démarrés continuent de servir, mais les **nouveaux** pods ne peuvent pas démarrer.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Pods `model-service` en `CrashLoopBackOff` ou bloqués avant `1/1` | Pas de champion, ou registre injoignable | `kubectl -n iris logs deploy/model-service` : lisez les lignes `[registry] attempt …` ; faites la Tâche 4 |
| Journaux : `403 … Invalid Host header` | `MLFLOW_SERVER_ALLOWED_HOSTS` incomplète | Vérifiez la variable dans `20-mlflow-server.yaml` ; `kubectl apply -k k8s-mlflow` |
| Journaux : `ModuleNotFoundError: No module named 'pandas'` | `requirements.txt` incomplet | Ajoutez `pandas`, reconstruisez `iris-model-service:local` |
| Journaux : `UntrustedTypesFoundException` | Modèle enregistré sans types de confiance | Réentraînez avec le `train.py` de la Tâche 3 |
| `/health` montre toujours l'ancienne version | Pods non redémarrés | `kubectl -n iris rollout restart deployment/model-service` |
| `ErrImagePull` sur `iris-…:local` | 🐧 images construites hors de minikube | `eval $(minikube docker-env)` puis `./scripts/build-images.sh` |
| `deploy` : `timed out waiting` sur `model-service` | Même cause que la première ligne | Idem |

---

## Tâche 6. Intégration continue avec GitHub Actions

### Objectif

Écrire le workflow `CI-CD` : à chaque push et pull request, lint, tests et validation des manifestes ; sur `main`, construction et publication des trois images sur ghcr.io. Observer une CI qui **bloque** un changement défectueux.

### Explication du concept

Un **workflow** est un fichier YAML dans `.github/workflows/`. GitHub l'exécute à chaque événement listé dans `on:` (`push`, `pull_request`, `workflow_dispatch` pour un lancement manuel). Il contient des **jobs** qui tournent sur des **runners** ; `needs:` définit leur ordre.

| Job | Runner | Rôle |
|---|---|---|
| `meta` | hébergé | Calcule le préfixe des images (`ghcr.io/<login en minuscules>`), le tag (`sha-` + 7 premiers caractères du commit) et s'il faut publier (seulement un push sur `main`) |
| `test` | hébergé | `ruff check .`, tests du backend, **tests ML** (MLflow temporaire), `kubectl kustomize` sur les deux dossiers de manifestes |
| `build` | hébergé | Une **matrice** : les 3 images construites en parallèle, publiées sur ghcr.io si `push=true`, avec un cache de couches (`type=gha`) |
| `deploy` | **auto-hébergé** | Tâche 7 ; ignoré tant que la variable `CD_ENABLED` ne vaut pas `true` |

Points de sécurité :

- `permissions: contents: read` au niveau du workflow : par défaut, le `GITHUB_TOKEN` ne peut que **lire** le dépôt. Seul le job `build` reçoit `packages: write`, pour publier les images.
- Une **pull request** exécute `test` et `build` mais **ne publie rien** et **ne déploie rien** : le code non relu n'atteint jamais le registre ni le cluster.
- Le tag `sha-xxxxxxx` relie chaque image à **un commit précis** : on sait toujours quel code tourne. Le tag `main` désigne simplement la dernière image publiée.

### Instructions pas à pas

1. Créer `.github/workflows/ci-cd.yml`, vérifier en local que `ruff` ne signale rien, puis pousser.
2. Suivre l'exécution dans l'onglet **Actions** du dépôt.
3. Retrouver les images publiées (**votre profil GitHub → Packages**).
4. Simuler une régression dans une branche, ouvrir une pull request, constater que la CI échoue, puis fermer la pull request.

### Commandes

`.github/workflows/ci-cd.yml` :

```yaml
# CI/CD of the Iris application.
#   test   : lint + unit tests + ML tests + manifest validation   (every push and pull request)
#   build  : build the 3 images; on "main", push them to ghcr.io  (tag = sha-<commit>)
#   deploy : on "main", deploy to YOUR local cluster through the self-hosted runner,
#            smoke test, automatic rollback on failure.
#            Enabled only when the repository variable CD_ENABLED is "true" (Tâche 7).
name: CI-CD

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  meta:
    name: Compute image names
    runs-on: ubuntu-latest
    outputs:
      prefix: ${{ steps.meta.outputs.prefix }}
      tag: ${{ steps.meta.outputs.tag }}
      push: ${{ steps.meta.outputs.push }}
    steps:
      - id: meta
        shell: bash
        run: |
          owner="${GITHUB_REPOSITORY_OWNER,,}"          # ghcr.io requires lowercase names
          echo "prefix=ghcr.io/${owner}" >> "$GITHUB_OUTPUT"
          echo "tag=sha-${GITHUB_SHA::7}" >> "$GITHUB_OUTPUT"
          if [ "${GITHUB_EVENT_NAME}" != "pull_request" ] && [ "${GITHUB_REF}" = "refs/heads/main" ]; then
            echo "push=true" >> "$GITHUB_OUTPUT"
          else
            echo "push=false" >> "$GITHUB_OUTPUT"
          fi

  test:
    name: Lint and tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: |
            training/requirements.txt
            app/backend/requirements.txt

      - name: Install dependencies
        run: pip install -r training/requirements.txt ruff

      - name: Lint (ruff)
        run: ruff check .

      - name: Unit tests - backend validation
        working-directory: app/backend
        run: python -m pytest -q

      - name: ML tests - train, quality gate, rollback (temporary MLflow)
        working-directory: training
        run: python -m pytest -q

      - uses: azure/setup-kubectl@v5

      - name: Validate Kubernetes manifests (kustomize build)
        run: |
          cp k8s/secret.env.example k8s/secret.env
          cp k8s-mlflow/secret.env.example k8s-mlflow/secret.env
          kubectl kustomize k8s > /dev/null
          kubectl kustomize k8s-mlflow > /dev/null
          echo "Manifests OK"

  build:
    name: Build image ${{ matrix.image }}
    needs: [meta, test]
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write              # push to ghcr.io with the automatic GITHUB_TOKEN
    strategy:
      matrix:
        include:
          - image: iris-frontend
            context: app/frontend
          - image: iris-backend
            context: app/backend
          - image: iris-model-service
            context: app/model-service
    steps:
      - uses: actions/checkout@v7

      - uses: docker/setup-buildx-action@v4

      - name: Log in to ghcr.io
        if: needs.meta.outputs.push == 'true'
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build (and push on main)
        uses: docker/build-push-action@v7
        with:
          context: ${{ matrix.context }}
          push: ${{ needs.meta.outputs.push == 'true' }}
          tags: |
            ${{ needs.meta.outputs.prefix }}/${{ matrix.image }}:${{ needs.meta.outputs.tag }}
            ${{ needs.meta.outputs.prefix }}/${{ matrix.image }}:main
          labels: |
            org.opencontainers.image.source=${{ github.server_url }}/${{ github.repository }}
            org.opencontainers.image.revision=${{ github.sha }}
          cache-from: type=gha,scope=${{ matrix.image }}
          cache-to: type=gha,mode=max,scope=${{ matrix.image }}

  deploy:
    name: Deploy to the local cluster
    needs: [meta, build]
    if: needs.meta.outputs.push == 'true' && vars.CD_ENABLED == 'true'
    runs-on: [self-hosted, iris-lab]      # the runner installed on YOUR PC (Tâche 7)
    concurrency:
      group: local-cluster                # never two deployments at the same time
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@v7

      # uv installs Python 3.12 in a virtual environment WITHOUT admin rights and puts it
      # first in the PATH: "python" is then the same command on Windows and Ubuntu.
      - uses: astral-sh/setup-uv@v7
        with:
          python-version: "3.12"
          activate-environment: true

      - name: Deploy, smoke test, rollback on failure
        run: python scripts/cd_deploy.py --registry ${{ needs.meta.outputs.prefix }} --tag ${{ needs.meta.outputs.tag }}
        env:
          POSTGRES_USER: ${{ secrets.POSTGRES_USER }}
          POSTGRES_PASSWORD: ${{ secrets.POSTGRES_PASSWORD }}
          POSTGRES_DB: ${{ secrets.POSTGRES_DB }}
          GHCR_USER: ${{ github.repository_owner }}
          GHCR_PULL_TOKEN: ${{ secrets.GHCR_PULL_TOKEN }}
```

Vérification locale puis publication (environnement virtuel actif) :

**🪟 🐧 Windows et Ubuntu** (commandes identiques en PowerShell et en bash) :

```powershell
pip install ruff
ruff check .
git add .
git commit -m "Atelier 07: MLflow, registre, service modele et CI"
git push
```

Sur GitHub : onglet **Actions → CI-CD** → l'exécution du commit. Ouvrez chaque job pour lire ses étapes.

Simuler une régression : dans `app/backend/validation.py`, remplacez `if not (0 < value < 20):` par `if not (0 < value < 2):` (une erreur de borne).

**🪟 Sur Windows (PowerShell) :**

```powershell
git checkout -b bug-validation
code app/backend/validation.py                    # appliquez la modification
cd app/backend; python -m pytest -q; cd ../..     # les tests échouent déjà en local
git commit -am "Borne de validation modifiee"
git push -u origin bug-validation
```

**🐧 Sur Ubuntu (bash) :**

```bash
git checkout -b bug-validation
code app/backend/validation.py                    # appliquez la modification
(cd app/backend && python -m pytest -q)           # les tests échouent déjà en local
git commit -am "Borne de validation modifiee"
git push -u origin bug-validation
```

Sur GitHub, cliquez sur **Compare & pull request**, puis **Create pull request** : observez les vérifications. Fermez ensuite la pull request (**Close pull request**) et revenez sur `main` :

**🪟 🐧 Windows et Ubuntu :**

```powershell
git checkout main
git branch -D bug-validation
git push origin --delete bug-validation
```

### Résultats attendus

- `ruff check .` : `All checks passed!`.
- Sur `main`, les jobs `Compute image names`, `Lint and tests`, puis les trois `Build image …` sont **verts** (environ 3 à 5 minutes la première fois). Le job `Deploy to the local cluster` est **ignoré** (`skipped`) : `CD_ENABLED` n'est pas encore défini.
- L'étape `ML tests` affiche `5 passed` ; l'étape de validation affiche `Manifests OK`.
- Dans **Packages** : `iris-frontend`, `iris-backend`, `iris-model-service`, chacun avec les tags `sha-xxxxxxx` et `main`, liés au dépôt `mlops-cicd-lab` et **privés** (comme le dépôt).
- Sur la pull request : `Lint and tests` est **rouge** (`test_valid_payload` échoue : `5.1` est refusé), les jobs `Build` ne démarrent pas (`needs: test`), et GitHub signale `Some checks were not successful`.

### Pourquoi est-ce important ?

La CI est le **filet de sécurité** de l'équipe : un changement qui casse les tests n'est jamais publié. Les tests ML dans la CI vérifient aussi la logique de promotion : une modification qui affaiblirait la barrière de qualité serait détectée avant d'arriver en production.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Aucun workflow dans **Actions** | Fichier mal placé | Chemin exact : `.github/workflows/ci-cd.yml` |
| `Invalid workflow file` | Indentation YAML | Comparez avec le fichier fourni ; espaces uniquement |
| `ruff` : `E501 Line too long` / `F401 imported but unused` | Code non conforme | Corrigez la ligne indiquée ; relancez `ruff check .` |
| Build : `denied: installation not allowed to Create organization package` / `permission_denied` | Permissions du jeton | Vérifiez `permissions: packages: write` dans le job `build` ; **Settings → Actions → General → Workflow permissions** |
| Build : `repository name must be lowercase` | Login avec majuscules | Le job `meta` met le préfixe en minuscules : recopiez-le |
| ML tests très lents | Installation de MLflow (première fois) | Normal ; les exécutions suivantes utilisent le cache pip |

---

## Tâche 7. Déploiement continu avec un runner auto-hébergé

### Objectif

Installer un runner GitHub sur votre PC, activer le job `deploy`, et observer un déploiement automatique réussi puis un déploiement **annulé automatiquement** par le smoke test.

### Explication du concept

Les runners hébergés par GitHub ne peuvent pas atteindre votre cluster local. Un **runner auto-hébergé** est un petit programme installé sur votre PC : il se connecte à GitHub (connexion **sortante** uniquement), attend les jobs qui demandent ses labels (`runs-on: [self-hosted, iris-lab]`) et les exécute **avec votre compte utilisateur**, donc avec votre `kubectl` et votre contexte Kubernetes.

> ⚠️ **Sécurité :** un runner auto-hébergé exécute le code des workflows sur votre machine. Ne l'attachez **qu'à un dépôt privé** dont vous contrôlez les contributeurs, lancez-le seulement pendant l'atelier, et ne l'installez jamais sur un dépôt public.

Le job `deploy` exécute `scripts/cd_deploy.py`, écrit en Python (bibliothèque standard) pour fonctionner à l'identique sous Windows et Ubuntu :

1. **refuse** de déployer si le contexte Kubernetes n'est pas `docker-desktop` ou `minikube` (protection contre un mauvais cluster) ;
2. écrit `k8s/secret.env` à partir des **secrets GitHub** (rien de sensible dans le dépôt) ;
3. crée le secret Kubernetes `ghcr-pull` à partir d'un jeton en lecture seule, car les images d'un dépôt privé sont privées ;
4. génère un **overlay Kustomize** (`build/cd-overlay`) qui réutilise `k8s/` en remplaçant les images `…:local` par `ghcr.io/<login>/…:sha-xxxxxxx` ;
5. note la révision de chaque Deployment, applique, attend les rollouts ;
6. lance le **Job smoke-test** dans le cluster, avec l'image backend du commit ;
7. en cas d'échec, fait `kubectl rollout undo` **uniquement sur les Deployments que ce déploiement a modifiés**, et termine en erreur. Comme chaque commit retague les trois images, ce sont en pratique les trois Deployments ; mais si un déploiement est relancé pour un commit déjà en place, rien n'est modifié et rien n'est annulé.

Le job `deploy` utilise `astral-sh/setup-uv` : il installe Python 3.12 dans un environnement virtuel **sans droits administrateur**, et `python` est ensuite la même commande sous Windows et Ubuntu. Sous Windows, le runner exécute les étapes avec **PowerShell 7** (`pwsh`), qu'il faut donc installer.

### Instructions pas à pas

1. Créer `scripts/cd_deploy.py`, le pousser sur `main`.
2. 🪟 Installer PowerShell 7.
3. Créer un **PAT** (classique) avec le seul droit `read:packages` : **GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic) → Generate new token (classic)**, durée 7 jours, cocher `read:packages`. Copiez-le.
4. Dans le dépôt, **Settings → Secrets and variables → Actions** :
   - onglet **Secrets** : `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` avec **les mêmes valeurs** que votre `k8s/secret.env` (la base existe déjà avec ces identifiants), et `GHCR_PULL_TOKEN` avec le PAT ;
   - onglet **Variables** : `CD_ENABLED` = `true`.
5. Installer le runner : **Settings → Actions → Runners → New self-hosted runner**, choisir votre système, et exécuter **les commandes affichées par GitHub** (elles contiennent la version et un jeton à usage unique) dans un dossier `actions-runner` **en dehors** du projet. À l'étape `config`, ajoutez `--labels iris-lab`. Lancez-le avec `run`, dans un terminal dédié, **sans** l'installer comme service (un service tournerait sous un autre compte, sans votre configuration `kubectl`).
6. Relancer le workflow : **Actions → CI-CD → Run workflow** (branche `main`).
7. Faire un changement réussi : modifier le titre de la page et pousser.
8. Faire un changement défectueux : casser la configuration nginx, pousser, observer le retour arrière automatique, puis annuler le commit.

### Commandes

`scripts/cd_deploy.py` :

```python
"""Continuous deployment step, run by GitHub Actions on the self-hosted runner (your PC).

It deploys the images published by CI on ghcr.io (tag = commit), tests the result
INSIDE the cluster, and ROLLS BACK automatically if something fails.

Usage:
    python scripts/cd_deploy.py --registry ghcr.io/<owner> --tag sha-abc1234

Environment variables (GitHub Actions secrets):
    POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB   database of the application
    GHCR_USER, GHCR_PULL_TOKEN                       (optional) to pull PRIVATE images
Written in Python (standard library only) so that it runs the same on Windows and Ubuntu.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMESPACE = "iris"
ALLOWED_CONTEXTS = {"docker-desktop", "minikube"}
DEPLOYMENTS = ["model-service", "backend", "frontend"]
IMAGES = ["iris-frontend", "iris-backend", "iris-model-service"]
PULL_SECRET = "ghcr-pull"


def log(message):
    print(f"==> {message}", flush=True)


def kubectl(*args, check=True, input_text=None):
    """Run kubectl and return its standard output (raise on error if check=True)."""
    result = subprocess.run(["kubectl", *args], input=input_text, capture_output=True, text=True)
    if result.stdout.strip():
        print(result.stdout.rstrip(), flush=True)
    if result.returncode != 0:
        print(result.stderr.rstrip(), file=sys.stderr, flush=True)
        if check:
            raise RuntimeError(f"kubectl {' '.join(args)} failed")
    return result.stdout.strip()


def kubectl_quiet(*args):
    result = subprocess.run(["kubectl", *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def check_context():
    context = kubectl_quiet("config", "current-context")
    log(f"Kubernetes context: {context}")
    if context not in ALLOWED_CONTEXTS:
        raise RuntimeError(f"refusing to deploy to context '{context}' (allowed: {sorted(ALLOWED_CONTEXTS)})")


def write_secret_env():
    values = {key: os.environ.get(key, "") for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")}
    missing = [key for key, value in values.items() if not value]
    if missing:
        raise RuntimeError(f"missing GitHub secrets: {missing}")
    text = "".join(f"{key}={value}\n" for key, value in values.items())
    (ROOT / "k8s" / "secret.env").write_text(text, encoding="utf-8")


def create_pull_secret():
    """Return True if a pull secret for private ghcr.io images was created."""
    user, token = os.environ.get("GHCR_USER"), os.environ.get("GHCR_PULL_TOKEN")
    if not (user and token):
        log("No GHCR_PULL_TOKEN: images are pulled anonymously (public packages)")
        return False
    manifest = kubectl(
        "-n", NAMESPACE, "create", "secret", "docker-registry", PULL_SECRET,
        "--docker-server=ghcr.io", f"--docker-username={user}", f"--docker-password={token}",
        "--dry-run=client", "-o", "yaml",
    )
    kubectl("apply", "-f", "-", input_text=manifest)
    return True


def write_overlay(registry, tag, use_pull_secret):
    """Kustomize overlay: the base k8s/ folder + images from ghcr.io (+ pull secret)."""
    overlay = ROOT / "build" / "cd-overlay"
    overlay.mkdir(parents=True, exist_ok=True)
    lines = [
        "apiVersion: kustomize.config.k8s.io/v1beta1",
        "kind: Kustomization",
        "resources:",
        "  - ../../k8s",
        "images:",
    ]
    for image in IMAGES:
        lines += [f"  - name: {image}", f"    newName: {registry}/{image}", f"    newTag: {tag}"]
    if use_pull_secret:
        lines += [
            "patches:",
            "  - target:",
            "      kind: Deployment",
            "    patch: |-",
            "      - op: add",
            "        path: /spec/template/spec/imagePullSecrets",
            f"        value: [{{name: {PULL_SECRET}}}]",
        ]
    (overlay / "kustomization.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return overlay


def revisions():
    """Current revision number of each Deployment (to know which ones the apply changed)."""
    jsonpath = "{.metadata.annotations.deployment\\.kubernetes\\.io/revision}"
    return {name: kubectl_quiet("-n", NAMESPACE, "get", "deployment", name, "-o", f"jsonpath={jsonpath}")
            for name in DEPLOYMENTS}


def wait_rollouts(timeout="300s"):
    ok = True
    for name in DEPLOYMENTS:
        log(f"Waiting for deployment/{name}")
        result = subprocess.run(["kubectl", "-n", NAMESPACE, "rollout", "status", f"deployment/{name}",
                                 f"--timeout={timeout}"], capture_output=True, text=True)
        print((result.stdout + result.stderr).rstrip(), flush=True)
        ok = ok and result.returncode == 0
    return ok


def run_smoke_test(registry, tag, use_pull_secret):
    log("Smoke test inside the cluster (Job)")
    script = (ROOT / "tests" / "smoke_test.py").as_posix()
    configmap = kubectl("-n", NAMESPACE, "create", "configmap", "smoke-test-script",
                        f"--from-file={script}", "--dry-run=client", "-o", "yaml")
    kubectl("apply", "-f", "-", input_text=configmap)
    kubectl("-n", NAMESPACE, "delete", "job", "smoke-test", "--ignore-not-found")

    job = (ROOT / "k8s" / "extras" / "smoke-test-job.yaml").read_text(encoding="utf-8")
    job = job.replace("image: iris-backend:local", f"image: {registry}/iris-backend:{tag}")
    if use_pull_secret:
        job = job.replace("      restartPolicy: Never",
                          f"      restartPolicy: Never\n      imagePullSecrets:\n        - name: {PULL_SECRET}")
    kubectl("apply", "-f", "-", input_text=job)

    for _ in range(90):
        succeeded = kubectl_quiet("-n", NAMESPACE, "get", "job", "smoke-test", "-o", "jsonpath={.status.succeeded}")
        failed = kubectl_quiet("-n", NAMESPACE, "get", "job", "smoke-test", "-o", "jsonpath={.status.failed}")
        if succeeded == "1" or (failed and int(failed) >= 1):
            break
        time.sleep(2)
    kubectl("-n", NAMESPACE, "logs", "job/smoke-test", check=False)
    return succeeded == "1"


def rollback(changed):
    if not changed:
        log("Nothing to roll back")
        return
    for name in changed:
        log(f"ROLLBACK deployment/{name}")
        kubectl("-n", NAMESPACE, "rollout", "undo", f"deployment/{name}", check=False)
    wait_rollouts()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Deploy CI images to the local cluster")
    parser.add_argument("--registry", required=True, help="e.g. ghcr.io/my-github-login")
    parser.add_argument("--tag", required=True, help="e.g. sha-abc1234")
    args = parser.parse_args(argv)

    check_context()
    write_secret_env()
    kubectl("apply", "-f", str(ROOT / "k8s" / "00-namespace.yaml"))
    use_pull_secret = create_pull_secret()
    overlay = write_overlay(args.registry, args.tag, use_pull_secret)

    before = revisions()
    log(f"Deploying {args.registry}/<image>:{args.tag}")
    kubectl("apply", "-k", str(overlay))
    rollouts_ok = wait_rollouts()
    after = revisions()
    changed = [name for name in DEPLOYMENTS if before[name] and before[name] != after[name]]
    log(f"Deployments updated by this run: {changed or 'none'}")

    if not rollouts_ok:
        log("FAILED: the new pods did not become ready")
        rollback(changed)
        return 1
    if not run_smoke_test(args.registry, args.tag, use_pull_secret):
        log("FAILED: smoke test")
        rollback(changed)
        return 1

    log(f"SUCCESS: {args.tag} deployed and tested")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
```

Installer les prérequis du runner et pousser le script :

**🪟 Sur Windows (PowerShell) :**

```powershell
winget install --id Microsoft.PowerShell -e         # PowerShell 7 (pwsh), puis rouvrez le terminal
pwsh --version
git add scripts/cd_deploy.py
git commit -m "Atelier 07: script de deploiement continu"
git push
```

**🐧 Sur Ubuntu (bash) :**

```bash
git add scripts/cd_deploy.py
git commit -m "Atelier 07: script de deploiement continu"
git push
```

Installer le runner : copiez **exactement** les commandes de la page **New self-hosted runner**. Leur forme générale est la suivante (la version `X.Y.Z` et le jeton changent) :

**🪟 Sur Windows (PowerShell)**, dans un **nouveau** terminal :

```powershell
mkdir C:\actions-runner; cd C:\actions-runner
Invoke-WebRequest -Uri https://github.com/actions/runner/releases/download/vX.Y.Z/actions-runner-win-x64-X.Y.Z.zip -OutFile actions-runner-win-x64-X.Y.Z.zip
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::ExtractToDirectory("$PWD/actions-runner-win-x64-X.Y.Z.zip", "$PWD")
./config.cmd --url https://github.com/<votre-login>/mlops-cicd-lab --token <JETON> --labels iris-lab
#   Répondez Entrée aux questions ; à "Would you like to run the runner as service?" répondez N
./run.cmd
```

**🐧 Sur Ubuntu (bash)**, dans un **nouveau** terminal :

```bash
mkdir ~/actions-runner && cd ~/actions-runner
curl -o actions-runner-linux-x64-X.Y.Z.tar.gz -L https://github.com/actions/runner/releases/download/vX.Y.Z/actions-runner-linux-x64-X.Y.Z.tar.gz
tar xzf ./actions-runner-linux-x64-X.Y.Z.tar.gz
./config.sh --url https://github.com/<votre-login>/mlops-cicd-lab --token <JETON> --labels iris-lab
#   Répondez Entrée aux questions
./run.sh
```

Laissez ce terminal ouvert : il affiche `Listening for Jobs`. Lancez ensuite **Actions → CI-CD → Run workflow** sur GitHub.

Changement réussi : dans `app/frontend/index.html`, remplacez `<h1>Iris classifier</h1>` par `<h1>Iris classifier - deployed by CD</h1>`.

**🪟 🐧 Windows et Ubuntu** (dans le terminal du projet) :

```powershell
git commit -am "Titre de la page modifie"
git push
```

Suivez le job `Deploy to the local cluster` sur GitHub (et dans le terminal du runner), puis vérifiez :

**🪟 Sur Windows (PowerShell) :**

```powershell
.\scripts\status.ps1
Start-Process http://localhost:30080
```

**🐧 Sur Ubuntu (bash) :**

```bash
./scripts/status.sh
xdg-open "$BASE_URL"
```

Changement défectueux : dans `k8s/config/nginx.conf`, remplacez `proxy_pass http://backend:5000;` par `proxy_pass http://backend:5001;` (mauvais port : la page s'affiche, mais l'API ne répond plus).

**🪟 🐧 Windows et Ubuntu :**

```powershell
git commit -am "Port du backend modifie dans nginx"
git push
```

Suivez le job `deploy`, puis, quand il est terminé (rouge), annulez le commit défectueux :

**🪟 🐧 Windows et Ubuntu :**

```powershell
kubectl -n iris rollout history deployment/frontend
git revert --no-edit HEAD
git push
```

### Résultats attendus

- Le runner apparaît **Idle** dans **Settings → Actions → Runners**, avec les labels `self-hosted`, `Windows`/`Linux`, `X64`, `iris-lab`.
- Premier déploiement : le job `deploy` affiche `Kubernetes context: docker-desktop` (ou `minikube`), `Deploying ghcr.io/<login>/<image>:sha-…`, les rollouts, les `[PASS]` du smoke test et `SUCCESS`. `status` montre les trois Deployments avec des images `ghcr.io/<login>/iris-…:sha-…`.
- Changement réussi : chaque commit produit un **nouveau tag** pour les trois images, donc `Deployments updated by this run: ['model-service', 'backend', 'frontend']` ; les trois composants sont remplacés progressivement, sans coupure, et la page affiche le nouveau titre. Le tag des images correspond au commit affiché sur GitHub.
- Changement défectueux : CI verte (le fichier est valide), rollout du frontend réussi (les pods répondent sur `/healthz`), mais le smoke test échoue (`health is OK` en `FAIL` : `502`). Le job affiche `FAILED: smoke test`, puis `ROLLBACK deployment/model-service`, `…/backend` et `…/frontend` (les trois avaient reçu le nouveau tag) et finit **rouge**. Pendant ce temps, l'application est restée utilisable, et après le retour arrière elle fonctionne de nouveau.
- Après `git revert` : nouveau déploiement **vert**, avec un nouveau tag.

### Pourquoi est-ce important ?

Le déploiement continu supprime les gestes manuels (sources d'oubli et d'erreur) et rend chaque mise en production **traçable** (quel commit, quand, par quel workflow). Le smoke test suivi d'un retour arrière automatique limite la durée d'une panne à quelques minutes, même quand l'erreur a échappé aux tests de la CI.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Job `deploy` `skipped` | Variable `CD_ENABLED` absente ou différente de `true`, ou exécution sur une pull request | **Settings → Secrets and variables → Actions → Variables** |
| Job `deploy` en attente : `Waiting for a runner to pick up this job` | Runner arrêté ou sans le label `iris-lab` | Lancez `run.cmd` / `run.sh` ; vérifiez les labels dans **Settings → Actions → Runners** |
| 🪟 `pwsh: command not found` / `The term 'pwsh' is not recognized` | PowerShell 7 absent | `winget install --id Microsoft.PowerShell -e`, puis relancez le runner dans un nouveau terminal |
| `ERROR: refusing to deploy to context …` | Le runner voit un autre contexte Kubernetes | `kubectl config use-context docker-desktop` / `minikube` dans le compte qui lance le runner |
| `kubectl: command not found` dans le job | Runner lancé comme service ou dans un autre compte | Lancez-le avec `run.cmd` / `run.sh` dans **votre** session |
| `ERROR: missing GitHub secrets: […]` | Secret absent ou mal nommé | Noms exacts : `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` |
| Pods en `ImagePullBackOff`, `denied` / `unauthorized` | `GHCR_PULL_TOKEN` absent, expiré ou sans `read:packages` | Nouveau PAT avec `read:packages` ; mettez à jour le secret ; relancez le workflow |
| `backend` en `CrashLoopBackOff` : `password authentication failed` | Secrets GitHub différents de `k8s/secret.env` | Mettez les **mêmes** valeurs que lors de la création de la base |
| Le smoke test échoue sur `3 predictions stored` | Trafic pendant le test (page ouverte, autre test) | Relancez le workflow au calme |

---

## Tâche 8. Publier un nouveau modèle par pipeline et nettoyer

### Objectif

Automatiser la publication d'un modèle avec le workflow `Model release`, observer un modèle refusé par la barrière de qualité puis un modèle accepté et déployé, et nettoyer l'environnement.

### Explication du concept

Le workflow `Model release` est lancé **à la main** (`workflow_dispatch`) avec des paramètres choisis dans un formulaire : algorithme, nombre d'arbres, précision minimale. Il tourne sur le runner auto-hébergé, car il doit joindre MLflow et le cluster :

1. **entraîner et enregistrer** → nouvelle version `challenger` ;
2. **barrière de qualité** (`promote.py`) → si elle renvoie 1, le workflow **s'arrête** : la production n'est pas touchée ;
3. **redémarrer** `model-service` → les pods chargent le nouveau champion, sans coupure ;
4. **smoke test** de l'application ;
5. en cas d'échec **après** la promotion : `rollback.py` remet l'ancien champion et redémarre le service (condition `failure() && steps.gate.outcome == 'success'`).

Les adresses de MLflow et de l'application dépendent de votre plateforme : elles sont fournies par deux **variables** du dépôt. Les paramètres du formulaire sont de type `choice` et `number`, ce qui empêche d'injecter des commandes par ce formulaire.

### Instructions pas à pas

1. Créer `.github/workflows/model-release.yml` et le pousser.
2. Créer les variables `MLFLOW_TRACKING_URI` et `APP_URL` dans **Settings → Secrets and variables → Actions → Variables** :
   - 🪟 Windows : `http://localhost:30500` et `http://localhost:30080` ;
   - 🐧 Ubuntu : `http://<IP minikube>:30500` et `http://<IP minikube>:30080` (valeur de `minikube ip`).
3. Lancer **Actions → Model release → Run workflow** avec `rf`, 100 arbres : refus attendu.
4. Relancer avec `logreg` : acceptation et déploiement attendus.
5. Vérifier dans MLflow et sur le service.
6. Nettoyer.

### Commandes

`.github/workflows/model-release.yml` :

```yaml
# Release of a NEW MODEL (not new code): train -> register "challenger" -> quality gate
# -> "champion" -> restart the model service -> smoke test -> model rollback on failure.
# Started by hand: Actions tab > Model release > Run workflow.
name: Model release

on:
  workflow_dispatch:
    inputs:
      model:
        description: Algorithm
        type: choice
        options: [logreg, rf]
        default: logreg
      n_estimators:
        description: Number of trees (rf only)
        type: number
        default: 100
      min_accuracy:
        description: Minimum test accuracy required by the quality gate
        type: number
        default: 0.9

permissions:
  contents: read

jobs:
  release:
    runs-on: [self-hosted, iris-lab]
    concurrency:
      group: local-cluster
      cancel-in-progress: false
    env:
      MLFLOW_TRACKING_URI: ${{ vars.MLFLOW_TRACKING_URI }}
      MLFLOW_DISABLE_TELEMETRY: "true"
      BASE_URL: ${{ vars.APP_URL }}
    steps:
      - uses: actions/checkout@v7

      # uv: Python 3.12 + virtual environment, without admin rights, same commands on Windows and Ubuntu
      - uses: astral-sh/setup-uv@v7
        with:
          python-version: "3.12"
          activate-environment: true

      - name: Install training dependencies
        run: uv pip install -r training/requirements.txt

      - name: Train and register (alias challenger)
        working-directory: training
        run: python train.py --model ${{ inputs.model }} --n-estimators ${{ inputs.n_estimators }}

      - name: Quality gate (challenger -> champion)
        id: gate
        working-directory: training
        run: python promote.py --min-accuracy ${{ inputs.min_accuracy }}

      - name: Restart the model service (loads the new champion)
        run: kubectl -n iris rollout restart deployment/model-service

      - name: Wait for the new pods
        run: kubectl -n iris rollout status deployment/model-service --timeout=300s

      - name: Smoke test
        run: python tests/smoke_test.py

      - name: Show the model now in production
        run: kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"

      - name: Model rollback (only if a step after the gate failed)
        if: failure() && steps.gate.outcome == 'success'
        working-directory: training
        run: python rollback.py

      - name: Restart the model service after rollback
        if: failure() && steps.gate.outcome == 'success'
        run: kubectl -n iris rollout restart deployment/model-service
```

**🪟 🐧 Windows et Ubuntu :**

```powershell
git add .github/workflows/model-release.yml
git commit -m "Atelier 07: pipeline de publication de modele"
git push
```

🐧 Pour connaître l'adresse à mettre dans les variables : `minikube ip`.

Après les deux exécutions du workflow, vérifiez :

**🪟 Sur Windows (PowerShell) :**

```powershell
$health = "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
kubectl -n iris exec deploy/backend -- python -c $health
Start-Process http://localhost:30500/#/models/iris-classifier
```

**🐧 Sur Ubuntu (bash) :**

```bash
health="import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
kubectl -n iris exec deploy/backend -- python -c "$health"
xdg-open "http://$(minikube ip):30500/#/models/iris-classifier"
```

Nettoyage : arrêtez le runner (**Ctrl+C** dans son terminal), mettez la variable `CD_ENABLED` à `false`, puis :

**🪟 Sur Windows (PowerShell) :**

```powershell
.\scripts\teardown.ps1 -Purge                      # application (namespace iris)
kubectl delete namespace mlflow                    # MLflow, données comprises
deactivate                                         # sortir de l'environnement virtuel
# Optionnel : retirer le runner du dépôt (jeton affiché sur la page du runner, bouton Remove)
# cd C:\actions-runner; ./config.cmd remove --token <JETON>
```

**🐧 Sur Ubuntu (bash) :**

```bash
./scripts/teardown.sh --purge                      # application (namespace iris)
kubectl delete namespace mlflow                    # MLflow, données comprises
deactivate                                         # sortir de l'environnement virtuel
minikube stop
# Optionnel : retirer le runner du dépôt (jeton affiché sur la page du runner, bouton Remove)
# cd ~/actions-runner && ./config.sh remove --token <JETON>
```

### Résultats attendus

- Exécution `rf` (100 arbres) : l'étape `Quality gate` affiche `Challenger: version 4, accuracy 0.900`, `Champion: version 2, accuracy 0.967`, `REJECTED: accuracy 0.900 < champion 0.967` et devient **rouge** ; les étapes suivantes sont **ignorées** ; `/health` sert toujours la version 2.
- Exécution `logreg` : `APPROVED: version 5 is now 'champion'` (précision égale, donc acceptée), redémarrage progressif de `model-service`, smoke test `ALL TESTS PASSED`, et l'étape `Show the model now in production` affiche `"model_version": "5"`. Les étapes de rollback sont **ignorées**.
- Dans **Models → iris-classifier** : 5 versions ; v5 `champion` + `approved` (et `challenger`), v2 `previous` + `approved`, v4 et v3 `rejected`, v1 `rolled_back`.
- Nettoyage : namespaces `iris` et `mlflow` supprimés ; le runner apparaît **Offline** sur GitHub.

### Pourquoi est-ce important ?

Ce pipeline est le cœur de l'**entraînement continu** : la même suite d'étapes, toujours dans le même ordre, avec un contrôle de qualité qui ne se fatigue pas et un retour arrière prêt. Il suffira, à l'atelier suivant, de le déclencher automatiquement (nouvelles données, dérive détectée) au lieu de cliquer sur un bouton.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `Train` : `ConnectionError` vers MLflow | Variable `MLFLOW_TRACKING_URI` absente ou fausse | Vérifiez la variable du dépôt (🐧 IP de minikube actuelle) |
| `uv pip install` très long la première fois | Téléchargement de MLflow et de Python 3.12 | Normal ; les exécutions suivantes réutilisent le cache de uv |
| `Smoke test` : `Connection refused` | Variable `APP_URL` absente ou fausse | Vérifiez la variable du dépôt |
| `Run workflow` n'apparaît pas | Le fichier n'est pas sur la branche par défaut | Poussez `model-release.yml` sur `main` |
| `Quality gate` refuse un modèle que vous jugez bon | Seuil ou champion plus fort | Lisez les raisons affichées ; ajustez `min_accuracy` en connaissance de cause |
| 🐧 Après `minikube stop` / `start`, l'IP a changé | Nouvelle IP du nœud | Mettez à jour `MLFLOW_TRACKING_URI` et `APP_URL` |

---

## Bilan de l'atelier

### Compétences acquises

- Déployer et sécuriser un serveur MLflow (PostgreSQL, artefacts servis par le serveur, hôtes autorisés, non-root) dans Kubernetes.
- Suivre, comparer et tracer des entraînements (paramètres, métriques, modèle, signature).
- Gérer le cycle de vie d'un modèle avec le registre : versions, alias `champion` / `challenger` / `previous`, tags, barrière de qualité testée, retour arrière.
- Servir un modèle depuis le registre et changer de modèle sans reconstruire d'image.
- Écrire une CI GitHub Actions (lint, tests unitaires et ML, validation des manifestes, matrice de builds, publication sur ghcr.io) avec des permissions minimales.
- Mettre en place un CD vers un cluster local (runner auto-hébergé, secrets, overlay Kustomize, smoke test, retour arrière automatique).
- Automatiser la publication d'un modèle de bout en bout.

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| `$env:MLFLOW_TRACKING_URI = "…"` (🪟) / `export MLFLOW_TRACKING_URI=…` (🐧) | Indiquer le serveur MLflow aux scripts |
| `python train.py --model … [--no-register]` | Entraîner, suivre, enregistrer (challenger) |
| `python promote.py --min-accuracy 0.9` | Barrière de qualité ; `champion` si accepté (code 0), refus (code 1) |
| `python rollback.py [--to-version N]` | Remettre l'ancien champion |
| `kubectl -n iris rollout restart deployment/model-service` | Charger le nouveau champion, sans coupure |
| `python -m pytest -q` (dans `training/`) | Tests ML contre un MLflow temporaire |
| `ruff check .` | Lint du projet |
| `git push` | Déclencher la CI (et la CD sur `main`) |
| `./config.cmd` / `./config.sh --labels iris-lab` | Enregistrer le runner auto-hébergé |
| `./run.cmd` / `./run.sh` | Lancer le runner |
| `python scripts/cd_deploy.py --registry … --tag …` | Étape CD (appelée par le workflow) |
| `kubectl -n iris rollout history / undo deployment/<nom>` | Historique et retour arrière d'un Deployment |
| `git revert --no-edit HEAD` | Annuler proprement le dernier commit |

### QCM (10 questions)

**Q1.** Quelle différence entre un **run** MLflow et une **version de modèle** enregistrée ?
- A. Aucune
- B. Un run est un essai d'entraînement suivi ; une version est un modèle entré dans le registre, liée au run qui l'a produite
- C. Une version contient les données d'entraînement
- D. Un run ne peut pas contenir de modèle

**Q2.** Pourquoi le service modèle charge-t-il l'alias `champion` plutôt qu'un numéro de version fixe ?
- A. Les numéros changent à chaque redémarrage
- B. Pour changer de modèle en production en déplaçant l'alias, sans modifier ni reconstruire le service
- C. MLflow interdit les numéros de version
- D. Pour aller plus vite

**Q3.** `promote.py` renvoie le code de sortie 1. Quel est l'effet dans le workflow `Model release` ?
- A. Aucun
- B. L'étape échoue, les étapes suivantes (redémarrage, smoke test) ne s'exécutent pas et la production reste inchangée
- C. Le champion est supprimé
- D. Le workflow réessaie indéfiniment

**Q4.** Pourquoi le serveur MLflow a-t-il besoin de `MLFLOW_SERVER_ALLOWED_HOSTS` dans cet atelier ?
- A. Pour accélérer les requêtes
- B. Par défaut il refuse les en-têtes `Host` autres que `localhost` et les IP privées ; le nom `mlflow.mlflow` utilisé dans le cluster serait rejeté (`403`)
- C. Pour activer l'interface web
- D. Pour chiffrer les données

**Q5.** Quel est l'intérêt du format **skops** par rapport à `pickle` ?
- A. Il est plus compact
- B. Charger un fichier skops ne peut pas exécuter de code arbitraire ; les types non standard doivent être déclarés de confiance
- C. Il fonctionne sans scikit-learn
- D. Il chiffre le modèle

**Q6.** Que se passe-t-il lors d'une **pull request** avec le workflow `CI-CD` ?
- A. Les images sont publiées et déployées
- B. Les tests et la construction des images s'exécutent, mais rien n'est publié ni déployé
- C. Rien ne s'exécute
- D. Seul le déploiement s'exécute

**Q7.** Pourquoi le job `deploy` tourne-t-il sur un runner **auto-hébergé** ?
- A. Il est plus rapide
- B. Les runners hébergés par GitHub ne peuvent pas atteindre le cluster Kubernetes de votre PC
- C. GitHub l'impose pour Kubernetes
- D. Pour économiser des minutes de calcul

**Q8.** Pourquoi le dépôt doit-il être **privé** quand on utilise un runner auto-hébergé ?
- A. Pour cacher le code aux enseignants
- B. Le runner exécute le code des workflows sur votre machine : dans un dépôt public, le code d'une pull request externe pourrait s'y exécuter
- C. Les runners ne fonctionnent pas sur les dépôts publics
- D. ghcr.io l'exige

**Q9.** Le smoke test échoue après un déploiement. Que fait `cd_deploy.py` ?
- A. Il supprime le namespace
- B. Il annule (`rollout undo`) uniquement les Deployments modifiés par ce déploiement et termine en erreur
- C. Il annule tous les Deployments, même ceux qui n'ont pas changé
- D. Il ignore l'erreur

**Q10.** Pourquoi les images sont-elles taguées `sha-xxxxxxx` plutôt que seulement `latest` ?
- A. Pour gagner de la place
- B. Chaque image est liée à un commit précis : on sait exactement quel code tourne, et un retour arrière désigne une version identifiable
- C. ghcr.io refuse `latest`
- D. Kubernetes l'exige

### Questions de réflexion

1. Comparez les deux façons de livrer un modèle : intégré à l'image (Atelier 06) ou chargé depuis le registre (Atelier 07). Avantages, inconvénients, et cas où chacune est préférable ?
2. Le registre devient une dépendance de production. Que se passe-t-il si MLflow tombe : pour les pods en cours d'exécution ? pour un redémarrage ? Comment réduire ce risque (cache local du modèle, copie dans l'image au moment du build, haute disponibilité) ?
3. La barrière de qualité utilise un jeu de test de 30 fleurs. Quelles limites cela pose-t-il ? Quels autres critères ajouteriez-vous (F1 par classe, latence, taille du modèle, équité, tests de comportement) ?
4. Pendant `rollout restart`, deux versions du modèle répondent en même temps pendant quelques secondes. Est-ce acceptable ici ? Dans quels cas ne le serait-ce pas ?
5. Le serveur MLflow n'a pas d'authentification. Quelles mesures prendriez-vous en production (authentification intégrée de MLflow, proxy avec SSO, réseau privé, sauvegardes de PostgreSQL et des artefacts) ?
6. Comment ajouteriez-vous une **validation humaine** avant chaque déploiement en production (GitHub Environments avec relecteurs obligatoires) ? Et un environnement de **pré-production** servant l'alias `challenger` ?

### Exercice final : approbation manuelle et rapport de modèle

1. Dans **Settings → Environments**, créez un environnement `local-cluster` avec vous-même comme **Required reviewer**.
2. Dans `ci-cd.yml` et `model-release.yml`, ajoutez `environment: local-cluster` aux jobs `deploy` et `release`. Poussez, puis vérifiez qu'un déploiement attend votre approbation (**Review deployments**) avant de s'exécuter.
3. Ajoutez au workflow `Model release` une étape finale qui écrit un **résumé** visible sur la page de l'exécution, en ajoutant du Markdown au fichier désigné par la variable `GITHUB_STEP_SUMMARY`. Pour rester identique sous Windows et Ubuntu, écrivez-le en Python :
   ```python
   # training/summary.py
   import os
   from mlflow import MlflowClient

   client = MlflowClient()
   champion = client.get_model_version_by_alias("iris-classifier", "champion")
   accuracy = client.get_run(champion.run_id).data.metrics["test_accuracy"]
   with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
       summary.write("## Modèle en production\n\n")
       summary.write("| Version | Algorithme | Précision |\n|---|---|---|\n")
       # TODO : écrire une ligne avec champion.version, le paramètre model_type du run et accuracy
   ```
   et l'étape (avec `if: always()` pour qu'elle s'exécute même après un refus) :
   ```yaml
         - name: Summary
           if: always()
           working-directory: training
           run: python summary.py
   ```
4. Lancez `Model release` deux fois (un refus, une acceptation) et observez le résumé.
5. **Bonus :** ajoutez un test dans `training/tests/test_training.py` qui vérifie qu'un modèle de précision **égale** au champion est accepté, et un autre qui vérifie que `rollback.py` échoue proprement (code 1) s'il n'y a pas de version `previous`.
6. **À rendre :** les deux workflows modifiés, `summary.py`, une capture d'un déploiement en attente d'approbation, et une capture du résumé d'exécution.

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | Le run trace un essai ; le registre catalogue les modèles retenus, chacun relié à son run. |
| 2 | **B** | L'alias découple le service du numéro de version : on déplace l'alias, puis on redémarre. |
| 3 | **B** | Un code de sortie non nul fait échouer l'étape et arrête le job : le nouveau modèle n'atteint pas la production. |
| 4 | **B** | La protection contre le DNS rebinding rejette les noms non autorisés ; la variable les ajoute explicitement. |
| 5 | **B** | skops refuse les types inconnus au chargement, alors que `pickle` peut exécuter du code. |
| 6 | **B** | `push=false` sur une pull request : construction sans publication, et le job `deploy` est ignoré. |
| 7 | **B** | Le cluster local n'est joignable que depuis votre PC ; le runner y tourne et se connecte à GitHub en sortie. |
| 8 | **B** | Le runner exécute le code des workflows ; un dépôt public l'exposerait à du code non maîtrisé. |
| 9 | **B** | Le script compare les révisions avant et après pour n'annuler que ce qu'il a changé. |
| 10 | **B** | Le tag de commit rend l'image traçable et le retour arrière précis ; `latest` change de sens à chaque build. |

---

## Fin de l'atelier

- [ ] Le dépôt GitHub `mlops-cicd-lab` est **privé** et ne contient ni `secret.env` ni environnement virtuel.
- [ ] MLflow a tourné dans le namespace `mlflow` et était accessible sur 🪟 `http://localhost:30500` ou 🐧 `http://<IP minikube>:30500`.
- [ ] L'expérience `iris-classifier` contient vos runs comparés ; le modèle `iris-classifier` a plusieurs versions, des alias et des tags `approved` / `rejected`.
- [ ] Le service modèle a servi le `champion` depuis le registre, et vous avez changé de modèle sans reconstruire d'image.
- [ ] La CI a été verte sur `main` et rouge sur la pull request défectueuse ; les images `sha-…` sont dans vos Packages.
- [ ] Le CD a déployé un commit, puis annulé automatiquement un déploiement défectueux.
- [ ] Le workflow `Model release` a refusé un modèle et en a publié un autre.
- [ ] Le runner est arrêté, `CD_ENABLED` vaut `false`, les namespaces `iris` et `mlflow` sont supprimés (🐧 et `minikube stop`). Le PAT expirera seul ; vous pouvez aussi le supprimer dans **Developer settings**.
