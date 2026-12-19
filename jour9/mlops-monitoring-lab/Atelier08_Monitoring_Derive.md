# Atelier 08 – Surveiller l'application d'IA : métriques, alertes et dérive des données

> **Cours :** MLOps Fundamentals · **Niveau :** Intermédiaire à avancé · **Durée estimée :** 4 h
> **Prérequis :** Atelier 07 terminé (projet `mlops-cicd-lab`, serveur MLflow, service modèle chargé depuis le registre), cluster Kubernetes local avec au moins **6 Go** de mémoire, **Python 3.12** sur votre PC
> **Fil rouge :** la même application Iris, désormais **observée** en continu : santé du service (Prometheus, Grafana), qualité des données reçues (dérive par rapport aux données d'entraînement), alertes, et rapport d'analyse Evidently
> **Plateformes :** 🪟 **Windows** : Docker Desktop (Kubernetes activé) + VS Code + PowerShell · 🐧 **Ubuntu** 22.04 / 24.04 : Docker Engine + minikube + VS Code + bash
> **Droits d'auteur :** © 2026 Dr. Ing. Maher HENI. Tous droits réservés. Toute modification ou diffusion de cet atelier est soumise à l'autorisation écrite de l'auteur.

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Préparer le projet et relancer la plateforme](#tâche-1-préparer-le-projet-et-relancer-la-plateforme)
- [Tâche 2. Instrumenter l'application avec des métriques Prometheus](#tâche-2-instrumenter-lapplication-avec-des-métriques-prometheus)
- [Tâche 3. Déployer Prometheus, les règles d'alerte et Grafana](#tâche-3-déployer-prometheus-les-règles-dalerte-et-grafana)
- [Tâche 4. Construire le moniteur de dérive](#tâche-4-construire-le-moniteur-de-dérive)
- [Tâche 5. Observer le fonctionnement normal](#tâche-5-observer-le-fonctionnement-normal)
- [Tâche 6. Simuler une dérive des données et l'analyser](#tâche-6-simuler-une-dérive-des-données-et-lanalyser)
- [Tâche 7. Simuler des pannes de service et surveiller le moniteur](#tâche-7-simuler-des-pannes-de-service-et-surveiller-le-moniteur)
- [Tâche 8. Revenir à la normale, rédiger un runbook et nettoyer](#tâche-8-revenir-à-la-normale-rédiger-un-runbook-et-nettoyer)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

À l'Atelier 07, un nouveau modèle n'atteignait la production qu'après une barrière de qualité. Mais cette barrière évalue le modèle **le jour de sa mise en production**, sur des données de test qui ressemblent aux données d'entraînement. Ensuite, le monde change : un nouveau fournisseur livre des fleurs plus grandes, un capteur est remplacé, les clients changent. Le modèle continue de répondre `201`, rapidement et avec assurance… mais ses prédictions deviennent fausses. Rien ne plante : c'est une **panne silencieuse**.

Cet atelier met en place les trois niveaux de surveillance d'une application d'IA :

| Niveau | Question | Outil | Exemples de signaux |
|---|---|---|---|
| **Service** | L'application répond-elle bien ? | Prometheus + Grafana | Débit, taux d'erreur, latence, cibles injoignables |
| **Modèle** | Que prédit-il, et avec quelle version ? | Prometheus + Grafana | Prédictions par classe, version servie, confiance |
| **Données** | Les données reçues ressemblent-elles aux données d'entraînement ? | Moniteur de dérive (Kubernetes) + Evidently (PC) | Test de Kolmogorov-Smirnov, PSI, part des variables en dérive |

Le scénario de l'atelier : après une période normale, un « nouveau fournisseur » envoie des fleurs dont les pétales sont plus longs et plus larges. Vous verrez la dérive apparaître dans les métriques et les alertes, alors que le service reste parfaitement « vert ».

### Architecture

```mermaid
flowchart LR
    U["Navigateur / traffic.py"] --> FE
    subgraph K8S["Cluster Kubernetes (Docker Desktop ou minikube)"]
        subgraph NSI["namespace iris"]
            FE["frontend :30080"] --> BE["backend<br/>/metrics"]
            BE --> MS["model-service<br/>/metrics"]
            BE --> DB[("PostgreSQL<br/>table predictions")]
            DM["drift-monitor :30800<br/>/metrics /drift"]
            DM -- "dernières prédictions" --> DB
        end
        subgraph NSM["namespace mlflow"]
            MLF["MLflow :30500<br/>registre + données d'entraînement"]
        end
        subgraph NSO["namespace monitoring"]
            PR["Prometheus :30900<br/>métriques + règles d'alerte"]
            GR["Grafana :30300<br/>tableau de bord"]
            GR --> PR
        end
        MS -- "champion" --> MLF
        DM -- "référence = données d'entraînement du champion" --> MLF
        PR -- "lit /metrics toutes les 15 s" --> BE & MS & DM
    end
    PC["Votre PC : drift_report.py (Evidently)"] -- "/reference.csv /current.csv" --> DM
```

| Composant | Namespace | Port depuis votre PC | Rôle |
|---|---|---|---|
| Application Iris | `iris` | 30080 | Celle de l'Atelier 07, avec des métriques `/metrics` (backend, service modèle) |
| **drift-monitor** (nouveau) | `iris` | 30800 | Compare les dernières prédictions aux données d'entraînement du champion ; publie le résultat pour Prometheus |
| MLflow | `mlflow` | 30500 | Registre ; chaque run contient maintenant ses **données d'entraînement** (référence de dérive) |
| **Prometheus** (nouveau) | `monitoring` | 30900 | Collecte les métriques, évalue les règles d'alerte |
| **Grafana** (nouveau) | `monitoring` | 30300 | Tableau de bord |
| `drift_report.py` (nouveau) | votre PC | — | Rapport HTML détaillé avec Evidently |

### Windows ou Ubuntu

| | 🪟 Windows | 🐧 Ubuntu |
|---|---|---|
| Cluster | Kubernetes de **Docker Desktop** | **minikube** |
| Terminal et scripts | PowerShell, `scripts/*.ps1` | bash, `scripts/*.sh` |
| Adresse des services depuis le PC | `http://localhost:<port>` | `http://<IP minikube>:<port>` (`minikube ip`) |
| Images construites localement | Visibles directement par le cluster | Construites **dans** minikube (`eval $(minikube docker-env)`) |
| Environnements Python | `py -3.12 -m venv …` puis `.\…\Scripts\Activate.ps1` | `python3 -m venv …` puis `source …/bin/activate` |

Dans chaque tâche, les commandes sont données **deux fois** : **🪟 Sur Windows (PowerShell)** et **🐧 Sur Ubuntu (bash)**. Quand elles sont strictement identiques, un seul bloc est marqué **🪟 🐧 Windows et Ubuntu**.

### Vocabulaire

| Terme | Définition simple |
|---|---|
| **Observabilité** | Capacité à comprendre l'état d'un système à partir de ce qu'il expose : métriques, journaux, traces |
| **Métrique** | Valeur numérique horodatée, avec des **étiquettes** (labels) : `iris_http_requests_total{endpoint="/api/predict",status="201"}` |
| **Counter** / **Gauge** / **Histogram** | Compteur qui ne fait qu'augmenter / valeur qui monte et descend / répartition de valeurs dans des intervalles (*buckets*), pour calculer des percentiles |
| **Scrape** | Prometheus vient **lire** (`GET /metrics`) chaque cible à intervalle régulier (ici 15 s) : c'est un modèle *pull* |
| **PromQL** | Langage de requête de Prometheus : `rate(...)` (vitesse d'un compteur), `sum by (...)`, `histogram_quantile(...)` |
| **Percentile p95** | 95 % des requêtes sont plus rapides que cette durée ; plus parlant qu'une moyenne |
| **Règle d'alerte** | Expression PromQL ; l'alerte est **pending** dès qu'elle est vraie, **firing** si elle le reste pendant la durée `for` |
| **Dérive des données** (*data drift*) | Les données reçues en production n'ont plus la même distribution que les données d'entraînement |
| **Dérive des prédictions** | La répartition des classes prédites change |
| **Dérive de concept** | La relation entre les entrées et la bonne réponse change (on ne peut la mesurer qu'avec les vraies étiquettes) |
| **Référence** / **fenêtre courante** | Données d'entraînement du modèle en production / dernières N données reçues |
| **Test de Kolmogorov-Smirnov (KS)** | Compare deux distributions ; une **p-value** < 0,05 indique qu'elles sont probablement différentes |
| **PSI** | *Population Stability Index* : ampleur du changement d'une distribution (< 0,1 stable, 0,1–0,25 modéré, > 0,25 important) |
| **Evidently** | Bibliothèque open source qui produit des rapports de dérive détaillés (HTML) |
| **Runbook** | Fiche de procédure : que faire quand telle alerte se déclenche |

### Objectifs pédagogiques

1. Instrumenter une API Python avec `prometheus_client` en choisissant des métriques et des étiquettes à cardinalité maîtrisée.
2. Déployer Prometheus avec la découverte automatique des pods Kubernetes et des règles d'alerte.
3. Provisionner Grafana (source de données et tableau de bord sous forme de fichiers).
4. Mesurer la dérive des données avec des tests statistiques, en prenant comme référence les données d'entraînement **du modèle en production**, retrouvées dans MLflow.
5. Distinguer panne de service et panne silencieuse du modèle, et comprendre pourquoi la confiance du modèle ne suffit pas.
6. Produire un rapport de dérive Evidently et rédiger un runbook.

### Base technique

| Composant | Version / remarque |
|---|---|
| Cluster | 🪟 Kubernetes de Docker Desktop · 🐧 minikube (pilote `docker`), avec **6 Go** de mémoire |
| Prometheus | `prom/prometheus:v3.16.0` |
| Grafana | `grafana/grafana:13.3.3` |
| `prometheus-client` | **0.27.0** (backend, service modèle, moniteur de dérive) |
| Moniteur de dérive | Python 3.12, NumPy 2.5.5, SciPy 1.18.1, `mlflow-skinny` 3.18.2 |
| Evidently | **0.7.23**, sur votre PC, avec **pandas 2.3.3** (Evidently 0.7.23 ne fonctionne pas avec pandas 3) |
| MLflow | 3.18.2 (inchangé) |

> ⚠️ Prometheus, Grafana et le moniteur de dérive sont publiés sur des ports du nœud **sans authentification forte** (Grafana : un mot de passe administrateur). C'est acceptable sur votre PC, jamais sur un réseau partagé.

### Livrables

- Le dossier `mlops-monitoring-lab` avec `app/drift-monitor/`, `k8s-monitoring/`, `monitoring/` et les modifications de l'application.
- Prometheus montrant les cibles `backend`, `model-service` et `drift-monitor` **UP**.
- Le tableau de bord Grafana en période normale, puis pendant la dérive.
- Les alertes `IrisFeatureDrift` et `IrisDataDrift` en **firing**, puis `IrisHighErrorRate` lors de la panne simulée.
- Le rapport Evidently `drift_report.html` de la période de dérive.
- Un fichier `RUNBOOK.md` pour l'alerte `IrisDataDrift`.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Arborescence finale

```text
mlops-monitoring-lab/
├── app/
│   ├── frontend/                     # inchangé
│   ├── backend/                      # + metrics.py, /metrics, gunicorn 1 processus 4 threads
│   ├── model-service/                # + /metrics (version servie, inférence)
│   └── drift-monitor/                # NOUVEAU : calcul de la dérive + /metrics
│       ├── Dockerfile  requirements.txt  .dockerignore
│       ├── app/{__init__.py, drift.py, main.py}
│       └── tests/test_drift.py
├── k8s/                              # + annotations Prometheus, 50-drift-monitor.yaml
├── k8s-mlflow/                       # inchangé
├── k8s-monitoring/                   # NOUVEAU : Prometheus + Grafana
│   ├── 00-namespace.yaml  10-prometheus.yaml  20-grafana.yaml  kustomization.yaml
│   ├── grafana.env.example
│   ├── config/{prometheus.yml, alert-rules.yml, grafana-datasource.yaml, grafana-dashboards.yaml}
│   └── dashboards/iris-overview.json
├── monitoring/                       # NOUVEAU : rapport Evidently (sur votre PC)
│   ├── requirements.txt
│   └── drift_report.py
├── training/                         # train.py enregistre les données d'entraînement dans MLflow
├── scripts/                          # + deploy-monitoring.ps1 / .sh
├── tests/
│   ├── smoke_test.py  load_test.py
│   ├── traffic.py                    # NOUVEAU : trafic normal ou en dérive
│   └── iris.csv                      # NOUVEAU : les 150 fleurs du jeu Iris
└── .github/workflows/                # CI : + tests de dérive et de métriques, 4 images
```

> ℹ️ **ZIP compagnon :** tous les fichiers sont fournis dans leur version finale, sauf les fichiers `secret.env` et `grafana.env` (créés à partir des `.example`).

---

## Tâche 1. Préparer le projet et relancer la plateforme

### Objectif

Créer le projet à partir de l'Atelier 07, faire enregistrer les données d'entraînement avec chaque modèle, et relancer MLflow avec un champion.

### Explication du concept

Pour mesurer une dérive, il faut une **référence** : à quoi ressemblaient les données quand le modèle a été entraîné ? La bonne référence est le jeu d'entraînement **du modèle actuellement en production**. Si un nouveau champion est entraîné sur d'autres données, la référence doit changer avec lui.

`train.py` enregistre donc désormais, **dans le run MLflow** de chaque modèle, un artefact `reference/train.csv` : les 120 fleurs d'entraînement et leur étiquette. Le moniteur de dérive (Tâche 4) demandera au registre « qui est le champion ? », puis téléchargera le `train.csv` de son run. C'est la **traçabilité** (lignée) entre un modèle et ses données.

À la fin de l'Atelier 07, les namespaces `iris` et `mlflow` ont été supprimés : on redéploie MLflow, on entraîne et on promeut un champion.

### Instructions pas à pas

1. Copier `mlops-cicd-lab` vers `mlops-monitoring-lab` et créer les nouveaux dossiers.
2. Modifier `training/train.py` et ajouter un test.
3. Créer l'environnement virtuel d'entraînement.
4. Redémarrer le cluster si besoin et redéployer MLflow.
5. Entraîner, enregistrer et promouvoir un modèle `logreg`.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
cd ..
robocopy mlops-cicd-lab mlops-monitoring-lab /E /XD .git .venv venv __pycache__ .pytest_cache .ruff_cache build
cd mlops-monitoring-lab
code .
Remove-Item Atelier07_MLflow_Registry_CICD.md -ErrorAction SilentlyContinue
mkdir app\drift-monitor\app, app\drift-monitor\tests, k8s-monitoring\config, k8s-monitoring\dashboards, monitoring
kubectl config current-context                     # docker-desktop
```

**🐧 Sur Ubuntu (bash) :**

```bash
cd ..
rsync -a --exclude .git --exclude .venv --exclude venv --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache --exclude build mlops-cicd-lab/ mlops-monitoring-lab/
cd mlops-monitoring-lab
code .
rm -f Atelier07_MLflow_Registry_CICD.md
mkdir -p app/drift-monitor/app app/drift-monitor/tests k8s-monitoring/config k8s-monitoring/dashboards monitoring
minikube start                                     # le cluster a été arrêté à la fin de l'Atelier 07
kubectl config current-context                     # minikube
```

`training/train.py` (nouveau bloc « Reference data for drift monitoring » et import de `FEATURES`) :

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

from iris_data import FEATURES, load_splits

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

        # Reference data for drift monitoring (Atelier 08): the exact training set of this
        # model, stored WITH the run. The drift monitor downloads it for the current champion.
        header = ",".join(FEATURES + ["label"])
        rows = [",".join([*(f"{v:.2f}" for v in x), str(y)]) for x, y in zip(X_train, y_train)]
        mlflow.log_text("\n".join([header, *rows]) + "\n", "reference/train.csv")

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

Ajoutez à la fin de `training/tests/test_training.py` :

```python
def test_reference_data_is_logged_with_the_run():
    version = train.main(["--model", "logreg"])
    run_id = MlflowClient().get_model_version(train.MODEL_NAME, version).run_id
    path = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path="reference/train.csv")
    lines = open(path, encoding="utf-8").read().splitlines()
    assert lines[0] == "sepal_length,sepal_width,petal_length,petal_width,label"
    assert len(lines) == 1 + 120
```

Environnement, MLflow et premier champion :

**🪟 Sur Windows (PowerShell) :**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r training/requirements.txt
$env:MLFLOW_DISABLE_TELEMETRY = "true"
$env:MLFLOW_DISABLE_AGENT_HINT = "1"
cd training; python -m pytest -q; cd ..

docker images mlops-mlflow                          # sinon : docker build -t mlops-mlflow:3.18.2 mlflow
.\scripts\deploy-mlflow.ps1
$env:MLFLOW_TRACKING_URI = "http://localhost:30500"
cd training
python train.py --model logreg
python promote.py
cd ..
```

**🐧 Sur Ubuntu (bash) :**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r training/requirements.txt
export MLFLOW_DISABLE_TELEMETRY=true
export MLFLOW_DISABLE_AGENT_HINT=1
(cd training && python -m pytest -q)

eval $(minikube docker-env)
docker images mlops-mlflow                          # sinon : docker build -t mlops-mlflow:3.18.2 mlflow
chmod +x scripts/*.sh
./scripts/deploy-mlflow.sh
export MLFLOW_TRACKING_URI="http://$(minikube ip):30500"
cd training
python train.py --model logreg
python promote.py
cd ..
```

Dans l'interface MLflow, ouvrez le run : l'onglet **Artifacts** contient maintenant `reference/train.csv`.

### Résultats attendus

- `pytest` : `6 passed` (dont `test_reference_data_is_logged_with_the_run`).
- `deployment "mlflow" successfully rolled out`.
- `Registered iris-classifier version 1 with alias 'challenger'` puis `APPROVED: version 1 is now 'champion'` (précision 0.967).
- L'artefact `reference/train.csv` a 121 lignes : l'en-tête `sepal_length,sepal_width,petal_length,petal_width,label` et 120 fleurs.

### Pourquoi est-ce important ?

Une dérive se mesure **par rapport à quelque chose**. Ranger la référence avec le modèle, dans le même run, garantit qu'on compare toujours les données de production aux données qui ont réellement servi à entraîner le modèle en production, même après plusieurs changements de champion.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ConnectionError` vers MLflow | Serveur pas encore prêt ou variable absente | `kubectl -n mlflow get pods` ; redéfinissez `MLFLOW_TRACKING_URI` dans ce terminal |
| `ErrImagePull` sur `mlops-mlflow:3.18.2` | Image absente | 🪟 `docker build -t mlops-mlflow:3.18.2 mlflow` · 🐧 la même chose après `eval $(minikube docker-env)` |
| Message `INFO mlflow.agent.hint …` | Information de MLflow, sans conséquence | `MLFLOW_DISABLE_AGENT_HINT=1` le masque |
| `NameError: name 'FEATURES' is not defined` | Import non modifié | `from iris_data import FEATURES, load_splits` |
| 🐧 `minikube start` : IP différente de l'Atelier 07 | Nouvelle IP du nœud | Utilisez toujours `$(minikube ip)` |

---

## Tâche 2. Instrumenter l'application avec des métriques Prometheus

### Objectif

Ajouter un point d'accès `/metrics` au backend et au service modèle, avec des compteurs, des histogrammes et une jauge d'information, puis déployer l'application.

### Explication du concept

La bibliothèque `prometheus_client` garde les métriques **en mémoire** et les expose au format texte sur `/metrics`. Prometheus vient les lire toutes les 15 secondes.

| Métrique | Type | Étiquettes | Sert à calculer |
|---|---|---|---|
| `iris_http_requests_total` | Counter | `method`, `endpoint`, `status` | Débit, taux d'erreur |
| `iris_http_request_duration_seconds` | Histogram | `endpoint` | Latence p50 / p95 |
| `iris_predictions_total` | Counter | `prediction` | Répartition des classes prédites |
| `iris_prediction_confidence` | Histogram | — | Répartition de la confiance |
| `iris_model_info` | Gauge (= 1) | `model_name`, `model_alias`, `model_version`, `model_type` | Version servie par chaque pod |
| `iris_model_predictions_total` | Counter | `model_version`, `prediction` | Prédictions par version |
| `iris_model_inference_seconds` | Histogram | — | Temps de calcul du modèle seul |

Trois règles de conception :

- **Cardinalité** : chaque combinaison d'étiquettes crée une série temporelle. L'étiquette `endpoint` utilise le **modèle de route** (`/api/history`), jamais l'URL brute (`/api/history?limit=7`), sinon chaque paramètre différent créerait une série.
- **`/metrics` n'est pas publié** : nginx ne relaie que `/api/…`. Seul Prometheus, dans le cluster, lit les métriques.
- **Un seul processus par pod** : les métriques vivent dans la mémoire du processus. Avec 2 workers gunicorn, chaque lecture de `/metrics` tomberait sur un worker différent et verrait des compteurs différents. Le backend passe donc à **1 processus et 4 threads** ; on monte en charge en ajoutant des **pods**.

Les pods déclarent qu'ils veulent être lus avec deux **annotations**, utilisées par Prometheus à la Tâche 3 :

```yaml
annotations:
  prometheus.io/scrape: "true"
  prometheus.io/path: /metrics
```

### Instructions pas à pas

1. Créer `app/backend/metrics.py`, modifier `app.py`, `requirements.txt` et `Dockerfile`, ajouter `tests/test_metrics.py`.
2. Modifier `app/model-service/app/main.py` et `requirements.txt`.
3. Ajouter les annotations dans `k8s/20-model-service.yaml` et `k8s/30-backend.yaml`.
4. Lancer les tests du backend.
5. Construire les trois images de l'application et déployer (le moniteur de dérive viendra à la Tâche 4).
6. Lire `/metrics` depuis l'intérieur du cluster.

### Commandes

`app/backend/metrics.py` :

```python
"""Prometheus metrics of the backend (exposed on GET /metrics, NOT published by nginx).

Labels use the route TEMPLATE (/api/history), never the raw URL (/api/history?limit=7):
a label must have a small, bounded set of values, otherwise Prometheus explodes.
"""
from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "iris_http_requests_total", "HTTP requests handled by the backend",
    ["method", "endpoint", "status"],
)
LATENCY = Histogram(
    "iris_http_request_duration_seconds", "Duration of the backend HTTP requests",
    ["endpoint"], buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
PREDICTIONS = Counter(
    "iris_predictions_total", "Predictions returned to the users", ["prediction"],
)
CONFIDENCE = Histogram(
    "iris_prediction_confidence", "Confidence (highest probability) of each prediction",
    buckets=(0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0),
)
```

`app/backend/app.py` :

```python
"""Flask backend: glue between the web front-end, the model service and the database."""
import os
import socket
import time

import requests
from flask import Flask, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import create_engine, delete, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from metrics import CONFIDENCE, LATENCY, PREDICTIONS, REQUESTS
from models import Base, Prediction
from validation import validate_payload


def init_db(engine, retries: int = 15, delay: float = 2.0) -> None:
    """Create the tables, waiting for the database if it is not ready yet."""
    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(engine)
            return
        except SQLAlchemyError as exc:
            print(f"[init_db] attempt {attempt}/{retries} failed: {exc.__class__.__name__}", flush=True)
            time.sleep(delay)
    raise RuntimeError("Database is not reachable")


def create_app(database_url: str | None = None, model_service_url: str | None = None) -> Flask:
    app = Flask(__name__)
    database_url = database_url or os.environ["DATABASE_URL"]
    model_url = (model_service_url or os.getenv("MODEL_SERVICE_URL", "http://model-service:8000")).rstrip("/")

    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    init_db(engine)

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record_metrics(response):
        """Count every request and measure its duration (except the scrapes of /metrics)."""
        if request.path != "/metrics":
            endpoint = request.url_rule.rule if request.url_rule else "unmatched"
            REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
            LATENCY.labels(endpoint).observe(time.perf_counter() - g.start)
        return response

    @app.get("/metrics")
    def metrics():
        """Read by Prometheus every 15 s."""
        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    @app.get("/api/live")
    def live():
        """Liveness: the process answers. Used by the Kubernetes probes.
        `pod` shows which replica answered (load balancing demo)."""
        return jsonify(status="alive", pod=socket.gethostname())

    @app.get("/api/health")
    def health():
        """Readiness: the database AND the model service must answer."""
        status = {"database": "ok", "model_service": "ok"}
        try:
            with Session() as session:
                session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            status["database"] = "down"
        try:
            requests.get(f"{model_url}/health", timeout=2).raise_for_status()
        except requests.exceptions.RequestException:
            status["model_service"] = "down"
        healthy = all(v == "ok" for v in status.values())
        return jsonify(status="ok" if healthy else "degraded", **status), (200 if healthy else 503)

    @app.post("/api/predict")
    def predict():
        features, error = validate_payload(request.get_json(silent=True))
        if error:
            return jsonify(error=error), 400

        start = time.perf_counter()
        try:
            response = requests.post(f"{model_url}/predict", json=features, timeout=5)
            response.raise_for_status()
            result = response.json()
            label = result["prediction"]
            probabilities = result["probabilities"]
        except (requests.exceptions.RequestException, ValueError, KeyError):
            return jsonify(error="model service unavailable"), 503
        latency_ms = round((time.perf_counter() - start) * 1000, 1)

        confidence = max(probabilities.values())
        record = Prediction(
            **features,
            prediction=label,
            confidence=confidence,
            latency_ms=latency_ms,
        )
        try:
            with Session() as session:
                session.add(record)
                session.commit()
                body = record.to_dict()
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

        PREDICTIONS.labels(label).inc()
        CONFIDENCE.observe(confidence)
        body.update(class_id=result.get("class_id"), probabilities=probabilities)
        return jsonify(body), 201

    @app.get("/api/history")
    def history():
        limit = min(max(request.args.get("limit", default=20, type=int), 1), 100)
        try:
            with Session() as session:
                rows = session.execute(
                    select(Prediction).order_by(Prediction.id.desc()).limit(limit)
                ).scalars().all()
                return jsonify([row.to_dict() for row in rows])
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

    @app.get("/api/stats")
    def stats():
        try:
            with Session() as session:
                per_class = session.execute(
                    select(Prediction.prediction, func.count()).group_by(Prediction.prediction)
                ).all()
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503
        counts = {label: count for label, count in per_class}
        return jsonify(total=sum(counts.values()), per_class=counts)

    @app.delete("/api/history")
    def clear_history():
        try:
            with Session() as session:
                result = session.execute(delete(Prediction))
                session.commit()
                return jsonify(deleted=result.rowcount)
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

    return app
```

Ajoutez à `app/backend/requirements.txt` :

```text
prometheus-client==0.27.0
```

`app/backend/Dockerfile` (seule la dernière commande change) :

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/live')" || exit 1

# ONE process with 4 threads: the Prometheus metrics live in the memory of the process.
# With several gunicorn workers, each scrape of /metrics would reach a different worker and
# see different counters (prometheus_client then needs its "multiprocess" mode).
# Scaling is done with more PODS (replicas), not more workers.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app:create_app()"]
```

`app/backend/tests/test_metrics.py` :

```python
"""The backend exposes Prometheus metrics. The database is a temporary SQLite file and
the model service is replaced by a fake answer: no container needed.
Run from the backend folder:  python -m pytest -q
"""
import pytest

import app as backend_app

VALID = {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2}


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"prediction": "setosa", "class_id": 0,
                "probabilities": {"setosa": 0.97, "versicolor": 0.02, "virginica": 0.01}}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(backend_app.requests, "post", lambda *args, **kwargs: FakeResponse())
    application = backend_app.create_app(f"sqlite:///{tmp_path / 'test.db'}", "http://model-service:8000")
    return application.test_client()


def metric_value(text, line_start):
    for line in text.splitlines():
        if line.startswith(line_start):
            return float(line.rsplit(" ", 1)[1])
    return 0.0


def test_metrics_endpoint_is_prometheus_text(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["Content-Type"]
    assert "iris_http_requests_total" in response.get_data(as_text=True)


def test_prediction_updates_counters(client):
    before = client.get("/metrics").get_data(as_text=True)
    assert client.post("/api/predict", json=VALID).status_code == 201
    after = client.get("/metrics").get_data(as_text=True)
    key = 'iris_predictions_total{prediction="setosa"}'
    assert metric_value(after, key) == metric_value(before, key) + 1
    req = 'iris_http_requests_total{endpoint="/api/predict",method="POST",status="201"}'
    assert metric_value(after, req) >= 1


def test_errors_and_route_templates(client):
    client.post("/api/predict", json={"sepal_length": -1})
    client.get("/api/history?limit=3")
    text = client.get("/metrics").get_data(as_text=True)
    assert 'endpoint="/api/predict",method="POST",status="400"' in text
    assert 'endpoint="/api/history"' in text          # the query string is NOT a label
    assert "limit=3" not in text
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
from fastapi import FastAPI, Response
from mlflow import MlflowClient
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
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

# --- Prometheus metrics (GET /metrics) ---
MODEL_INFO = Gauge(
    "iris_model_info", "Model served by this pod (the value is always 1, the information is in the labels)",
    ["model_name", "model_alias", "model_version", "model_type"],
)
MODEL_INFO.labels(MODEL_NAME, MODEL_ALIAS, str(model_version.version), type(model).__name__).set(1)
MODEL_PREDICTIONS = Counter(
    "iris_model_predictions_total", "Predictions computed by the model", ["model_version", "prediction"],
)
INFERENCE = Histogram(
    "iris_model_inference_seconds", "Time spent in model.predict + predict_proba",
    buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25),
)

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


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/predict")
def predict(features: IrisFeatures):
    row = [[features.sepal_length, features.sepal_width,
            features.petal_length, features.petal_width]]
    with INFERENCE.time():
        label = str(model.predict(row)[0])
        proba = model.predict_proba(row)[0]
    MODEL_PREDICTIONS.labels(str(model_version.version), label).inc()
    return {
        "prediction": label,
        "class_id": CLASS_NAMES.index(label),
        "probabilities": {name: round(float(p), 3) for name, p in zip(CLASS_NAMES, proba)},
    }
```

Ajoutez à `app/model-service/requirements.txt` :

```text
prometheus-client==0.27.0
```

Dans `k8s/20-model-service.yaml` et `k8s/30-backend.yaml`, ajoutez les annotations sous `template.metadata` (même niveau que `labels`) :

```yaml
  template:
    metadata:
      labels:
        app: backend                     # model-service dans 20-model-service.yaml
      annotations:                       # read by Prometheus (Tâche 3)
        prometheus.io/scrape: "true"
        prometheus.io/path: /metrics
```

`k8s/kustomization.yaml` (**version finale** ; la ligne `50-drift-monitor.yaml` et la ConfigMap `drift-config` servent à la Tâche 4 : mettez la ligne de `resources` en commentaire pour l'instant) :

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
  - 50-drift-monitor.yaml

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
  # Drift monitor settings (Tâche 4)
  - name: drift-config
    literals:
      - DRIFT_WINDOW_SIZE=100           # last N predictions compared with the reference
      - DRIFT_MIN_SAMPLES=30            # below this, no computation
      - DRIFT_INTERVAL_SECONDS=30
      - DRIFT_P_VALUE_THRESHOLD=0.05    # KS test: drift if p-value < 0.05
      - DRIFT_SHARE_THRESHOLD=0.5       # dataset drift if >= 50 % of the features drifted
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
  - name: iris-drift-monitor
    newTag: local
```

Tests, images et déploiement :

**🪟 Sur Windows (PowerShell) :**

```powershell
pip install flask sqlalchemy prometheus-client==0.27.0
cd app\backend; python -m pytest -q; cd ..\..

docker build -t iris-frontend:local app/frontend
docker build -t iris-backend:local app/backend
docker build -t iris-model-service:local app/model-service
kubectl apply -f k8s/00-namespace.yaml
kubectl apply -k k8s
kubectl -n iris rollout status deployment/backend
kubectl -n iris rollout status deployment/model-service
kubectl -n iris rollout status deployment/frontend
python tests/smoke_test.py

$metrics = "import urllib.request; print(urllib.request.urlopen('http://localhost:5000/metrics').read().decode())"
kubectl -n iris exec deploy/backend -- python -c $metrics | Select-String "^iris_"
$metrics = "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())"
kubectl -n iris exec deploy/model-service -- python -c $metrics | Select-String "^iris_model"
```

**🐧 Sur Ubuntu (bash) :**

```bash
pip install flask sqlalchemy prometheus-client==0.27.0
(cd app/backend && python -m pytest -q)

eval $(minikube docker-env)
docker build -t iris-frontend:local app/frontend
docker build -t iris-backend:local app/backend
docker build -t iris-model-service:local app/model-service
kubectl apply -f k8s/00-namespace.yaml
kubectl apply -k k8s
kubectl -n iris rollout status deployment/backend
kubectl -n iris rollout status deployment/model-service
kubectl -n iris rollout status deployment/frontend
export BASE_URL="http://$(minikube ip):30080"
python tests/smoke_test.py

kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:5000/metrics').read().decode())" | grep "^iris_"
kubectl -n iris exec deploy/model-service -- python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())" | grep "^iris_model"
```

### Résultats attendus

- Tests du backend : `19 passed` (16 de validation + 3 de métriques).
- `smoke_test.py` : `ALL TESTS PASSED`.
- `/metrics` du backend contient par exemple `iris_http_requests_total{endpoint="/api/predict",method="POST",status="201"} 3.0`, `…status="400"} 1.0` (l'entrée invalide du smoke test) et `iris_predictions_total{prediction="setosa"} 1.0`. Selon le pod interrogé, les valeurs diffèrent : chaque pod a ses propres compteurs.
- `/metrics` du service modèle contient `iris_model_info{model_alias="champion",model_name="iris-classifier",model_type="LogisticRegression",model_version="1"} 1.0`.
- Le frontend ne publie pas `/metrics` : `http://localhost:30080/metrics` (🐧 `http://<IP minikube>:30080/metrics`) renvoie `404`.

### Pourquoi est-ce important ?

On ne peut surveiller que ce qui est mesuré. Choisir peu de métriques, bien nommées, avec des étiquettes à valeurs bornées, donne des tableaux de bord lisibles et un Prometheus qui reste léger. L'étiquette `model_version` relie chaque mesure au modèle qui l'a produite.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: No module named 'prometheus_client'` | Dépendance non installée / image non reconstruite | Ajoutez `prometheus-client==0.27.0` au `requirements.txt` et reconstruisez |
| `ModuleNotFoundError: metrics` (tests) | Tests lancés depuis un autre dossier | `cd app/backend` |
| `Duplicated timeseries in CollectorRegistry` | Métriques créées deux fois (copier-coller dans `create_app`) | Les métriques sont définies **une seule fois**, au niveau du module `metrics.py` |
| `model-service` ne démarre pas | Pas de champion | Tâche 1 : `train.py` puis `promote.py` |
| Les compteurs repartent de zéro | Pod redémarré (les métriques sont en mémoire) | Normal : `rate()` dans Prometheus gère ces remises à zéro |

---

## Tâche 3. Déployer Prometheus, les règles d'alerte et Grafana

### Objectif

Déployer Prometheus et Grafana dans le namespace `monitoring`, vérifier la découverte automatique des pods, écrire ses premières requêtes PromQL et lire les règles d'alerte.

### Explication du concept

**Découverte des cibles.** Les pods changent sans cesse (redémarrages, mises à l'échelle). Plutôt qu'une liste d'adresses, Prometheus interroge l'**API Kubernetes** (`kubernetes_sd_configs`, rôle `pod`, namespace `iris`) et applique des **relabel_configs** :

1. garder les pods annotés `prometheus.io/scrape: "true"` ;
2. garder le port de conteneur nommé `http` ;
3. utiliser l'annotation `prometheus.io/path` comme chemin ;
4. copier le label `app`, le nom du pod et le namespace dans les étiquettes des métriques.

Pour lire la liste des pods, Prometheus a besoin d'un **ServiceAccount** associé à un rôle limité aux verbes `get`, `list` et `watch` sur les **pods** (RBAC). Rien d'autre.

**Règles d'alerte** (`config/alert-rules.yml`) :

| Alerte | Condition | `for` | Gravité |
|---|---|---|---|
| `IrisTargetDown` | Un pod annoté ne répond plus au scrape (`up == 0`) | 1 min | critical |
| `IrisHighErrorRate` | Plus de 5 % de réponses 5xx sur `/api/predict` (2 min glissantes) | 1 min | critical |
| `IrisHighLatency` | p95 de `/api/predict` > 500 ms | 2 min | warning |
| `IrisDataDrift` | Le moniteur signale une dérive du jeu de données | 1 min | critical |
| `IrisFeatureDrift` | Une variable a dérivé (une alerte par variable) | 2 min | warning |
| `IrisDriftMonitorNoResult` | Pas de calcul de dérive depuis 5 min, **ou métrique absente** | 2 min | warning |

La dernière règle répond à la question « qui surveille le surveillant ? » : si le moniteur de dérive tombe, ses métriques **disparaissent**, et `IrisDataDrift` ne pourrait plus jamais se déclencher. `absent(...)` détecte cette disparition.

**Grafana** est **provisionné** : la source de données Prometheus et le tableau de bord sont des fichiers (ConfigMaps) lus au démarrage. Le tableau de bord est versionné dans Git comme le reste du code, et ne peut pas être modifié par erreur dans l'interface (`allowUiUpdates: false`).

L'historique de Prometheus est stocké dans un `emptyDir` : il est perdu si le pod redémarre. En production, on utiliserait un volume persistant.

### Instructions pas à pas

1. Créer les fichiers de `k8s-monitoring/` (la configuration, les règles, les manifestes, le tableau de bord).
2. Créer `k8s-monitoring/grafana.env` et les scripts `deploy-monitoring`.
3. Déployer.
4. Dans Prometheus : **Status → Target health**, puis **Query**, puis **Alerts**.
5. Se connecter à Grafana.

### Commandes

`k8s-monitoring/00-namespace.yaml` :

```yaml
# Observability tools (Prometheus, Grafana) live in their own namespace.
apiVersion: v1
kind: Namespace
metadata:
  name: monitoring
```

`k8s-monitoring/config/prometheus.yml` :

```yaml
# Prometheus: WHAT to collect (scrape_configs) and WHICH alert rules to evaluate.
global:
  scrape_interval: 15s          # read every target every 15 s
  evaluation_interval: 15s      # evaluate the alert rules every 15 s

rule_files:
  - /etc/prometheus/alert-rules.yml

scrape_configs:
  # Prometheus itself
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  # Every pod of the "iris" namespace that opts in with the annotation
  # prometheus.io/scrape: "true" (backend, model-service, drift-monitor).
  # Pods come and go: Prometheus asks the Kubernetes API for the current list.
  - job_name: iris
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [iris]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep                # only the container port named "http"
        regex: http
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        action: replace
        regex: (.+)
        target_label: __metrics_path__
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
```

`k8s-monitoring/config/alert-rules.yml` :

```yaml
# Alert rules. An alert is "pending" as soon as its expression is true, and "firing"
# when it has stayed true for the "for" duration (avoids alerts on short spikes).
groups:
  - name: iris-service
    rules:
      - alert: IrisTargetDown
        expr: up{job="iris"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "{{ $labels.app }} ({{ $labels.pod }}) ne répond plus à Prometheus"

      - alert: IrisHighErrorRate
        expr: |
          sum(rate(iris_http_requests_total{endpoint="/api/predict",status=~"5.."}[2m]))
            / sum(rate(iris_http_requests_total{endpoint="/api/predict"}[2m])) > 0.05
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Plus de 5 % des prédictions échouent (erreurs 5xx)"
          description: "Taux d'erreur actuel : {{ $value | humanizePercentage }}"

      - alert: IrisHighLatency
        expr: |
          histogram_quantile(0.95,
            sum by (le) (rate(iris_http_request_duration_seconds_bucket{endpoint="/api/predict"}[5m]))) > 0.5
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Latence p95 de /api/predict supérieure à 500 ms"
          description: "p95 actuel : {{ $value | humanizeDuration }}"

  - name: iris-model
    rules:
      - alert: IrisDataDrift
        expr: max(iris_drift_detected) == 1
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Dérive des données d'entrée : la moitié des variables ou plus ont changé"
          description: "Comparer les données récentes aux données d'entraînement (rapport Evidently), puis décider d'un réentraînement."

      - alert: IrisFeatureDrift
        expr: max by (feature) (iris_drift_feature_drifted) == 1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "La variable {{ $labels.feature }} a dérivé (p-value KS < 0,05)"

      # "Who monitors the monitor?" If the drift monitor stops computing, or disappears
      # completely (its metrics are then ABSENT), the drift alerts above can never fire.
      - alert: IrisDriftMonitorNoResult
        expr: |
          (time() - max(iris_drift_last_run_timestamp_seconds) > 300)
            or absent(iris_drift_last_run_timestamp_seconds)
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Aucun résultat de dérive récent (moniteur arrêté, ou moins de 30 prédictions en base)"
          description: "Vérifier le pod drift-monitor, l'accès à MLflow et l'existence d'un champion."
```

`k8s-monitoring/10-prometheus.yaml` :

```yaml
# Prometheus needs to READ the list of pods (service discovery): a ServiceAccount
# with a read-only role on pods. Nothing else.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus-pod-reader
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: prometheus-pod-reader
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus
  labels:
    app: prometheus
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: prometheus
  template:
    metadata:
      labels:
        app: prometheus
    spec:
      serviceAccountName: prometheus
      containers:
        - name: prometheus
          image: prom/prometheus:v3.16.0
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --storage.tsdb.retention.time=2d
          ports:
            - name: http
              containerPort: 9090
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: data
              mountPath: /prometheus
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: http
            periodSeconds: 20
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
      volumes:
        - name: config
          configMap:
            name: prometheus-config        # prometheus.yml + alert-rules.yml
        - name: data
          emptyDir: {}                     # lab: the history is lost if the pod restarts
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus
  labels:
    app: prometheus
spec:
  type: NodePort
  selector:
    app: prometheus
  ports:
    - name: http
      port: 9090
      targetPort: http
      nodePort: 30900
```

`k8s-monitoring/config/grafana-datasource.yaml` :

```yaml
# Grafana: Prometheus data source, created automatically at startup (provisioning).
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
```

`k8s-monitoring/config/grafana-dashboards.yaml` :

```yaml
# Grafana: load every dashboard JSON file found in /etc/grafana/dashboards.
apiVersion: 1
providers:
  - name: iris
    folder: MLOps
    type: file
    disableDeletion: true
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/dashboards
```

`k8s-monitoring/20-grafana.yaml` :

```yaml
# Grafana: dashboards. Data source and dashboard are provisioned from ConfigMaps.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: grafana
  labels:
    app: grafana
spec:
  replicas: 1
  selector:
    matchLabels:
      app: grafana
  template:
    metadata:
      labels:
        app: grafana
    spec:
      containers:
        - name: grafana
          image: grafana/grafana:13.3.3
          ports:
            - name: http
              containerPort: 3000
          envFrom:
            - secretRef:
                name: grafana-secret       # GF_SECURITY_ADMIN_USER / _PASSWORD
          env:
            - name: GF_USERS_ALLOW_SIGN_UP
              value: "false"
            - name: GF_ANALYTICS_REPORTING_ENABLED
              value: "false"
            - name: GF_ANALYTICS_CHECK_FOR_UPDATES
              value: "false"
            - name: GF_PLUGINS_PREINSTALL_DISABLED      # no plugin download at startup
              value: "true"
            - name: GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH
              value: /etc/grafana/dashboards/iris-overview.json
          volumeMounts:
            - name: datasources
              mountPath: /etc/grafana/provisioning/datasources
              readOnly: true
            - name: dashboard-providers
              mountPath: /etc/grafana/provisioning/dashboards
              readOnly: true
            - name: dashboards
              mountPath: /etc/grafana/dashboards
              readOnly: true
          readinessProbe:
            httpGet:
              path: /api/health
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /api/health
              port: http
            initialDelaySeconds: 30
            periodSeconds: 20
          resources:
            requests:
              cpu: 50m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
      volumes:
        - name: datasources
          configMap:
            name: grafana-datasources
        - name: dashboard-providers
          configMap:
            name: grafana-dashboard-providers
        - name: dashboards
          configMap:
            name: grafana-dashboards
---
apiVersion: v1
kind: Service
metadata:
  name: grafana
  labels:
    app: grafana
spec:
  type: NodePort
  selector:
    app: grafana
  ports:
    - name: http
      port: 3000
      targetPort: http
      nodePort: 30300
```

`k8s-monitoring/grafana.env.example` :

```text
GF_SECURITY_ADMIN_USER=admin
GF_SECURITY_ADMIN_PASSWORD=change_me_please
```

`k8s-monitoring/kustomization.yaml` :

```yaml
# Observability: Prometheus (metrics + alert rules) and Grafana (dashboards).
#   kubectl apply -f k8s-monitoring/00-namespace.yaml   (once)
#   kubectl apply -k k8s-monitoring
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: monitoring

labels:
  - pairs:
      app.kubernetes.io/part-of: monitoring
    includeSelectors: false

resources:
  - 10-prometheus.yaml
  - 20-grafana.yaml

secretGenerator:
  - name: grafana-secret
    envs:
      - grafana.env

# Changing a file below changes the ConfigMap name (hash) and restarts the pods.
configMapGenerator:
  - name: prometheus-config
    files:
      - config/prometheus.yml
      - config/alert-rules.yml
  - name: grafana-datasources
    files:
      - datasource.yaml=config/grafana-datasource.yaml
  - name: grafana-dashboard-providers
    files:
      - dashboards.yaml=config/grafana-dashboards.yaml
  - name: grafana-dashboards
    files:
      - dashboards/iris-overview.json
```

`k8s-monitoring/dashboards/iris-overview.json` : copiez-le depuis le ZIP compagnon (17 panneaux, environ 600 lignes). Il est décrit panneau par panneau à la Tâche 5.

**🪟 Sur Windows** — `scripts/deploy-monitoring.ps1` :

```powershell
<#
.SYNOPSIS
  Deploy (or update) Prometheus and Grafana in the "monitoring" namespace.
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    if (-not (Test-Path "k8s-monitoring/grafana.env")) {
        Copy-Item "k8s-monitoring/grafana.env.example" "k8s-monitoring/grafana.env"
        Write-Warning "k8s-monitoring/grafana.env created from grafana.env.example: change the password."
    }

    Invoke-Step "Namespace monitoring" { kubectl apply -f k8s-monitoring/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s-monitoring)" { kubectl apply -k k8s-monitoring }
    Invoke-Step "Waiting for deployment/prometheus" { kubectl -n monitoring rollout status deployment/prometheus --timeout=180s }
    Invoke-Step "Waiting for deployment/grafana" { kubectl -n monitoring rollout status deployment/grafana --timeout=180s }

    kubectl -n monitoring get pods,svc
    Write-Host "Prometheus: http://localhost:30900   Grafana: http://localhost:30300" -ForegroundColor Green
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/deploy-monitoring.sh` :

```bash
#!/usr/bin/env bash
# Deploy (or update) Prometheus and Grafana in the "monitoring" namespace.   Usage: ./scripts/deploy-monitoring.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f k8s-monitoring/grafana.env ]; then
  cp k8s-monitoring/grafana.env.example k8s-monitoring/grafana.env
  echo "WARNING: k8s-monitoring/grafana.env created from grafana.env.example: change the password."
fi

echo "==> Namespace monitoring";  kubectl apply -f k8s-monitoring/00-namespace.yaml
echo "==> Manifests";             kubectl apply -k k8s-monitoring
echo "==> Waiting for deployment/prometheus"
kubectl -n monitoring rollout status deployment/prometheus --timeout=180s
echo "==> Waiting for deployment/grafana"
kubectl -n monitoring rollout status deployment/grafana --timeout=180s

kubectl -n monitoring get pods,svc
if [ "$(kubectl config current-context)" = "minikube" ]; then
  ip="$(minikube ip)"
else
  ip="localhost"
fi
echo "Prometheus: http://$ip:30900   Grafana: http://$ip:30300"
```

Déployer et explorer :

**🪟 Sur Windows (PowerShell) :**

```powershell
Copy-Item k8s-monitoring\grafana.env.example k8s-monitoring\grafana.env
code k8s-monitoring\grafana.env                    # changez le mot de passe
.\scripts\deploy-monitoring.ps1
Start-Process http://localhost:30900/targets
Start-Process http://localhost:30300
```

**🐧 Sur Ubuntu (bash) :**

```bash
cp k8s-monitoring/grafana.env.example k8s-monitoring/grafana.env
code k8s-monitoring/grafana.env                    # changez le mot de passe
./scripts/deploy-monitoring.sh
xdg-open "http://$(minikube ip):30900/targets"
xdg-open "http://$(minikube ip):30300"
```

Dans Prometheus, onglet **Query**, exécutez une à une ces requêtes (mode **Table**, puis **Graph**) :

```text
up
iris_model_info
sum by (status) (iris_http_requests_total)
sum by (status) (rate(iris_http_requests_total{endpoint="/api/predict"}[5m]))
histogram_quantile(0.95, sum by (le) (rate(iris_http_request_duration_seconds_bucket{endpoint="/api/predict"}[5m])))
```

Ouvrez ensuite **Alerts**, puis connectez-vous à Grafana avec l'utilisateur `admin` et le mot de passe de `grafana.env`.

### Résultats attendus

- `kubectl -n monitoring get pods` : `prometheus-…` et `grafana-…` en `1/1 Running`.
- **Target health** : le job `prometheus` (1 cible) et le job `iris` avec **4 cibles UP** : 2 pods `backend` et 2 pods `model-service`. Le frontend et la base n'apparaissent pas : ils ne sont pas annotés.
- `up` renvoie `1` pour chaque cible ; `iris_model_info` renvoie deux séries (une par pod `model-service`), avec `model_version="1"`.
- `sum by (status) (iris_http_requests_total)` additionne les compteurs des deux pods backend.
- **Alerts** : 6 règles réparties en 2 groupes ; `IrisDriftMonitorNoResult` est **pending** puis **firing** : c'est normal, le moniteur de dérive n'est pas encore déployé (la métrique est absente).
- Grafana : après connexion, le tableau de bord **Iris - service, modèle et dérive** (dossier **MLOps**) s'affiche comme page d'accueil ; les panneaux de dérive sont vides (`No data`).

### Pourquoi est-ce important ?

La découverte automatique est ce qui rend la surveillance compatible avec Kubernetes : un pod ajouté par l'autoscaling ou recréé après une panne est surveillé sans rien changer. Et des alertes **écrites dans des fichiers** sont relues, testées et versionnées comme du code.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Job `iris` sans cible | Pods sans annotations, ou port non nommé `http` | Vérifiez les annotations et `ports[].name` ; `kubectl apply -k k8s` |
| Prometheus, journaux : `pods is forbidden` | RBAC absent ou mal lié | Recopiez `10-prometheus.yaml` (ServiceAccount, ClusterRole, ClusterRoleBinding) |
| Pod `prometheus` en `CrashLoopBackOff` | Erreur dans `prometheus.yml` ou les règles | `kubectl -n monitoring logs deploy/prometheus` : la ligne fautive est indiquée |
| Cible `DOWN`, `connection refused` | Le pod n'expose pas `/metrics` (image pas reconstruite) | Reconstruisez l'image et redémarrez le Deployment |
| Grafana : tableau de bord absent | Fichier JSON absent ou invalide | `kubectl -n monitoring logs deploy/grafana` ; vérifiez `dashboards/iris-overview.json`. Sinon : **Dashboards → New → Import** du fichier JSON |
| Grafana : `Invalid username or password` | Mot de passe modifié après le premier démarrage, ou `grafana.env` différent | `kubectl -n monitoring rollout restart deployment/grafana` (les données de Grafana ne sont pas persistantes) |
| 🐧 Pages injoignables | IP de minikube | `minikube ip` ; sinon `kubectl -n monitoring port-forward svc/grafana 3000:3000` |

---

## Tâche 4. Construire le moniteur de dérive

### Objectif

Écrire, tester et déployer le service `drift-monitor`, qui compare en continu les dernières prédictions aux données d'entraînement du champion.

### Explication du concept

Toutes les 30 secondes, le moniteur :

1. demande au registre MLflow quelle version porte l'alias `champion` ; si elle a changé, il télécharge le `reference/train.csv` de son run ;
2. lit les **100 dernières prédictions** dans la table `predictions` de l'application (la **fenêtre courante**) ;
3. si la fenêtre contient au moins 30 lignes, calcule la dérive et met à jour ses métriques.

**Les calculs** (`app/drift.py`, fonctions pures testées sans réseau) :

| Mesure | Méthode | Décision |
|---|---|---|
| Dérive d'une variable | Test de **Kolmogorov-Smirnov** à deux échantillons (fenêtre contre référence) | p-value < 0,05 → la variable a dérivé |
| Ampleur | **PSI** sur 10 intervalles construits sur les quantiles de la référence | Indication seulement (bruitée sur 100 valeurs) |
| Dérive du jeu de données | Part des variables en dérive | ≥ 50 % (2 variables sur 4) → dérive |
| Dérive des prédictions | Test du **chi-deux** : proportions des classes prédites contre celles de l'entraînement | p-value < 0,05 → dérive (tableau de bord uniquement) |
| Confiance | Moyenne de la confiance dans la fenêtre | Tableau de bord uniquement |

Ce sont les mêmes tests et le même seuil que ceux d'Evidently pour de petits jeux de données numériques : le rapport de la Tâche 6 donnera les mêmes p-values.

**Pourquoi ces seuils ?** Sur 300 fenêtres de 100 fleurs tirées de la même population, cette méthode a déclaré **0 %** de dérives du jeu de données ; avec des pétales décalés de la moitié du scénario de dérive, **100 %**. Le test du chi-deux sur les classes donne en revanche environ **6 %** de fausses alertes : c'est pourquoi il n'y a pas d'alerte sur la dérive des prédictions seule.

Le moniteur publie aussi `/drift` (le dernier résultat en JSON), `/reference.csv` et `/current.csv` (les données qu'il a comparées), utilisés par le rapport Evidently.

### Instructions pas à pas

1. Créer les fichiers de `app/drift-monitor/`.
2. Lancer les tests unitaires.
3. Créer `k8s/50-drift-monitor.yaml` et activer la ligne correspondante dans `k8s/kustomization.yaml`.
4. Mettre à jour les scripts (`build-images`, `deploy`, `status`).
5. Construire l'image et déployer avec le script.
6. Vérifier : cible Prometheus, `/health`, `/drift`, `/reference.csv`.

### Commandes

`app/drift-monitor/app/drift.py` :

```python
"""Drift statistics (pure functions, no I/O: easy to test).

For each feature, the window of recent production inputs is compared with the
reference data (the training set of the model in production):
  * Kolmogorov-Smirnov test: p-value < P_THRESHOLD  ->  the feature has drifted
    (same test and threshold as Evidently for small numerical datasets);
  * PSI (Population Stability Index), an easy-to-read magnitude:
        < 0.1 stable   |   0.1 - 0.25 moderate change   |   > 0.25 significant change.
The dataset has drifted when the share of drifted features >= SHARE_THRESHOLD.
The predicted classes are compared with the classes of the training set
(chi-square goodness-of-fit test): this is "prediction drift".
"""
import numpy as np
from scipy.stats import chisquare, ks_2samp

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
CLASSES = ["setosa", "versicolor", "virginica"]
EPSILON = 1e-4


def psi(reference, current, bins=10):
    """Population Stability Index with bins built on the reference quantiles."""
    reference, current = np.asarray(reference, float), np.asarray(current, float)
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    ref_share = np.histogram(reference, edges)[0] / len(reference)
    cur_share = np.histogram(current, edges)[0] / len(current)
    ref_share, cur_share = np.clip(ref_share, EPSILON, None), np.clip(cur_share, EPSILON, None)
    return float(np.sum((cur_share - ref_share) * np.log(cur_share / ref_share)))


def share_psi(reference_shares, current_shares):
    ref = np.clip(np.asarray(reference_shares, float), EPSILON, None)
    cur = np.clip(np.asarray(current_shares, float), EPSILON, None)
    return float(np.sum((cur - ref) * np.log(cur / ref)))


def feature_drift(reference, current, p_threshold=0.05):
    test = ks_2samp(reference, current)
    p_value = float(test.pvalue)
    return {
        "ks_statistic": float(test.statistic),
        "p_value": p_value,
        "psi": psi(reference, current),
        "drifted": p_value < p_threshold,
        "reference_mean": float(np.mean(reference)),
        "current_mean": float(np.mean(current)),
    }


def prediction_drift(reference_labels, current_labels, p_threshold=0.05):
    ref_counts = np.array([list(reference_labels).count(c) for c in CLASSES], float)
    cur_counts = np.array([list(current_labels).count(c) for c in CLASSES], float)
    ref_share, cur_share = ref_counts / ref_counts.sum(), cur_counts / cur_counts.sum()
    expected = np.clip(ref_share, EPSILON, None) * cur_counts.sum()
    expected *= cur_counts.sum() / expected.sum()            # same total as observed
    p_value = float(chisquare(cur_counts, expected).pvalue)
    return {
        "p_value": p_value,
        "psi": share_psi(ref_share, cur_share),
        "drifted": p_value < p_threshold,
        "current_share": dict(zip(CLASSES, map(float, cur_share))),
        "reference_share": dict(zip(CLASSES, map(float, ref_share))),
    }


def compute_drift(reference, current, p_threshold=0.05, share_threshold=0.5):
    """reference: {"features": {name: [...]}, "labels": [...]}
    current:   {"features": {name: [...]}, "predictions": [...], "confidences": [...]}"""
    features = {name: feature_drift(reference["features"][name], current["features"][name], p_threshold)
                for name in FEATURES}
    drifted = sum(result["drifted"] for result in features.values())
    share = drifted / len(FEATURES)
    return {
        "window_size": len(current["predictions"]),
        "features": features,
        "drifted_features": drifted,
        "drift_share": share,
        "dataset_drift": share >= share_threshold,
        "prediction": prediction_drift(reference["labels"], current["predictions"], p_threshold),
        "mean_confidence": float(np.mean(current["confidences"])),
    }
```

`app/drift-monitor/app/main.py` :

```python
"""Drift monitor: compares the recent production inputs with the training data of the
model in production, and publishes the result for Prometheus.

Every DRIFT_INTERVAL_SECONDS:
  1. ask the MLflow registry which version is "champion" and, if it changed, download
     the training data stored with its run (artifact reference/train.csv);
  2. read the last DRIFT_WINDOW_SIZE predictions from the application database;
  3. compute the drift (app/drift.py) and update the gauges.

Endpoints:  /health  /metrics  /drift (JSON)  /reference.csv  /current.csv
"""
import csv
import io
import os
import threading
import time
from contextlib import asynccontextmanager

import mlflow
from fastapi import FastAPI, Response
from mlflow import MlflowClient
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from sqlalchemy import create_engine, text

from app.drift import CLASSES, FEATURES, compute_drift

MODEL_NAME = os.getenv("MODEL_NAME", "iris-classifier")
MODEL_ALIAS = os.getenv("MODEL_ALIAS", "champion")
WINDOW_SIZE = int(os.getenv("DRIFT_WINDOW_SIZE", "100"))
MIN_SAMPLES = int(os.getenv("DRIFT_MIN_SAMPLES", "30"))
INTERVAL = float(os.getenv("DRIFT_INTERVAL_SECONDS", "30"))
P_THRESHOLD = float(os.getenv("DRIFT_P_VALUE_THRESHOLD", "0.05"))
SHARE_THRESHOLD = float(os.getenv("DRIFT_SHARE_THRESHOLD", "0.5"))

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)

# --- Prometheus metrics ---
FEATURE_P_VALUE = Gauge("iris_drift_feature_p_value", "Kolmogorov-Smirnov p-value (drift if < threshold)", ["feature"])
FEATURE_PSI = Gauge("iris_drift_feature_psi", "Population Stability Index of the feature", ["feature"])
FEATURE_DRIFTED = Gauge("iris_drift_feature_drifted", "1 if the feature has drifted, else 0", ["feature"])
FEATURE_MEAN = Gauge("iris_drift_feature_mean", "Mean of the feature", ["feature", "dataset"])
DRIFT_SHARE = Gauge("iris_drift_share", "Share of drifted features (0 to 1)")
DRIFT_DETECTED = Gauge("iris_drift_detected", "1 if the dataset has drifted (share >= threshold), else 0")
PREDICTION_P_VALUE = Gauge("iris_prediction_drift_p_value", "Chi-square p-value of the predicted classes")
CLASS_SHARE = Gauge("iris_prediction_class_share", "Share of each class", ["prediction", "dataset"])
MEAN_CONFIDENCE = Gauge("iris_drift_mean_confidence", "Mean confidence of the predictions in the window")
WINDOW = Gauge("iris_drift_window_size", "Number of predictions in the analysed window")
LAST_RUN = Gauge("iris_drift_last_run_timestamp_seconds", "Unix time of the last successful computation")
REFERENCE_INFO = Gauge("iris_drift_reference_info", "Model version whose training data is the reference",
                       ["model_version"])
RUNS = Counter("iris_drift_runs_total", "Drift computations", ["result"])

state = {"reference": None, "reference_version": None, "rows": [], "result": None, "error": None}
lock = threading.Lock()


def load_reference():
    """Download the training data of the current champion (only when the champion changes)."""
    version = MlflowClient().get_model_version_by_alias(MODEL_NAME, MODEL_ALIAS)
    if state["reference_version"] == version.version:
        return
    path = mlflow.artifacts.download_artifacts(run_id=version.run_id, artifact_path="reference/train.csv")
    with open(path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    reference = {"features": {name: [float(row[name]) for row in rows] for name in FEATURES},
                 "labels": [row["label"] for row in rows]}
    with lock:
        state["reference"], state["reference_version"] = reference, version.version
    REFERENCE_INFO.clear()
    REFERENCE_INFO.labels(str(version.version)).set(1)
    for name in FEATURES:
        values = reference["features"][name]
        FEATURE_MEAN.labels(name, "reference").set(sum(values) / len(values))
    print(f"[drift] reference = training data of {MODEL_NAME} version {version.version} ({len(rows)} rows)",
          flush=True)


def load_window():
    query = text("SELECT sepal_length, sepal_width, petal_length, petal_width, prediction, confidence "
                 "FROM predictions ORDER BY id DESC LIMIT :n")
    with engine.connect() as connection:
        return [dict(row._mapping) for row in connection.execute(query, {"n": WINDOW_SIZE})]


def run_once():
    load_reference()
    rows = load_window()
    WINDOW.set(len(rows))
    if len(rows) < MIN_SAMPLES:
        RUNS.labels("insufficient_data").inc()
        return
    current = {"features": {name: [row[name] for row in rows] for name in FEATURES},
               "predictions": [row["prediction"] for row in rows],
               "confidences": [row["confidence"] for row in rows]}
    result = compute_drift(state["reference"], current, P_THRESHOLD, SHARE_THRESHOLD)

    for name, values in result["features"].items():
        FEATURE_P_VALUE.labels(name).set(values["p_value"])
        FEATURE_PSI.labels(name).set(values["psi"])
        FEATURE_DRIFTED.labels(name).set(int(values["drifted"]))
        FEATURE_MEAN.labels(name, "current").set(values["current_mean"])
    DRIFT_SHARE.set(result["drift_share"])
    DRIFT_DETECTED.set(int(result["dataset_drift"]))
    PREDICTION_P_VALUE.set(result["prediction"]["p_value"])
    for name in CLASSES:
        CLASS_SHARE.labels(name, "current").set(result["prediction"]["current_share"][name])
        CLASS_SHARE.labels(name, "reference").set(result["prediction"]["reference_share"][name])
    MEAN_CONFIDENCE.set(result["mean_confidence"])
    LAST_RUN.set_to_current_time()
    RUNS.labels("ok").inc()
    with lock:
        state["rows"], state["result"], state["error"] = rows, result, None


def loop():
    while True:
        try:
            run_once()
        except Exception as exc:  # MLflow or database not reachable, no champion yet...
            RUNS.labels("error").inc()
            with lock:
                state["error"] = f"{type(exc).__name__}: {exc}"
            print(f"[drift] error: {state['error']}", flush=True)
        time.sleep(INTERVAL)


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=loop, daemon=True, name="drift-loop").start()
    yield


app = FastAPI(title="Iris drift monitor", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "reference_model_version": state["reference_version"],
            "window_size_target": WINDOW_SIZE, "last_error": state["error"]}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/drift")
def drift():
    with lock:
        if state["result"] is None:
            return {"status": "waiting", "detail": f"at least {MIN_SAMPLES} predictions are needed",
                    "last_error": state["error"]}
        return {"status": "ok", "reference_model_version": state["reference_version"], **state["result"]}


def to_csv(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return Response(buffer.getvalue(), media_type="text/csv")


@app.get("/reference.csv")
def reference_csv():
    """The reference used by the monitor (training data of the champion)."""
    with lock:
        reference = state["reference"]
    if reference is None:
        return Response("reference not loaded yet\n", status_code=503, media_type="text/plain")
    columns = [reference["features"][name] for name in FEATURES] + [reference["labels"]]
    return to_csv(FEATURES + ["prediction"], zip(*columns))


@app.get("/current.csv")
def current_csv():
    """The window of production inputs analysed by the monitor."""
    with lock:
        rows = state["rows"]
    return to_csv(FEATURES + ["prediction", "confidence"],
                  ([row[name] for name in FEATURES + ["prediction", "confidence"]] for row in rows))
```

`app/drift-monitor/app/__init__.py` : fichier vide.

`app/drift-monitor/requirements.txt` :

```text
# Light dependencies: the MLflow CLIENT (to read the registry and download the reference),
# SQLAlchemy + psycopg2 (application database), NumPy + SciPy (statistics), Prometheus client.
mlflow-skinny==3.18.2
SQLAlchemy>=2.0,<3
psycopg2-binary==2.9.13
numpy==2.5.5
scipy==1.18.1
prometheus-client==0.27.0
fastapi>=0.115,<1.0
uvicorn>=0.30,<1.0
```

`app/drift-monitor/Dockerfile` :

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MLFLOW_DISABLE_TELEMETRY=true

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`app/drift-monitor/.dockerignore` : copie de celui de `app/model-service`.

`app/drift-monitor/tests/test_drift.py` :

```python
"""Unit tests of the drift statistics.  Run from app/drift-monitor:  python -m pytest -q"""
import numpy as np
import pytest

from app.drift import CLASSES, FEATURES, compute_drift, psi

rng = np.random.default_rng(0)


def dataset(n, shift=0.0, classes=(1 / 3, 1 / 3, 1 / 3)):
    means = {"sepal_length": 5.8, "sepal_width": 3.0, "petal_length": 3.8, "petal_width": 1.2}
    features = {name: (rng.normal(mean, 0.4, n) + (shift if name.startswith("petal") else 0)).round(1).tolist()
                for name, mean in means.items()}
    labels = rng.choice(CLASSES, size=n, p=classes).tolist()
    return features, labels


def make(n=100, shift=0.0, classes=(1 / 3, 1 / 3, 1 / 3)):
    features, labels = dataset(n, shift, classes)
    return {"features": features, "predictions": labels, "confidences": [0.9] * n}


REFERENCE_FEATURES, REFERENCE_LABELS = dataset(120)
REFERENCE = {"features": REFERENCE_FEATURES, "labels": REFERENCE_LABELS}


def test_psi_is_zero_for_identical_data():
    values = rng.normal(0, 1, 500)
    assert psi(values, values) == pytest.approx(0.0, abs=1e-9)


def test_psi_grows_with_the_shift():
    values = rng.normal(0, 1, 500)
    assert psi(values, values + 0.5) < psi(values, values + 2.0)


def test_same_distribution_is_not_drift():
    result = compute_drift(REFERENCE, make())
    assert result["dataset_drift"] is False
    assert set(result["features"]) == set(FEATURES)


def test_shifted_petals_are_detected():
    result = compute_drift(REFERENCE, make(shift=1.5))
    assert result["features"]["petal_length"]["drifted"]
    assert result["features"]["petal_width"]["drifted"]
    assert not result["features"]["sepal_width"]["drifted"]
    assert result["drift_share"] == 0.5 and result["dataset_drift"] is True


def test_prediction_drift_on_class_proportions():
    result = compute_drift(REFERENCE, make(classes=(0.05, 0.15, 0.80)))
    assert result["prediction"]["drifted"]
    assert result["prediction"]["current_share"]["virginica"] > 0.6


def test_mean_confidence_and_window_size():
    result = compute_drift(REFERENCE, make(n=40))
    assert result["window_size"] == 40
    assert result["mean_confidence"] == pytest.approx(0.9)
```

`k8s/50-drift-monitor.yaml` :

```yaml
# Drift monitor: compares the recent production inputs (application database) with the
# training data of the champion (MLflow), and publishes the result for Prometheus.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: drift-monitor
  labels:
    app: drift-monitor
spec:
  replicas: 1                      # one computation loop is enough
  selector:
    matchLabels:
      app: drift-monitor
  template:
    metadata:
      labels:
        app: drift-monitor
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/path: /metrics
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: drift-monitor
          image: iris-drift-monitor:local
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8000
          envFrom:
            - configMapRef:
                name: model-config         # MLFLOW_TRACKING_URI, MODEL_NAME, MODEL_ALIAS
            - configMapRef:
                name: drift-config         # window, interval, thresholds
          env:
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: POSTGRES_USER
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: POSTGRES_PASSWORD
            - name: POSTGRES_DB
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: POSTGRES_DB
            - name: DATABASE_URL
              value: postgresql+psycopg2://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@db:5432/$(POSTGRES_DB)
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
            timeoutSeconds: 3
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
---
# NodePort 30800: /drift (JSON), /reference.csv and /current.csv from your PC (Evidently report).
apiVersion: v1
kind: Service
metadata:
  name: drift-monitor
  labels:
    app: drift-monitor
spec:
  type: NodePort
  selector:
    app: drift-monitor
  ports:
    - name: http
      port: 8000
      targetPort: http
      nodePort: 30800
```

Les scripts `build-images` et `deploy` ajoutent simplement le nouveau composant : la ligne `iris-drift-monitor:local` dans `build-images.ps1` / `.sh`, et `deployment/drift-monitor` dans la liste attendue par `deploy.ps1` / `.sh`. `status.ps1` / `.sh` affichent aussi le namespace `monitoring`.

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
    Invoke-Step "iris-drift-monitor:local" { docker build -t iris-drift-monitor:local app/drift-monitor }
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
echo "==> iris-drift-monitor:local";  docker build -t iris-drift-monitor:local app/drift-monitor
echo "==> mlops-mlflow:3.18.2 (MLflow server)"
docker build -t mlops-mlflow:3.18.2 mlflow

docker images --filter "reference=iris-*"
docker images --filter "reference=mlops-mlflow"
echo "Images ready. With kind instead of minikube: kind load docker-image <image>."
```

**🪟 Sur Windows** — `scripts/deploy.ps1` :

```powershell
<#
.SYNOPSIS
  Deploy (or update) the whole application in the "iris" namespace and wait until it is ready.
.EXAMPLE
  .\scripts\deploy.ps1
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    $context = kubectl config current-context
    Write-Host "Kubernetes context: $context"
    if ($context -ne "docker-desktop") {
        Write-Warning "The context is not 'docker-desktop'. Check that this is the cluster you want."
    }

    if (-not (Test-Path "k8s/secret.env")) {
        Copy-Item "k8s/secret.env.example" "k8s/secret.env"
        Write-Warning "k8s/secret.env created from secret.env.example: change the password."
    }

    Invoke-Step "Namespace iris" { kubectl apply -f k8s/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s)" { kubectl apply -k k8s }

    foreach ($resource in "statefulset/db", "deployment/model-service", "deployment/backend", "deployment/frontend", "deployment/drift-monitor") {
        Invoke-Step "Waiting for $resource" { kubectl -n iris rollout status $resource --timeout=180s }
    }

    kubectl -n iris get pods -o wide
    Write-Host "Application ready: http://localhost:30080" -ForegroundColor Green
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/deploy.sh` :

```bash
#!/usr/bin/env bash
# Deploy (or update) the whole application and wait until it is ready.   Usage: ./scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

context="$(kubectl config current-context)"
echo "Kubernetes context: $context"
case "$context" in
  docker-desktop|minikube) ;;
  *) echo "WARNING: the context is neither 'docker-desktop' nor 'minikube'. Check that this is the cluster you want." ;;
esac

if [ ! -f k8s/secret.env ]; then
  cp k8s/secret.env.example k8s/secret.env
  echo "WARNING: k8s/secret.env created from secret.env.example: change the password."
fi

echo "==> Namespace iris";  kubectl apply -f k8s/00-namespace.yaml
echo "==> Manifests";       kubectl apply -k k8s
for resource in statefulset/db deployment/model-service deployment/backend deployment/frontend deployment/drift-monitor; do
  echo "==> Waiting for $resource"
  kubectl -n iris rollout status "$resource" --timeout=180s
done

kubectl -n iris get pods -o wide
if [ "$context" = "minikube" ]; then
  url="http://$(minikube ip):30080"
else
  url="http://localhost:30080"
fi
echo "Application ready: $url"
echo "For the tests:  export BASE_URL=$url"
```

**🪟 Sur Windows** — `scripts/status.ps1` :

```powershell
<#
.SYNOPSIS
  Show the state of MLflow, of the monitoring stack and of the application (pods, images, volumes, recent events).
#>
Write-Host "--- MLflow (namespace mlflow) ---" -ForegroundColor Cyan
kubectl -n mlflow get pods,svc,pvc
Write-Host "--- Monitoring (namespace monitoring) ---" -ForegroundColor Cyan
kubectl -n monitoring get pods,svc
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
# Show the state of MLflow, of the monitoring stack and of the application (pods, images, volumes, recent events).
echo "--- MLflow (namespace mlflow) ---"
kubectl -n mlflow get pods,svc,pvc
echo "--- Monitoring (namespace monitoring) ---"
kubectl -n monitoring get pods,svc
echo "--- Application (namespace iris) ---"
kubectl -n iris get deployments,statefulsets -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get deployments -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.spec.template.spec.containers[0].image}{"\n"}{end}'
kubectl -n iris get services,pvc
echo "--- Last 10 events ---"
kubectl -n iris get events --sort-by=.lastTimestamp | tail -n 10
```

Tests, construction et déploiement :

**🪟 Sur Windows (PowerShell) :**

```powershell
pip install numpy==2.5.5 scipy==1.18.1
cd app\drift-monitor; python -m pytest -q; cd ..\..
.\scripts\build-images.ps1
.\scripts\deploy.ps1
kubectl -n iris logs deploy/drift-monitor --tail 5
Invoke-RestMethod http://localhost:30800/health
Invoke-RestMethod http://localhost:30800/drift
(Invoke-WebRequest -UseBasicParsing http://localhost:30800/reference.csv).Content -split "`n" | Select-Object -First 3
```

**🐧 Sur Ubuntu (bash) :**

```bash
pip install numpy==2.5.5 scipy==1.18.1
(cd app/drift-monitor && python -m pytest -q)
eval $(minikube docker-env)
./scripts/build-images.sh
./scripts/deploy.sh
kubectl -n iris logs deploy/drift-monitor --tail 5
export DRIFT_URL="http://$(minikube ip):30800"
curl -s "$DRIFT_URL/health"; echo
curl -s "$DRIFT_URL/drift"; echo
curl -s "$DRIFT_URL/reference.csv" | head -3
```

### Résultats attendus

- Tests : `6 passed` (PSI nul pour des données identiques, PSI croissant avec le décalage, pas de dérive pour une même distribution, pétales décalés détectés, dérive des classes, taille de fenêtre).
- `deployment "drift-monitor" successfully rolled out`.
- Journaux : `[drift] reference = training data of iris-classifier version 1 (120 rows)`.
- `/health` : `"reference_model_version": "1"`, `"last_error": null`.
- `/drift` : `"status": "waiting"` (moins de 30 prédictions en base : seulement celles du smoke test).
- `/reference.csv` : l'en-tête `sepal_length,sepal_width,petal_length,petal_width,prediction` puis des fleurs.
- Prometheus, **Target health** : le job `iris` compte **5 cibles UP** (+ `drift-monitor`).

### Pourquoi est-ce important ?

Les métriques de service ne voient pas la qualité des données : un modèle peut répondre vite et sans erreur avec des entrées absurdes. Le moniteur transforme une question statistique (« les données ont-elles changé ? ») en une métrique ordinaire, que Prometheus peut afficher et sur laquelle il peut alerter comme sur une latence.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Journaux : `error: … RESOURCE_DOES_NOT_EXIST` | Pas de champion | Tâche 1 : `train.py` puis `promote.py` |
| Journaux : `error: … reference/train.csv` | Le champion a été entraîné avec l'ancien `train.py` | Réentraînez avec le `train.py` de la Tâche 1, puis `promote.py` |
| Journaux : `error: … relation "predictions" does not exist` | Backend jamais démarré sur cette base | Attendez que le backend soit prêt (il crée la table) |
| Journaux : `403 … Invalid Host header` | Variable `MLFLOW_SERVER_ALLOWED_HOSTS` du serveur MLflow | Voir l'Atelier 07, Tâche 2 |
| `deploy` : `timed out` sur `drift-monitor` | Image absente | 🐧 `eval $(minikube docker-env)` puis `./scripts/build-images.sh` |
| Tests : `ModuleNotFoundError: No module named 'app'` | Lancés depuis un autre dossier | `cd app/drift-monitor` |

---

## Tâche 5. Observer le fonctionnement normal

### Objectif

Envoyer un trafic « normal » à l'application et apprendre à lire le tableau de bord et les métriques de dérive quand tout va bien.

### Explication du concept

`tests/traffic.py` envoie des fleurs tirées du jeu Iris (`tests/iris.csv`, les 150 fleurs d'origine), avec un petit bruit de mesure : c'est la **même population** que les données d'entraînement. En mode `drift` (Tâche 6), il décale les pétales.

Le tableau de bord contient trois rangées :

| Rangée | Panneaux | Requête PromQL principale |
|---|---|---|
| **Service** | Prédictions/s, taux d'erreur 5xx, latence p95, version servie, dérive détectée, part des variables en dérive ; courbes par statut HTTP et de latence | `sum(rate(iris_http_requests_total{endpoint="/api/predict"}[1m]))`, `histogram_quantile(0.95, …)` |
| **Modèle et prédictions** | Prédictions par classe (empilées), part de chaque classe (fenêtre contre entraînement), confiance moyenne | `sum by (prediction) (rate(iris_predictions_total[1m]))`, `iris_prediction_class_share` |
| **Dérive des données** | p-value KS par variable (échelle logarithmique, ligne rouge à 0,05), PSI par variable, moyennes (fenêtre contre référence) | `iris_drift_feature_p_value`, `iris_drift_feature_psi`, `iris_drift_feature_mean` |

`rate(compteur[1m])` calcule la vitesse moyenne d'augmentation d'un compteur sur la dernière minute, en tenant compte des remises à zéro (redémarrages de pods).

### Instructions pas à pas

1. Créer `tests/traffic.py` et `tests/iris.csv`.
2. Envoyer 300 requêtes normales (environ une minute) et observer Grafana pendant l'envoi.
3. Consulter `/drift`.
4. Vérifier qu'aucune alerte de dérive n'est active.

### Commandes

`tests/traffic.py` :

```python
"""Send prediction requests to the application, with or without DATA DRIFT.

Usage:
    python tests/traffic.py --mode normal --count 300
    python tests/traffic.py --mode drift --count 300
    python tests/traffic.py --mode drift --strength 0.5 --count 300     # milder drift

Modes:
    normal : flowers drawn from the Iris dataset (tests/iris.csv): same population as the training set
    drift  : "new supplier" scenario: petals longer (+1.2 cm) and wider (+0.5 cm), times --strength
The target is BASE_URL (default http://localhost:30080), like smoke_test.py.
Standard library only.
"""
import argparse
import csv
import json
import os
import random
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
SHIFT = {"petal_length": 1.2, "petal_width": 0.5}


def load_flowers():
    with open(Path(__file__).with_name("iris.csv"), encoding="utf-8") as handle:
        return [{name: float(row[name]) for name in FEATURES} for row in csv.DictReader(handle)]


def make_flower(rng, flowers, mode="normal", strength=1.0):
    """One measurement: a real flower + tiny measurement noise (+ a shift in drift mode)."""
    base = rng.choice(flowers)
    flower = {name: base[name] + rng.gauss(0, 0.05) for name in FEATURES}
    if mode == "drift":
        for name, delta in SHIFT.items():
            flower[name] += delta * strength
    return {name: round(max(0.1, value), 1) for name, value in flower.items()}


def send(url, flower):
    request = urllib.request.Request(url, data=json.dumps(flower).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read()).get("prediction")
    except urllib.error.HTTPError as error:
        return error.code, None
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return 0, None


def main():
    parser = argparse.ArgumentParser(description="Prediction traffic generator")
    parser.add_argument("--mode", choices=["normal", "drift"], default="normal")
    parser.add_argument("--strength", type=float, default=1.0, help="drift strength (0 = none, 1 = full)")
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--rate", type=float, default=5.0, help="requests per second")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    url = os.getenv("BASE_URL", "http://localhost:30080").rstrip("/") + "/api/predict"
    rng, flowers = random.Random(args.seed), load_flowers()
    predictions, statuses = Counter(), Counter()
    print(f"{args.count} requests, mode={args.mode}, strength={args.strength}, {args.rate}/s -> {url}")
    for index in range(1, args.count + 1):
        status, label = send(url, make_flower(rng, flowers, args.mode, args.strength))
        statuses[status] += 1
        if label:
            predictions[label] += 1
        if index % 50 == 0 or index == args.count:
            print(f"  {index:4d} sent | HTTP {dict(statuses)} | predictions {dict(predictions)}", flush=True)
        time.sleep(1 / args.rate)


if __name__ == "__main__":
    main()
```

`tests/iris.csv` : copiez-le depuis le ZIP compagnon (en-tête `sepal_length,sepal_width,petal_length,petal_width,species` et 150 lignes).

**🪟 Sur Windows (PowerShell) :**

```powershell
Start-Process http://localhost:30300
python tests/traffic.py --mode normal --count 300
Start-Sleep -Seconds 40
$d = Invoke-RestMethod http://localhost:30800/drift
$d | Select-Object status, window_size, drifted_features, drift_share, dataset_drift, mean_confidence
$d.features.PSObject.Properties | ForEach-Object { "{0,-13} p={1:N3} psi={2:N2}" -f $_.Name, $_.Value.p_value, $_.Value.psi }
```

**🐧 Sur Ubuntu (bash) :**

```bash
xdg-open "http://$(minikube ip):30300"
python tests/traffic.py --mode normal --count 300
sleep 40
curl -s "$DRIFT_URL/drift" | python -c "
import json, sys
d = json.load(sys.stdin)
print({k: d[k] for k in ('status', 'window_size', 'drifted_features', 'drift_share', 'dataset_drift', 'mean_confidence')})
for name, f in d['features'].items():
    print(f\"{name:13s} p={f['p_value']:.3f} psi={f['psi']:.2f}\")"
```

### Résultats attendus

- `traffic.py` : `300 sent | HTTP {201: 300} | predictions {...}` avec environ un tiers de chaque espèce.
- Grafana : environ 5 prédictions/s, taux d'erreur `0 %`, latence p95 de quelques dizaines de millisecondes, version `v1 LogisticRegression`, **Dérive détectée : NON**, **Variables en dérive : 0 %**. Les trois classes ont des parts proches d'un tiers, dans la fenêtre comme dans la référence.
- `/drift` : `status ok`, `window_size 100`, `drifted_features 0`, `dataset_drift False`, toutes les p-values **au-dessus de 0,05** (souvent supérieures à 0,5), confiance moyenne d'environ **0,89**.
- Les PSI sont faibles mais pas nuls (souvent entre 0,02 et 0,2) : sur 100 valeurs arrondies au dixième, le PSI est bruité. C'est pourquoi la décision repose sur le test KS.
- Prometheus, **Alerts** : `IrisDriftMonitorNoResult` repasse à **inactive** ; aucune alerte de dérive.

### Pourquoi est-ce important ?

Une alerte n'a de sens que si l'on connaît le **comportement normal**. Observer d'abord une période calme permet de juger les seuils (les p-values normales restent loin de 0,05) et d'éviter les fausses alertes, qui finissent toujours par être ignorées.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `HTTP {0: …}` dans `traffic.py` | Application injoignable | 🪟 `http://localhost:30080` · 🐧 `export BASE_URL="http://$(minikube ip):30080"` |
| `FileNotFoundError: … iris.csv` | Fichier absent | Copiez `tests/iris.csv` depuis le ZIP |
| `/drift` reste `waiting` | Moins de 30 prédictions, ou calcul pas encore relancé | Attendez 30 s ; vérifiez `window_size` dans `/drift` et les journaux du moniteur |
| Panneaux Grafana `No data` | Plage de temps ou rafraîchissement | Plage `Last 30 minutes`, rafraîchissement `10s` ; vérifiez **Target health** |
| Une variable passe sous 0,05 en trafic normal | Hasard (environ une fois sur vingt par variable) | Normal ; il faut **deux** variables pour déclarer une dérive du jeu de données |

---

## Tâche 6. Simuler une dérive des données et l'analyser

### Objectif

Envoyer des données décalées, observer la dérive dans les métriques et les alertes, puis produire un rapport Evidently détaillé.

### Explication du concept

Scénario : un **nouveau fournisseur** livre des fleurs dont les pétales sont plus longs (+1,2 cm) et plus larges (+0,5 cm). Les sépales ne changent pas. Toutes les mesures restent valides : le backend les accepte, le modèle répond `201`.

Ce que vous allez constater :

- **Le service est « vert »** : aucune erreur, latence normale. La surveillance de service seule ne voit rien.
- **Les variables `petal_length` et `petal_width` dérivent** : p-values proches de zéro, PSI supérieurs à 3. Deux variables sur quatre : **dérive du jeu de données**.
- **Les prédictions changent** : les *versicolor* deviennent presque toutes des *virginica* (leurs pétales décalés ressemblent à ceux des *virginica*). Sans les vraies étiquettes, personne ne s'en apercevrait.
- **La confiance moyenne baisse à peine** (d'environ 0,89 à 0,85) : le modèle se trompe **avec assurance**. La confiance n'est pas un détecteur de dérive fiable.

**Evidently** produit un rapport HTML interactif : pour chaque variable, les deux distributions superposées, le test utilisé et sa p-value. Il s'installe dans un **environnement séparé**, car il a ses propres dépendances (dont scikit-learn et plotly), et parce que **Evidently 0.7.23 ne fonctionne pas avec pandas 3** : pandas est fixé à 2.3.3.

### Instructions pas à pas

1. Gardez Grafana ouvert sur le tableau de bord.
2. Envoyer 300 requêtes en mode `drift`.
3. Observer Grafana, `/drift`, puis les alertes Prometheus (**pending** puis **firing**).
4. Créer `monitoring/requirements.txt` et `monitoring/drift_report.py`, un environnement `.venv-report`, et produire le rapport.
5. **Facultatif :** relancer une dérive plus faible (`--strength 0.25`) après la Tâche 8, et comparer.

### Commandes

`monitoring/requirements.txt` :

```text
# Environment of the drift REPORT (on your PC, separate from the training environment).
# pandas is pinned below 3: Evidently 0.7.23 fails to import with pandas 3.x.
evidently==0.7.23
pandas==2.3.3
```

`monitoring/drift_report.py` :

```python
"""Detailed drift report (HTML) with Evidently, from the data used by the drift monitor.

The monitor running in the cluster publishes two CSV files:
    /reference.csv  training data of the model in production
    /current.csv    last predictions received by the application
This script downloads them and builds an Evidently "Data Drift" report.

Usage:
    python monitoring/drift_report.py                        # DRIFT_URL, default http://localhost:30800
    python monitoring/drift_report.py --output report.html
"""
import argparse
import io
import os
import urllib.request

import pandas as pd
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def download(url):
    with urllib.request.urlopen(url, timeout=15) as response:
        return pd.read_csv(io.StringIO(response.read().decode("utf-8")))


def main():
    parser = argparse.ArgumentParser(description="Evidently data drift report")
    parser.add_argument("--url", default=os.getenv("DRIFT_URL", "http://localhost:30800"))
    parser.add_argument("--output", default="drift_report.html")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    reference = download(f"{base}/reference.csv")
    current = download(f"{base}/current.csv")[FEATURES + ["prediction"]]
    print(f"Reference: {len(reference)} rows | current window: {len(current)} rows")

    definition = DataDefinition(numerical_columns=FEATURES, categorical_columns=["prediction"])
    report = Report([DataDriftPreset()])
    snapshot = report.run(Dataset.from_pandas(current, data_definition=definition),
                          Dataset.from_pandas(reference, data_definition=definition))
    snapshot.save_html(args.output)

    for metric in snapshot.dict()["metrics"]:
        print(f"  {metric['metric_name']}: {metric['value']}")
    print(f"Report written to {os.path.abspath(args.output)}")


if __name__ == "__main__":
    main()
```

Dérive et observation :

**🪟 Sur Windows (PowerShell) :**

```powershell
python tests/traffic.py --mode drift --count 300
Start-Sleep -Seconds 40
$d = Invoke-RestMethod http://localhost:30800/drift
$d | Select-Object window_size, drifted_features, drift_share, dataset_drift, mean_confidence
$d.features.PSObject.Properties | ForEach-Object { "{0,-13} p={1:E1} psi={2:N2} moyenne {3:N2} -> {4:N2}" -f $_.Name, $_.Value.p_value, $_.Value.psi, $_.Value.reference_mean, $_.Value.current_mean }
$d.prediction.current_share
Start-Process http://localhost:30900/alerts
```

**🐧 Sur Ubuntu (bash) :**

```bash
python tests/traffic.py --mode drift --count 300
sleep 40
curl -s "$DRIFT_URL/drift" | python -c "
import json, sys
d = json.load(sys.stdin)
print({k: d[k] for k in ('window_size', 'drifted_features', 'drift_share', 'dataset_drift', 'mean_confidence')})
for name, f in d['features'].items():
    print(f\"{name:13s} p={f['p_value']:.1e} psi={f['psi']:.2f} moyenne {f['reference_mean']:.2f} -> {f['current_mean']:.2f}\")
print(d['prediction']['current_share'])"
xdg-open "http://$(minikube ip):30900/alerts"
```

Rapport Evidently (dans un **nouveau** terminal, à la racine du projet) :

**🪟 Sur Windows (PowerShell) :**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
py -3.12 -m venv .venv-report
.\.venv-report\Scripts\Activate.ps1
pip install -r monitoring/requirements.txt
python monitoring/drift_report.py --url http://localhost:30800 --output drift_report.html
Start-Process drift_report.html
deactivate
```

**🐧 Sur Ubuntu (bash) :**

```bash
python3 -m venv .venv-report
source .venv-report/bin/activate
pip install -r monitoring/requirements.txt
python monitoring/drift_report.py --url "http://$(minikube ip):30800" --output drift_report.html
xdg-open drift_report.html
deactivate
```

### Résultats attendus

- `traffic.py` : `HTTP {201: 300}` ; les prédictions ne contiennent presque plus de `versicolor`.
- `/drift` : `drifted_features 2`, `drift_share 0.5`, `dataset_drift True` ; `petal_length` et `petal_width` avec des p-values de l'ordre de `1e-05` (ou plus petites) et des PSI supérieurs à 3 ; moyenne de `petal_length` d'environ 3,8 cm (référence) → 4,6 à 5,0 cm (la valeur exacte dépend des fleurs tirées au hasard) ; `sepal_length` et `sepal_width` toujours au-dessus de 0,05 ; parts prédites d'environ `setosa 0.4`, `versicolor 0.05`, `virginica 0.55` ; confiance moyenne d'environ **0,84 à 0,87**, contre 0,89 en période normale.
- Grafana : **Dérive détectée : OUI** (rouge), **Variables en dérive : 50 %**, les courbes de p-value des pétales plongent sous la ligne rouge, les barres PSI des pétales deviennent rouges, la bande *versicolor* disparaît presque des prédictions empilées. Le taux d'erreur reste à **0 %** et la latence ne bouge pas.
- Prometheus, **Alerts** : `IrisFeatureDrift` (deux instances : `petal_length` et `petal_width`) et `IrisDataDrift` passent de **pending** à **firing** (après 1 à 2 minutes).
- Rapport Evidently : `Reference: 120 rows | current window: 100 rows`, `DriftedColumnsCount … {'count': 3.0, 'share': 0.6}` (Evidently compte aussi la colonne `prediction`), et des p-values **identiques** à celles de `/drift` pour les quatre variables (même test KS). Le fichier HTML (environ 4 Mo) montre les distributions superposées.

### Pourquoi est-ce important ?

C'est le cœur de l'atelier : **une panne silencieuse détectée**. Sans surveillance des données, cette situation durerait jusqu'à ce qu'un client se plaigne. La combinaison d'une alerte automatique (Prometheus) et d'un rapport d'analyse (Evidently) permet de **détecter** puis de **comprendre**.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ImportError: cannot import name 'infer_dtype_from_object' from 'pandas…'` | pandas 3 installé avec Evidently | `pip install pandas==2.3.3` dans `.venv-report` |
| `drift_report.py` : `Connection refused` | Moniteur injoignable | 🪟 `http://localhost:30800` · 🐧 `http://$(minikube ip):30800` |
| Les alertes restent **pending** | Durée `for` pas encore écoulée | Attendez 1 à 2 minutes ; la page se rafraîchit seule |
| La dérive n'apparaît pas dans `/drift` | Fenêtre encore mixte (anciennes données normales) | Attendez la fin de `traffic.py` et 30 s : les 100 dernières lignes sont alors toutes décalées |
| Rapport : avertissements `TextMatch…` à l'import | Messages d'Evidently | Sans conséquence |

---

## Tâche 7. Simuler des pannes de service et surveiller le moniteur

### Objectif

Déclencher les alertes de **service** (taux d'erreur) et l'alerte qui surveille le moniteur de dérive, puis revenir à la normale.

### Explication du concept

Les pannes de service sont visibles et bruyantes : erreurs 5xx, cibles injoignables. Elles se combinent avec la surveillance de dérive :

- quand le service modèle est arrêté, le backend répond `503` ; les prédictions **échouées ne sont pas enregistrées** en base, donc la dérive n'est pas faussée ;
- quand le moniteur de dérive est arrêté, ses métriques **disparaissent** : `IrisDataDrift` ne peut plus se déclencher, et seule l'alerte `IrisDriftMonitorNoResult` (grâce à `absent(...)`) signale le problème.

La fenêtre de dérive contient encore les données décalées de la Tâche 6 : `IrisDataDrift` reste **firing** pendant cette tâche. On l'éteindra à la Tâche 8.

### Instructions pas à pas

- **A.** Arrêter le service modèle (0 copie), envoyer du trafic, observer `IrisHighErrorRate`, rétablir.
- **B.** Arrêter le moniteur de dérive (0 copie), observer la disparition de ses métriques et `IrisDriftMonitorNoResult`, rétablir.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
# A - panne du service modèle
kubectl -n iris scale deployment model-service --replicas=0
python tests/traffic.py --mode normal --count 300 --rate 3
Start-Process http://localhost:30900/alerts
kubectl -n iris scale deployment model-service --replicas=2
kubectl -n iris rollout status deployment/model-service

# B - panne du moniteur de dérive
kubectl -n iris scale deployment drift-monitor --replicas=0
Start-Sleep -Seconds 180
Start-Process http://localhost:30900/alerts
kubectl -n iris scale deployment drift-monitor --replicas=1
kubectl -n iris rollout status deployment/drift-monitor
```

**🐧 Sur Ubuntu (bash) :**

```bash
# A - panne du service modèle
kubectl -n iris scale deployment model-service --replicas=0
python tests/traffic.py --mode normal --count 300 --rate 3
xdg-open "http://$(minikube ip):30900/alerts"
kubectl -n iris scale deployment model-service --replicas=2
kubectl -n iris rollout status deployment/model-service

# B - panne du moniteur de dérive
kubectl -n iris scale deployment drift-monitor --replicas=0
sleep 180
xdg-open "http://$(minikube ip):30900/alerts"
kubectl -n iris scale deployment drift-monitor --replicas=1
kubectl -n iris rollout status deployment/drift-monitor
```

Pendant A, dans Prometheus **Query**, observez aussi :

```text
sum by (status) (rate(iris_http_requests_total{endpoint="/api/predict"}[1m]))
```

### Résultats attendus

- **A.** `traffic.py` affiche `HTTP {503: 300}`. Grafana : la courbe `HTTP 503` remplace `HTTP 201`, le taux d'erreur monte à **100 %** (rouge), le panneau de version servie est vide. `IrisHighErrorRate` passe **pending** puis **firing** (après environ 1 à 2 minutes). Les panneaux de dérive ne changent pas : les requêtes échouées ne sont pas en base. Après le retour à 2 copies, le taux d'erreur redescend et l'alerte se résout en quelques minutes (fenêtre de 2 minutes du `rate`).
- **B.** La cible `drift-monitor` disparaît de **Target health** (pas de pod, donc pas de cible : `IrisTargetDown` ne se déclenche **pas**). `IrisDataDrift` passe à **inactive** alors que la dérive est toujours là : sa métrique a disparu. `IrisDriftMonitorNoResult` passe **pending** puis **firing**. Après le retour à 1 copie et 30 s, le moniteur recalcule : `IrisDataDrift` redevient **firing** et `IrisDriftMonitorNoResult` se résout.

### Pourquoi est-ce important ?

Une alerte silencieuse n'est pas une bonne nouvelle : elle peut signifier que **le système de surveillance lui-même est en panne**. Tester volontairement ses alertes (et l'absence de données) fait partie du travail d'exploitation, au même titre que tester son code.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `IrisHighErrorRate` ne passe jamais **firing** | Trafic trop court | Relancez `traffic.py` avec `--count 600` ; l'alerte demande 1 minute au-dessus de 5 % |
| `traffic.py` : `HTTP {0: …}` pendant A | Le backend lui-même ne répond plus | Vérifiez `kubectl -n iris get pods` : seul `model-service` doit être à 0 |
| `IrisDriftMonitorNoResult` ne se déclenche pas en B | Moins de 2 minutes d'attente | Attendez ; la règle a `for: 2m` |
| Le moniteur redémarré reste `waiting` | Normal pendant les premières secondes | Attendez 30 s (premier calcul) |

---

## Tâche 8. Revenir à la normale, rédiger un runbook et nettoyer

### Objectif

Faire disparaître la dérive, écrire la procédure à suivre quand `IrisDataDrift` se déclenche, versionner le projet et nettoyer.

### Explication du concept

La dérive « disparaît » quand la fenêtre des 100 dernières prédictions redevient normale. Dans la vraie vie, les données décalées continueraient d'arriver : il faudrait **réagir**. Les options, par ordre de prudence :

1. **Vérifier** qu'il ne s'agit pas d'un bug (capteur en millimètres, colonne inversée, conversion d'unités) : la solution est alors de corriger la source, pas le modèle.
2. **Évaluer l'impact** : obtenir des étiquettes réelles sur un échantillon des nouvelles données et mesurer la précision.
3. **Réentraîner** avec des données représentatives des nouvelles fleurs (étiquetées), puis passer par la barrière de qualité de l'Atelier 07 (`Model release`). Réentraîner sur les **anciennes** données ne corrigerait rien.
4. En attendant, **informer** les utilisateurs, ou limiter l'usage du modèle sur ces données.

L'Atelier 09 automatisera cette boucle (entraînement continu déclenché par la dérive).

Un **runbook** décrit ces étapes pour une alerte précise, afin que la personne d'astreinte sache quoi faire, même si elle ne connaît pas le modèle.

### Instructions pas à pas

1. Envoyer 300 requêtes normales et attendre la résolution des alertes de dérive.
2. Rédiger `RUNBOOK.md` à la racine du projet, pour l'alerte `IrisDataDrift`, avec les sections : *Signification*, *Impact*, *Diagnostic* (commandes et panneaux à consulter), *Actions*, *Retour à la normale*.
3. **Facultatif :** publier le projet dans un nouveau dépôt GitHub **privé** `mlops-monitoring-lab` : la CI de l'Atelier 07 testera aussi les métriques et la dérive, et construira 4 images.
4. Nettoyer.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
python tests/traffic.py --mode normal --count 300
Start-Sleep -Seconds 120
(Invoke-RestMethod http://localhost:30800/drift) | Select-Object drifted_features, dataset_drift
Start-Process http://localhost:30900/alerts
code RUNBOOK.md

# Facultatif : publication (dépôt privé vide créé au préalable sur GitHub)
git init -b main
git add .
git status --short
git commit -m "Atelier 08: surveillance, alertes et derive"
git remote add origin https://github.com/<votre-login>/mlops-monitoring-lab.git
git push -u origin main

# Nettoyage
kubectl delete namespace monitoring
.\scripts\teardown.ps1 -Purge
kubectl delete namespace mlflow
deactivate
```

**🐧 Sur Ubuntu (bash) :**

```bash
python tests/traffic.py --mode normal --count 300
sleep 120
curl -s "$DRIFT_URL/drift" | python -c "import json, sys; d = json.load(sys.stdin); print(d['drifted_features'], d['dataset_drift'])"
xdg-open "http://$(minikube ip):30900/alerts"
code RUNBOOK.md

# Facultatif : publication (dépôt privé vide créé au préalable sur GitHub)
git init -b main
git add .
git status --short
git commit -m "Atelier 08: surveillance, alertes et derive"
git remote add origin https://github.com/<votre-login>/mlops-monitoring-lab.git
git push -u origin main

# Nettoyage
kubectl delete namespace monitoring
./scripts/teardown.sh --purge
kubectl delete namespace mlflow
deactivate
minikube stop
```

### Résultats attendus

- `/drift` : `drifted_features 0`, `dataset_drift False` ; Grafana : **Dérive détectée : NON**, les p-values des pétales remontent au-dessus de la ligne rouge.
- Prometheus : `IrisDataDrift` et `IrisFeatureDrift` sont résolues (**inactive**) après 1 à 2 minutes.
- `RUNBOOK.md` contient les cinq sections, avec au moins : le lien vers le tableau de bord Grafana, la commande `drift_report.py`, la vérification des unités, et le lien vers le workflow `Model release`.
- Facultatif : `git status` ne liste ni `secret.env`, ni `grafana.env`, ni `.venv-report/`, ni `drift_report.html` ; la CI est verte avec 4 jobs `Build image`.
- Nettoyage : namespaces `monitoring`, `iris` et `mlflow` supprimés.

### Pourquoi est-ce important ?

Détecter ne suffit pas : une alerte sans procédure réveille quelqu'un qui ne sait pas quoi faire. Le runbook transforme la connaissance de l'équipe en action reproductible, et rappelle qu'**une dérive appelle d'abord un diagnostic**, pas un réentraînement aveugle.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| La dérive ne disparaît pas | Fenêtre encore mixte | Envoyez 300 requêtes normales de plus, attendez 30 s |
| Les alertes restent **firing** | Délai d'évaluation | Attendez 1 à 2 minutes |
| `git push` refusé | Dépôt inexistant ou non vide | Créez un dépôt **vide** et **privé** sur GitHub |
| La CI échoue sur `Build image iris-drift-monitor` | Dossier `app/drift-monitor` incomplet | Vérifiez `Dockerfile`, `requirements.txt`, `app/__init__.py` |

---

## Bilan de l'atelier

### Compétences acquises

- Instrumenter une API avec `prometheus_client` : compteurs, histogrammes, jauge d'information, étiquettes à cardinalité bornée.
- Déployer Prometheus avec la découverte des pods Kubernetes (RBAC minimal, annotations, relabeling) et des règles d'alerte.
- Provisionner Grafana (source de données et tableau de bord versionnés).
- Mesurer la dérive des données (KS, PSI, chi-deux) par rapport aux données d'entraînement du champion, retrouvées dans MLflow.
- Distinguer panne de service, panne silencieuse du modèle, et panne du système de surveillance.
- Produire un rapport Evidently et rédiger un runbook.

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| `GET /metrics` (dans le cluster) | Lire les métriques d'un pod |
| `./scripts/deploy-monitoring.sh` / `.\scripts\deploy-monitoring.ps1` | Déployer Prometheus et Grafana |
| `rate(x_total[1m])` | Vitesse d'un compteur |
| `sum by (status) (...)` | Additionner par étiquette (tous les pods) |
| `histogram_quantile(0.95, sum by (le) (rate(x_bucket[5m])))` | Percentile p95 d'un histogramme |
| `absent(metrique)` | Détecter la disparition d'une métrique |
| `python tests/traffic.py --mode normal|drift --count N` | Générer du trafic |
| `GET :30800/drift`, `/reference.csv`, `/current.csv` | Résultat du moniteur et données comparées |
| `python monitoring/drift_report.py --url … --output …` | Rapport Evidently |
| `kubectl -n iris scale deployment <nom> --replicas=0` | Simuler une panne |

### QCM (10 questions)

**Q1.** Pourquoi l'étiquette `endpoint` contient-elle `/api/history` et non `/api/history?limit=7` ?
- A. Pour économiser du réseau
- B. Chaque valeur d'étiquette crée une série temporelle : des valeurs non bornées (URL brutes) feraient exploser le nombre de séries
- C. Prometheus refuse les points d'interrogation
- D. Pour cacher les paramètres

**Q2.** Pourquoi le backend utilise-t-il un seul processus gunicorn (avec 4 threads) dans cet atelier ?
- A. C'est plus rapide
- B. Les métriques sont dans la mémoire du processus : avec plusieurs workers, chaque lecture de `/metrics` verrait les compteurs d'un worker différent
- C. Prometheus ne supporte pas gunicorn
- D. Pour économiser de la mémoire uniquement

**Q3.** Comment Prometheus trouve-t-il les pods à surveiller ?
- A. Par une liste d'adresses IP écrite à la main
- B. Il interroge l'API Kubernetes (découverte des pods) et garde ceux annotés `prometheus.io/scrape: "true"`
- C. Les pods envoient eux-mêmes leurs métriques
- D. Par le DNS du Service frontend

**Q4.** Que signifie une alerte **pending** ?
- A. Elle est résolue
- B. Son expression est vraie, mais pas encore depuis la durée `for`
- C. Elle a été envoyée par e-mail
- D. Elle est désactivée

**Q5.** Quelle référence le moniteur de dérive utilise-t-il ?
- A. Les 100 premières prédictions
- B. Les données d'entraînement du modèle portant l'alias `champion`, téléchargées depuis son run MLflow
- C. Le jeu de test de 30 fleurs
- D. La moyenne des prédictions de la veille

**Q6.** Dans le scénario de dérive, pourquoi aucune alerte de service ne se déclenche-t-elle ?
- A. Prometheus est arrêté
- B. Les entrées restent valides : le service répond `201`, vite, sans erreur. Seule la surveillance des données voit le problème
- C. Les alertes de service sont désactivées
- D. Le modèle refuse les nouvelles données

**Q7.** Pourquoi la confiance moyenne n'est-elle pas un bon détecteur de dérive ici ?
- A. Elle n'est pas calculée
- B. Le modèle classe les fleurs décalées comme *virginica* avec assurance : la confiance baisse à peine alors que les prédictions sont fausses
- C. Elle augmente toujours
- D. Prometheus ne sait pas l'afficher

**Q8.** Le moniteur de dérive est arrêté. Pourquoi `IrisDataDrift` passe-t-elle à **inactive** ?
- A. La dérive a disparu
- B. Ses métriques ont disparu : l'expression ne renvoie plus rien. C'est le rôle de `absent(...)` dans `IrisDriftMonitorNoResult` de le signaler
- C. Grafana a supprimé l'alerte
- D. Le backend a été redémarré

**Q9.** Pourquoi n'y a-t-il pas d'alerte sur la seule dérive des prédictions (test du chi-deux) ?
- A. Elle n'est pas mesurée
- B. Sur des fenêtres de 100 prédictions, ce test donne environ 6 % de fausses alertes : on l'affiche, mais on alerte sur la dérive des entrées (2 variables sur 4)
- C. Le chi-deux ne fonctionne pas sur 3 classes
- D. Evidently l'interdit

**Q10.** Une dérive est confirmée. Quelle est la **première** action raisonnable ?
- A. Réentraîner immédiatement sur les anciennes données
- B. Vérifier qu'il ne s'agit pas d'un bug de données (unités, capteur, colonnes), puis évaluer l'impact avec des étiquettes réelles avant de réentraîner sur des données représentatives
- C. Supprimer le moniteur
- D. Augmenter le seuil de p-value à 0,5

### Questions de réflexion

1. Quelle différence entre dérive des données, dérive des prédictions et dérive de concept ? Laquelle cet atelier ne peut-il pas mesurer, et pourquoi ? Que faudrait-il ajouter (retours d'étiquettes, endpoint de *feedback*) ?
2. La fenêtre fait 100 prédictions. Quels sont les effets d'une fenêtre de 20 ? de 10 000 ? Et d'une fenêtre en temps (« dernière heure ») plutôt qu'en nombre ?
3. Avec 4 variables testées à 5 %, la probabilité qu'au moins une passe sous le seuil par hasard est d'environ 19 %. Comment l'atelier limite-t-il ce problème ? Quelles autres approches existent (correction de Bonferroni, seuils plus stricts, plusieurs fenêtres consécutives) ?
4. Les métriques contiennent des agrégats, et `/current.csv` contient des données brutes de production. Quels risques pour la vie privée dans un vrai projet, et comment les réduire ?
5. Prometheus ne fait qu'évaluer les alertes. Que faudrait-il pour **notifier** une personne (Alertmanager, routage, silences, regroupement) ?
6. Comment relier une alerte `IrisDataDrift` au workflow `Model release` de l'Atelier 07 ? Pourquoi ne faut-il pas réentraîner automatiquement à chaque dérive sans garde-fou ?

### Exercice final : alerte sur la dérive des prédictions et suivi de la confiance

1. Ajoutez à `config/alert-rules.yml`, dans le groupe `iris-model`, une alerte `IrisPredictionDrift` qui se déclenche quand `iris_prediction_drift_p_value` est inférieure à **0,01** pendant **3 minutes** (gravité `warning`). Expliquez dans un commentaire pourquoi le seuil est plus strict que 0,05 et la durée plus longue.
2. Ajoutez au tableau de bord un panneau **p-value de la dérive des prédictions** (échelle logarithmique, ligne de seuil à 0,01). Rappel : le tableau de bord est provisionné ; modifiez le fichier JSON (ou créez le panneau dans une copie du tableau de bord, puis **Export → JSON**) et réappliquez `kubectl apply -k k8s-monitoring`.
3. Rejouez les Tâches 5 et 6 et notez à quel moment chaque alerte passe **firing**.
4. **Bonus :** ajoutez au backend une route `POST /api/feedback` qui reçoit `{"id": <n° de prédiction>, "true_label": "<espèce>"}`, enregistre la vraie étiquette, et une métrique `iris_feedback_total{correct="true|false"}`. Ajoutez au tableau de bord la précision observée : `sum(rate(iris_feedback_total{correct="true"}[10m])) / sum(rate(iris_feedback_total[10m]))`.
5. **À rendre :** `alert-rules.yml` modifié, le JSON du tableau de bord, une capture de Grafana pendant la dérive et une capture de la page **Alerts** de Prometheus.

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | La cardinalité (nombre de séries) doit rester bornée ; le modèle de route a peu de valeurs. |
| 2 | **B** | Sans mode multiprocessus, chaque worker a ses propres compteurs ; on monte en charge avec des pods. |
| 3 | **B** | `kubernetes_sd_configs` + `relabel_configs` : les pods annotés sont découverts automatiquement. |
| 4 | **B** | *pending* = vraie mais pas encore depuis `for` ; *firing* = vraie depuis au moins `for`. |
| 5 | **B** | La référence suit le champion : `reference/train.csv` de son run MLflow. |
| 6 | **B** | C'est une panne silencieuse : rien d'anormal côté service. |
| 7 | **B** | Un modèle peut être confiant et faux sur des données hors distribution. |
| 8 | **B** | Une expression sans série ne déclenche rien ; `absent()` transforme l'absence en alerte. |
| 9 | **B** | Les fausses alertes répétées font ignorer les alertes ; on alerte sur un signal plus fiable. |
| 10 | **B** | Diagnostic d'abord ; un réentraînement n'a de sens qu'avec des données représentatives et étiquetées. |

---

## Fin de l'atelier

- [ ] `train.py` enregistre `reference/train.csv` avec chaque modèle ; le champion de l'atelier l'a.
- [ ] Le backend et le service modèle exposent `/metrics` ; `/metrics` n'est pas accessible depuis le frontend.
- [ ] Prometheus découvre 5 cibles **UP** dans le namespace `iris` ; les 6 règles d'alerte sont chargées.
- [ ] Le tableau de bord Grafana s'affiche à la connexion, en période normale puis pendant la dérive.
- [ ] `IrisFeatureDrift` et `IrisDataDrift` sont passées **firing** pendant la dérive, `IrisHighErrorRate` pendant la panne, `IrisDriftMonitorNoResult` quand le moniteur était arrêté.
- [ ] Le rapport `drift_report.html` montre les mêmes p-values que `/drift`.
- [ ] `RUNBOOK.md` est rédigé.
- [ ] Les namespaces `monitoring`, `iris` et `mlflow` sont supprimés (🐧 et `minikube stop`).
