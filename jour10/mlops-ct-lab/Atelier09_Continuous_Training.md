# Atelier 09 – Entraînement continu : du signal de dérive au nouveau modèle en production

> **Cours :** MLOps Fundamentals ·
>  **Niveau :** Avancé · **Durée estimée :** 4 h – 4 h 30.
> **Prérequis :** Ateliers 07 et 08 terminés (registre MLflow, runner GitHub auto-hébergé, Prometheus, Grafana, moniteur de dérive), un compte **GitHub**, **Python 3.12**, un cluster Kubernetes local avec au moins **6 Go** de mémoire.
> **Fil rouge :** la même application Iris, qui **se corrige elle-même** : quand la dérive ou une baisse de précision est détectée, une alerte déclenche automatiquement un réentraînement sur des données de production étiquetées, qui ne remplace le modèle que s'il est meilleur sur ces données récentes.
> 
> **Plateformes :** 🪟 **Windows** : Docker Desktop (Kubernetes activé) + VS Code + PowerShell · 🐧 **Ubuntu** 22.04 / 24.04 : Docker Engine + minikube + VS Code + bash.
> 
> **Droits d'auteur :** © 2026 Dr. Ing. Maher HENI. Tous droits réservés. Toute modification ou diffusion de cet atelier est soumise à l'autorisation écrite de l'auteur.

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Préparer le projet, le dépôt et la plateforme](#tâche-1-préparer-le-projet-le-dépôt-et-la-plateforme)
- [Tâche 2. Recueillir les vraies étiquettes et mesurer la précision](#tâche-2-recueillir-les-vraies-étiquettes-et-mesurer-la-précision)
- [Tâche 3. Construire le jeu de réentraînement à partir de la production](#tâche-3-construire-le-jeu-de-réentraînement-à-partir-de-la-production)
- [Tâche 4. Le pipeline d'entraînement continu, déclenché à la main](#tâche-4-le-pipeline-dentraînement-continu-déclenché-à-la-main)
- [Tâche 5. Alertmanager et le déclencheur en mode simulation](#tâche-5-alertmanager-et-le-déclencheur-en-mode-simulation)
- [Tâche 6. Boucler la boucle : réentraînement automatique](#tâche-6-boucler-la-boucle--réentraînement-automatique)
- [Tâche 7. Les garde-fous en action](#tâche-7-les-garde-fous-en-action)
- [Tâche 8. Bilan de la chaîne MLOps et nettoyage](#tâche-8-bilan-de-la-chaîne-mlops-et-nettoyage)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

À l'Atelier 08, la surveillance a détecté une **panne silencieuse** : un nouveau fournisseur livre des fleurs aux pétales plus grands, et le modèle classe presque toutes les *versicolor* comme des *virginica*, sans aucune erreur visible. Le runbook concluait : il faut réentraîner, **mais sur des données représentatives et étiquetées**. Réentraîner sur les anciennes données ne corrigerait rien.

Cet atelier construit la boucle complète de l'**entraînement continu** (*continuous training*, CT) :

1. **Des experts étiquettent** une partie des prédictions (la vraie espèce de la fleur) : c'est le *feedback*, ou vérité terrain.
2. Ces étiquettes donnent la **précision réelle** en production, et une alerte `IrisLowAccuracy`.
3. Une alerte (`IrisDataDrift` ou `IrisLowAccuracy`) est envoyée par **Alertmanager** à un petit service, le **déclencheur**, qui applique des garde-fous puis lance un workflow GitHub Actions par l'API GitHub.
4. Le workflow, exécuté par le runner sur votre PC, **construit un jeu de données** à partir des prédictions étiquetées récentes, **entraîne** un challenger, le compare au champion **sur ces données récentes**, et ne le met en production que s'il est meilleur.
5. Le nouveau champion apporte sa propre référence de dérive (ses données d'entraînement) : **la dérive et l'alerte disparaissent**.

Le scénario en deux temps :

| Phase | Ce qui arrive | Modèle | Précision observée |
|---|---|---|---|
| Normale | Fleurs habituelles | v1 (entraîné sur Iris) | ≈ 97 % |
| Nouveau fournisseur | Pétales +1,2 cm / +0,5 cm | v1 | ≈ 70 %, dérive |
| Réentraînement **manuel** (Tâche 4) | Données étiquetées du nouveau fournisseur | v2 | ≈ 97 % |
| Retour du fournisseur d'origine | Fleurs habituelles | v2 | ≈ 70 %, dérive |
| Réentraînement **automatique** (Tâche 6) | Données étiquetées récentes | v3 | ≈ 97 % |

### Architecture

```mermaid
flowchart LR
    EXP["Experts<br/>(traffic.py --feedback-rate)"] -- "POST /api/feedback" --> BE
    subgraph K8S["Cluster Kubernetes"]
        subgraph NSI["namespace iris"]
            BE["backend<br/>/api/feedback /api/labelled"] --> MS["model-service<br/>champion"]
            BE --> DB[("PostgreSQL<br/>predictions + true_label")]
            DM["drift-monitor"] --> DB
        end
        subgraph NSO["namespace monitoring"]
            PR["Prometheus<br/>IrisDataDrift / IrisLowAccuracy"] --> AM["Alertmanager :30903"]
            AM -- "webhook" --> TR["retrain-trigger :30810<br/>liste blanche, délai, simulation"]
            GR["Grafana"]
        end
        MLF["MLflow (namespace mlflow)<br/>registre"]
        MS --> MLF
        DM --> MLF
    end
    TR -- "API GitHub : workflow_dispatch" --> GHA["GitHub Actions<br/>continuous-training.yml"]
    GHA --> RUN["Runner auto-hébergé (PC)"]
    RUN -- "1. GET /api/labelled" --> BE
    RUN -- "2. train + 3. barrière + promotion" --> MLF
    RUN -- "4. rollout restart + smoke test" --> MS
```

| Composant | Nouveau ? | Rôle |
|---|---|---|
| `POST /api/feedback`, `GET /api/labelled` (backend) | oui | Recevoir la vraie espèce ; exporter les prédictions étiquetées |
| Métrique `iris_feedback_total{correct}` et alerte `IrisLowAccuracy` | oui | Précision réelle en production |
| `training/prepare_data.py` | oui | Construire `train.csv` / `holdout.csv` à partir des étiquettes récentes, vérifier qu'il y en a assez |
| `train.py --train-csv`, `promote.py --holdout-csv` | modifiés | Entraîner sur les données de production ; comparer sur des données **récentes** |
| **Alertmanager** | oui | Recevoir les alertes de Prometheus, les grouper, notifier le déclencheur |
| **retrain-trigger** | oui | Garde-fous, puis appel de l'API GitHub |
| Workflow `continuous-training.yml` | oui | Préparer → entraîner → barrière → redémarrer → tester (→ retour arrière) |

### Windows ou Ubuntu

| | 🪟 Windows | 🐧 Ubuntu |
|---|---|---|
| Cluster | Kubernetes de **Docker Desktop** | **minikube** |
| Terminal et scripts | PowerShell, `scripts/*.ps1` | bash, `scripts/*.sh` |
| Services depuis le PC | `http://localhost:<port>` | `http://<IP minikube>:<port>` |
| Images construites localement | Visibles directement par le cluster | Construites dans minikube (`eval $(minikube docker-env)`) |
| Runner GitHub | `config.cmd` / `run.cmd`, PowerShell 7 | `config.sh` / `run.sh` |

Dans chaque tâche, les commandes sont données **deux fois** : **🪟 Sur Windows (PowerShell)** et **🐧 Sur Ubuntu (bash)**. Quand elles sont strictement identiques, un seul bloc est marqué **🪟 🐧 Windows et Ubuntu**. Les workflows GitHub sont communs aux deux plateformes.

Ports utilisés : application **30080**, MLflow **30500**, moniteur de dérive **30800**, déclencheur **30810**, Grafana **30300**, Prometheus **30900**, Alertmanager **30903**.

### Vocabulaire

| Terme | Définition simple |
|---|---|
| **Entraînement continu (CT)** | Réentraîner et redéployer un modèle automatiquement quand un signal l'exige (nouvelles données, dérive, baisse de performance, calendrier) |
| **Vérité terrain** / **feedback** | La bonne réponse, connue **après** la prédiction (ici, l'espèce confirmée par un expert) |
| **Précision observée** | Part des prédictions étiquetées qui étaient justes, sur une fenêtre de temps |
| **Délai d'étiquetage** | Temps entre la prédiction et l'arrivée de la vraie réponse (minutes, jours, mois selon les métiers) |
| **Jeu de réentraînement** | Données utilisées pour le nouveau modèle : ici, les 200 prédictions étiquetées les plus récentes |
| **Holdout récent** | Part (30 %) des données récentes mise de côté pour comparer challenger et champion **sur les conditions actuelles** |
| **Alertmanager** | Composant de Prometheus qui reçoit les alertes, les **groupe**, les répète et les **notifie** (e-mail, chat, webhook) |
| **Webhook** | Appel HTTP envoyé automatiquement à une adresse quand un événement se produit |
| **`workflow_dispatch`** | Démarrage d'un workflow GitHub à la demande : bouton **Run workflow**, ou API |
| **Jeton à granularité fine** | *Fine-grained personal access token* : limité à **un** dépôt et à **une** permission (ici *Actions : lecture et écriture*) |
| **Garde-fou** | Règle qui empêche une automatisation de mal faire : liste blanche, délai minimal, simulation, données suffisantes, barrière de qualité, smoke test, retour arrière |
| **Délai minimal** (*cooldown*) | Temps minimal entre deux réentraînements, pour qu'une alerte qui reste active ne relance pas un entraînement en boucle |

### Objectifs pédagogiques

1. Recueillir la vérité terrain et mesurer la précision réelle d'un modèle en production.
2. Construire un jeu de réentraînement à partir de données de production, avec des contrôles de quantité et d'équilibre.
3. Comparer challenger et champion sur des données **récentes**, pas sur l'ancien jeu de test.
4. Relier une alerte Prometheus à un pipeline : Alertmanager, webhook, API GitHub, jeton à droits minimaux.
5. Concevoir des garde-fous pour une automatisation qui modifie la production.
6. Observer une boucle MLOps complète, de la détection à la correction, et mesurer son délai.

### Base technique

| Composant | Version / remarque |
|---|---|
| Alertmanager | `prom/alertmanager:v0.35.1` |
| Déclencheur | Python 3.12, FastAPI, `prometheus-client` 0.27.0, bibliothèque standard pour l'appel HTTP |
| API GitHub | `POST /repos/{owner}/{repo}/actions/workflows/{workflow}/dispatches`, version d'API `2026-03-10`, option `return_run_details` (renvoie l'adresse de l'exécution) |
| Jeton | Jeton à granularité fine, un seul dépôt, permission **Actions : Read and write** |
| Le reste | Inchangé par rapport aux Ateliers 07 et 08 (MLflow 3.18.2, Prometheus v3.16.0, Grafana 13.3.3) |

> ⚠️ Le déclencheur peut **démarrer un pipeline qui modifie la production**. Il démarre en mode **simulation** (`DRY_RUN=true`), son jeton ne donne accès qu'aux workflows d'un seul dépôt, et le pipeline lui-même garde toutes les protections de l'Atelier 07.

### Livrables

- Le dossier `mlops-ct-lab` dans un dépôt GitHub **privé** `mlops-ct-lab`.
- Une exécution manuelle et une exécution **automatique** (titre `Continuous training (alert:IrisDataDrift)`) du workflow `Continuous training`, toutes deux vertes.
- Le registre MLflow avec les versions v1 (`iris`), v2 et v3 (`production`).
- Le tableau de bord montrant la chute puis la remontée de la précision, et les changements de version.
- L'historique du déclencheur (`/history`) avec des décisions `dry_run`, `triggered`, `cooldown` et `ignore`.
- Une exécution arrêtée par un garde-fou.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Arborescence (nouveautés)

```text
mlops-ct-lab/
├── app/
│   ├── backend/                      # + /api/feedback, /api/labelled, true_label, iris_feedback_total
│   └── retrain-trigger/              # NOUVEAU : webhook Alertmanager -> garde-fous -> API GitHub
│       ├── Dockerfile  requirements.txt  .dockerignore
│       ├── app/{__init__.py, trigger.py, main.py}
│       └── tests/test_trigger.py
├── training/
│   ├── prepare_data.py               # NOUVEAU : jeu de réentraînement depuis la production
│   ├── summary.py                    # NOUVEAU : résumé du registre (page du workflow)
│   ├── iris_data.py  train.py  promote.py   # + lecture de CSV
│   └── tests/test_production_data.py # NOUVEAU
├── k8s-monitoring/
│   ├── 30-alertmanager.yaml          # NOUVEAU
│   ├── 40-retrain-trigger.yaml       # NOUVEAU
│   ├── github.env.example            # NOUVEAU (github.env n'est pas commité)
│   ├── config/alertmanager.yml       # NOUVEAU
│   ├── config/prometheus.yml         # + envoi des alertes à Alertmanager
│   ├── config/alert-rules.yml        # + IrisLowAccuracy
│   └── dashboards/iris-overview.json # + rangée « précision et entraînement continu »
├── tests/traffic.py                  # + --feedback-rate
└── .github/workflows/
    ├── ci-cd.yml                     # + tests du déclencheur, 5 images
    ├── model-release.yml             # inchangé (Atelier 07)
    └── continuous-training.yml       # NOUVEAU
```

> ℹ️ **ZIP compagnon :** cet atelier part du projet complet fourni dans le ZIP (les nouveaux fichiers sont nombreux). Chaque tâche explique et affiche les fichiers qu'elle met en œuvre. Seuls les fichiers de secrets (`secret.env`, `grafana.env`, `github.env`) ne sont pas fournis.

---

## Tâche 1. Préparer le projet, le dépôt et la plateforme

### Objectif

Installer le projet, le publier dans un nouveau dépôt privé, rattacher le runner à ce dépôt, puis déployer toute la plateforme avec un premier champion.

### Explication du concept

Le projet part du ZIP compagnon ; vous récupérez vos fichiers de secrets de l'Atelier 08. Le dépôt GitHub est **nouveau** (`mlops-ct-lab`) : un runner auto-hébergé est lié à **un** dépôt, il faut donc en enregistrer un pour ce dépôt (dans un nouveau dossier, l'ancien reste inactif).

Le workflow `Continuous training` a besoin de deux **variables** du dépôt, comme `Model release` à l'Atelier 07 : `MLFLOW_TRACKING_URI` et `APP_URL`.

La plateforme est ensuite déployée en entier : MLflow et un champion v1 entraîné sur le jeu Iris, l'application (avec le feedback), puis la pile de surveillance, **déclencheur compris, en mode simulation**. Le fichier `github.env` contient pour l'instant des valeurs d'exemple : en simulation, le déclencheur n'appelle jamais GitHub.

### Instructions pas à pas

1. Décompresser le ZIP à côté de `mlops-monitoring-lab` et copier vos fichiers de secrets.
2. Créer sur GitHub un dépôt **privé et vide** `mlops-ct-lab`, puis pousser le projet.
3. Enregistrer un runner pour ce dépôt (label `iris-lab`) et le lancer dans un terminal dédié.
4. Créer les variables `MLFLOW_TRACKING_URI` et `APP_URL` (**Settings → Secrets and variables → Actions → Variables**) :
   - 🪟 `http://localhost:30500` et `http://localhost:30080` ;
   - 🐧 `http://<IP minikube>:30500` et `http://<IP minikube>:30080`.
5. Créer l'environnement Python, lancer tous les tests.
6. Déployer MLflow, entraîner et promouvoir v1, construire les images, déployer l'application et la surveillance.

### Commandes

**🪟 Sur Windows (PowerShell)**, dans le dossier qui contient `mlops-monitoring-lab` et le ZIP :

```powershell
Expand-Archive Atelier09_CT_package.zip -DestinationPath .
cd mlops-ct-lab
code .
Copy-Item ..\mlops-monitoring-lab\k8s\secret.env k8s\
Copy-Item ..\mlops-monitoring-lab\k8s-mlflow\secret.env k8s-mlflow\
Copy-Item ..\mlops-monitoring-lab\k8s-monitoring\grafana.env k8s-monitoring\
Copy-Item k8s-monitoring\github.env.example k8s-monitoring\github.env

git init -b main
git add .
git status --short                                  # aucun fichier .env
git commit -m "Atelier 09: entrainement continu"
git remote add origin https://github.com/<votre-login>/mlops-ct-lab.git
git push -u origin main
```

**🐧 Sur Ubuntu (bash)**, dans le dossier qui contient `mlops-monitoring-lab` et le ZIP :

```bash
unzip Atelier09_CT_package.zip
cd mlops-ct-lab
code .
cp ../mlops-monitoring-lab/k8s/secret.env k8s/
cp ../mlops-monitoring-lab/k8s-mlflow/secret.env k8s-mlflow/
cp ../mlops-monitoring-lab/k8s-monitoring/grafana.env k8s-monitoring/
cp k8s-monitoring/github.env.example k8s-monitoring/github.env

git init -b main
git add .
git status --short                                  # aucun fichier .env
git commit -m "Atelier 09: entrainement continu"
git remote add origin https://github.com/<votre-login>/mlops-ct-lab.git
git push -u origin main
```

Runner : sur GitHub, **Settings → Actions → Runners → New self-hosted runner** du dépôt `mlops-ct-lab`. Exécutez les commandes affichées dans un **nouveau dossier** (`C:\actions-runner-ct` sous Windows, `~/actions-runner-ct` sous Ubuntu), avec `--labels iris-lab` à l'étape `config`, puis `run.cmd` / `run.sh` dans un terminal que vous laissez ouvert (comme à l'Atelier 07, Tâche 7).

Environnement, tests et plateforme :

**🪟 Sur Windows (PowerShell)**, dans le projet :

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r training/requirements.txt -r app/backend/requirements.txt -r app/drift-monitor/requirements.txt -r app/retrain-trigger/requirements.txt
$env:MLFLOW_DISABLE_TELEMETRY = "true"; $env:MLFLOW_DISABLE_AGENT_HINT = "1"
cd training; python -m pytest -q; cd ..
cd app\backend; python -m pytest -q; cd ..\..
cd app\retrain-trigger; python -m pytest -q; cd ..\..

.\scripts\build-images.ps1
.\scripts\deploy-mlflow.ps1
$env:MLFLOW_TRACKING_URI = "http://localhost:30500"
cd training; python train.py --model logreg; python promote.py; cd ..
.\scripts\deploy.ps1
.\scripts\deploy-monitoring.ps1
.\scripts\status.ps1
```

**🐧 Sur Ubuntu (bash)**, dans le projet :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r training/requirements.txt -r app/backend/requirements.txt -r app/drift-monitor/requirements.txt -r app/retrain-trigger/requirements.txt
export MLFLOW_DISABLE_TELEMETRY=true MLFLOW_DISABLE_AGENT_HINT=1
(cd training && python -m pytest -q)
(cd app/backend && python -m pytest -q)
(cd app/retrain-trigger && python -m pytest -q)

minikube start
eval $(minikube docker-env)
chmod +x scripts/*.sh
./scripts/build-images.sh
./scripts/deploy-mlflow.sh
export MLFLOW_TRACKING_URI="http://$(minikube ip):30500"
(cd training && python train.py --model logreg && python promote.py)
./scripts/deploy.sh
./scripts/deploy-monitoring.sh
./scripts/status.sh
```

### Résultats attendus

- Tests : `11 passed` (entraînement), `26 passed` (backend), `7 passed` (déclencheur).
- Le push déclenche la CI `CI-CD` : tests verts, **5** images construites ; le job `deploy` est ignoré (`CD_ENABLED` n'existe pas dans ce dépôt).
- Le runner apparaît **Idle** dans le dépôt `mlops-ct-lab`, avec le label `iris-lab`.
- `APPROVED: version 1 is now 'champion'` (précision 0.967).
- `status` : pods `iris` (frontend, backend, model-service, drift-monitor, db) et `monitoring` (prometheus, grafana, alertmanager, retrain-trigger) en `Running`.

### Pourquoi est-ce important ?

Un pipeline automatique ne vaut que par la plateforme qu'il pilote. Repartir d'un état connu (un champion v1 identifié, une surveillance active, un déclencheur en simulation) permet d'attribuer chaque changement observé ensuite à une cause précise.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `git status` liste un fichier `.env` | `.gitignore` absent ou modifié | Vérifiez `.gitignore` ; `git rm --cached <fichier>` |
| Le runner apparaît dans l'ancien dépôt | Enregistré avec la mauvaise URL | `config.cmd remove` / `./config.sh remove`, puis reconfigurez avec l'URL de `mlops-ct-lab` |
| Tests du backend : `No module named 'flask'` | Dépendances non installées | Commande `pip install -r …` complète ci-dessus |
| Pods `monitoring` : `CreateContainerConfigError` pour `retrain-trigger` | `github.env` absent | Copiez `github.env.example` en `github.env`, puis `deploy-monitoring` |
| `model-service` ne démarre pas | Pas de champion | `train.py` puis `promote.py` |
| 🐧 `ErrImagePull` sur `iris-…:local` | Images construites hors de minikube | `eval $(minikube docker-env)` puis `./scripts/build-images.sh` |

---

## Tâche 2. Recueillir les vraies étiquettes et mesurer la précision

### Objectif

Comprendre comment la vérité terrain entre dans le système, et mesurer la précision réelle du modèle en production.

### Explication du concept

Une métrique de dérive dit « les données ont changé » ; seule la **vérité terrain** dit « le modèle se trompe ». Dans la réalité, elle arrive **après** la prédiction : un expert confirme l'espèce, un client rembourse ou non son prêt, un colis arrive ou non à l'heure. Elle n'arrive souvent que pour **une partie** des prédictions.

Le backend reçoit ces confirmations sur `POST /api/feedback` (`{"id": <n° de prédiction>, "true_label": "<espèce>"}`) :

- la colonne `true_label` de la table `predictions` est remplie ;
- le compteur `iris_feedback_total{correct="true"|"false"}` augmente, selon que la prédiction était juste ;
- `GET /api/labelled?limit=N` exporte les N prédictions étiquetées les plus récentes au format CSV : ce sera la matière première du réentraînement.

La précision observée sur 10 minutes se calcule dans Prometheus :

```text
sum(increase(iris_feedback_total{correct="true"}[10m])) / sum(increase(iris_feedback_total[10m]))
```

L'alerte `IrisLowAccuracy` se déclenche si elle passe sous **85 %** pendant 2 minutes, **à condition** qu'il y ait plus de 20 étiquettes sur la période : sur 3 étiquettes, une seule erreur ferait chuter la précision à 67 %.

`traffic.py --feedback-rate 0.5` simule les experts : pour la moitié des prédictions, il envoie la vraie espèce de la fleur tirée. En mode `drift`, l'espèce ne change pas : le nouveau fournisseur cultive les mêmes espèces, en plus grand.

### Instructions pas à pas

1. Lire les ajouts du backend : `models.py`, `validation.py`, `metrics.py`, `app.py`, `tests/test_feedback.py`.
2. Lire les ajouts de `tests/traffic.py` et la règle `IrisLowAccuracy`.
3. Envoyer 400 requêtes normales, avec 50 % de feedback.
4. Observer la précision dans Grafana (nouvelle rangée en bas du tableau de bord) et exporter les données étiquetées.

### Commandes

Ajouts dans `app/backend/models.py` :

```python
    # Ground truth, sent later by an expert through POST /api/feedback (Atelier 09)
    true_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    labelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

Ajout dans `app/backend/validation.py` (et la constante `CLASSES` en haut du fichier) :

```python
def validate_feedback(payload):
    """Return (prediction_id, true_label, None) if valid, otherwise (None, None, error_message)."""
    if not isinstance(payload, dict):
        return None, None, "a JSON object is expected"
    prediction_id, true_label = payload.get("id"), payload.get("true_label")
    if isinstance(prediction_id, bool) or not isinstance(prediction_id, int) or prediction_id < 1:
        return None, None, "id must be a positive integer"
    if true_label not in CLASSES:
        return None, None, f"true_label must be one of {list(CLASSES)}"
    return prediction_id, true_label, None
```

Nouvelles routes dans `app/backend/app.py` :

```python
    @app.post("/api/feedback")
    def feedback():
        """An expert gives the TRUE species of a past prediction (ground truth)."""
        prediction_id, true_label, error = validate_feedback(request.get_json(silent=True))
        if error:
            return jsonify(error=error), 400
        try:
            with Session() as session:
                record = session.get(Prediction, prediction_id)
                if record is None:
                    return jsonify(error=f"prediction {prediction_id} not found"), 404
                record.true_label = true_label
                record.labelled_at = datetime.now(timezone.utc)
                session.commit()
                correct = record.prediction == true_label
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503
        FEEDBACK.labels(str(correct).lower()).inc()
        return jsonify(id=prediction_id, true_label=true_label, correct=correct)

    @app.get("/api/labelled")
    def labelled():
        """The most recent LABELLED predictions as CSV: the training data for retraining."""
        limit = min(max(request.args.get("limit", default=200, type=int), 1), 5000)
        try:
            with Session() as session:
                rows = session.execute(
                    select(Prediction).where(Prediction.true_label.is_not(None))
                    .order_by(Prediction.id.desc()).limit(limit)
                ).scalars().all()
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(["id", *FIELDS, "prediction", "label"])
        for row in rows:
            writer.writerow([row.id, *(getattr(row, name) for name in FIELDS), row.prediction, row.true_label])
        return buffer.getvalue(), 200, {"Content-Type": "text/csv; charset=utf-8"}
```

`app/backend/tests/test_feedback.py` :

```python
"""Ground-truth feedback and export of labelled data (temporary SQLite, fake model service).
Run from the backend folder:  python -m pytest -q
"""
import pytest

import app as backend_app
from validation import validate_feedback

VALID = {"sepal_length": 6.0, "sepal_width": 2.9, "petal_length": 4.5, "petal_width": 1.5}


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"prediction": "versicolor", "class_id": 1,
                "probabilities": {"setosa": 0.01, "versicolor": 0.9, "virginica": 0.09}}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(backend_app.requests, "post", lambda *args, **kwargs: FakeResponse())
    application = backend_app.create_app(f"sqlite:///{tmp_path / 'test.db'}", "http://model-service:8000")
    return application.test_client()


@pytest.mark.parametrize("payload, message", [
    (None, "a JSON object is expected"),
    ({"id": 0, "true_label": "setosa"}, "id must be a positive integer"),
    ({"id": "3", "true_label": "setosa"}, "id must be a positive integer"),
    ({"id": True, "true_label": "setosa"}, "id must be a positive integer"),
    ({"id": 3, "true_label": "rose"}, "true_label must be one of"),
])
def test_feedback_validation(payload, message):
    assert message in validate_feedback(payload)[2]


def test_feedback_is_stored_and_exported(client):
    first = client.post("/api/predict", json=VALID).get_json()["id"]
    second = client.post("/api/predict", json=VALID).get_json()["id"]
    client.post("/api/predict", json=VALID)                     # not labelled
    ok = client.post("/api/feedback", json={"id": first, "true_label": "versicolor"})
    wrong = client.post("/api/feedback", json={"id": second, "true_label": "virginica"})
    assert ok.get_json()["correct"] is True and wrong.get_json()["correct"] is False

    csv_text = client.get("/api/labelled").get_data(as_text=True).splitlines()
    assert csv_text[0] == "id,sepal_length,sepal_width,petal_length,petal_width,prediction,label"
    assert len(csv_text) == 1 + 2                              # only the labelled rows
    assert csv_text[1].startswith(f"{second},") and csv_text[1].endswith(",versicolor,virginica")

    metrics = client.get("/metrics").get_data(as_text=True)
    assert 'iris_feedback_total{correct="true"}' in metrics
    assert 'iris_feedback_total{correct="false"}' in metrics


def test_feedback_unknown_prediction(client):
    response = client.post("/api/feedback", json={"id": 999, "true_label": "setosa"})
    assert response.status_code == 404
```

Nouvelle règle dans `k8s-monitoring/config/alert-rules.yml` :

```yaml
      # Performance measured with the TRUE labels sent by experts (POST /api/feedback).
      # At least 20 labels in 10 minutes, otherwise the measure is too noisy.
      - alert: IrisLowAccuracy
        expr: |
          (sum(increase(iris_feedback_total{correct="true"}[10m])) / sum(increase(iris_feedback_total[10m])) < 0.85)
            and (sum(increase(iris_feedback_total[10m])) > 20)
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Précision observée inférieure à 85 % sur les 10 dernières minutes"
          description: "Précision : {{ $value | humanizePercentage }} (étiquettes envoyées par les experts)."
```

`tests/traffic.py` :

```python
"""Send prediction requests to the application, with or without DATA DRIFT,
and (optionally) the TRUE species of some flowers, as an expert would do later.

Usage:
    python tests/traffic.py --mode normal --count 300
    python tests/traffic.py --mode drift --count 400 --feedback-rate 0.5
    python tests/traffic.py --mode drift --strength 0.5 --count 300     # milder drift

Modes:
    normal : flowers drawn from the Iris dataset (tests/iris.csv): same population as the training set
    drift  : "new supplier" scenario: petals longer (+1.2 cm) and wider (+0.5 cm), times --strength
--feedback-rate: share of the predictions for which the true species is sent to
POST /api/feedback (0 = none, 1 = all). In drift mode the species does NOT change:
the "new supplier" grows bigger flowers of the same species.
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
    """List of (measurements, species) for the 150 flowers of the Iris dataset."""
    with open(Path(__file__).with_name("iris.csv"), encoding="utf-8") as handle:
        return [({name: float(row[name]) for name in FEATURES}, row["species"]) for row in csv.DictReader(handle)]


def make_flower(rng, flowers, mode="normal", strength=1.0):
    """One measurement (a real flower + tiny noise, + a shift in drift mode) and its true species."""
    base, species = rng.choice(flowers)
    flower = {name: base[name] + rng.gauss(0, 0.05) for name in FEATURES}
    if mode == "drift":
        for name, delta in SHIFT.items():
            flower[name] += delta * strength
    return {name: round(max(0.1, value), 1) for name, value in flower.items()}, species


def post(url, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, {}
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return 0, {}


def main():
    parser = argparse.ArgumentParser(description="Prediction traffic generator")
    parser.add_argument("--mode", choices=["normal", "drift"], default="normal")
    parser.add_argument("--strength", type=float, default=1.0, help="drift strength (0 = none, 1 = full)")
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--rate", type=float, default=5.0, help="requests per second")
    parser.add_argument("--feedback-rate", type=float, default=0.0, help="share of predictions labelled (0 to 1)")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    base_url = os.getenv("BASE_URL", "http://localhost:30080").rstrip("/")
    rng, flowers = random.Random(args.seed), load_flowers()
    predictions, statuses, feedback = Counter(), Counter(), Counter()
    print(f"{args.count} requests, mode={args.mode}, strength={args.strength}, "
          f"feedback={args.feedback_rate:.0%}, {args.rate}/s -> {base_url}")
    for index in range(1, args.count + 1):
        flower, species = make_flower(rng, flowers, args.mode, args.strength)
        status, body = post(f"{base_url}/api/predict", flower)
        statuses[status] += 1
        if body.get("prediction"):
            predictions[body["prediction"]] += 1
            if rng.random() < args.feedback_rate:
                post(f"{base_url}/api/feedback", {"id": body["id"], "true_label": species})
                feedback["correct" if body["prediction"] == species else "wrong"] += 1
        if index % 50 == 0 or index == args.count:
            labelled = sum(feedback.values())
            accuracy = f" | observed accuracy {feedback['correct'] / labelled:.0%} on {labelled}" if labelled else ""
            print(f"  {index:4d} sent | HTTP {dict(statuses)} | predictions {dict(predictions)}{accuracy}", flush=True)
        time.sleep(1 / args.rate)


if __name__ == "__main__":
    main()
```

**🪟 Sur Windows (PowerShell) :**

```powershell
Start-Process http://localhost:30300
python tests/traffic.py --mode normal --count 400 --feedback-rate 0.5
(Invoke-WebRequest -UseBasicParsing "http://localhost:30080/api/labelled?limit=5").Content
```

**🐧 Sur Ubuntu (bash) :**

```bash
export BASE_URL="http://$(minikube ip):30080"
xdg-open "http://$(minikube ip):30300"
python tests/traffic.py --mode normal --count 400 --feedback-rate 0.5
curl -s "$BASE_URL/api/labelled?limit=5"
```

### Résultats attendus

- Tests du backend : `26 passed` (dont 7 pour le feedback).
- `traffic.py` : `HTTP {201: 400}` et une ligne `observed accuracy 96% on 200` environ (entre 95 % et 99 %).
- Grafana, rangée **Précision observée et entraînement continu** : la courbe de précision au-dessus de la ligne rouge (85 %), le panneau de version servie sur `v1`.
- `/api/labelled?limit=5` : l'en-tête `id,sepal_length,sepal_width,petal_length,petal_width,prediction,label` puis 5 lignes, la plupart avec `prediction` = `label`.

### Pourquoi est-ce important ?

Sans vérité terrain, on surveille des **indices** (dérive, confiance) ; avec elle, on mesure la **performance**. Elle sert deux fois : pour l'alerte (« le modèle se trompe ») et pour la correction (« voici des exemples justes pour réapprendre »).

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `observed accuracy` absent | `--feedback-rate` oublié | Ajoutez `--feedback-rate 0.5` |
| `/api/feedback` renvoie `404` | Identifiant inexistant | Utilisez l'`id` renvoyé par `/api/predict` |
| Erreur `column predictions.true_label does not exist` | Base créée par l'Atelier 08 (sans la colonne) | La base doit être recréée : `kubectl delete namespace iris`, puis `deploy` |
| Panneau de précision vide | Moins d'une étiquette dans les 10 dernières minutes | Relancez `traffic.py` avec `--feedback-rate 0.5` |

---

## Tâche 3. Construire le jeu de réentraînement à partir de la production

### Objectif

Comprendre et tester la construction du jeu de réentraînement, et la nouvelle façon de comparer challenger et champion.

### Explication du concept

`training/prepare_data.py` :

1. télécharge les **200 prédictions étiquetées les plus récentes** (`--window`) depuis `GET /api/labelled` ;
2. vérifie qu'il y en a **assez** : au moins 100 lignes et 15 par espèce. Sinon, il s'arrête avec le code **1** : c'est le premier garde-fou du pipeline ;
3. les sépare en `data/train.csv` (70 %) et `data/holdout.csv` (30 %), de façon **stratifiée** (mêmes proportions d'espèces) et **reproductible** (graine fixe).

Pourquoi les données **récentes** seulement ? Parce que la question est « quel modèle classe le mieux les fleurs d'**aujourd'hui** ? ». Mélanger les anciennes et les nouvelles fleurs donnerait un modèle qui hésite entre deux populations.

`train.py` accepte `--train-csv` et `--holdout-csv` : il entraîne sur la production, enregistre `data_source=production` et le nombre de lignes, et range le holdout avec le run (traçabilité). `promote.py --holdout-csv` évalue **le champion et le challenger sur ce même holdout récent**. Sur ces données, le vieux champion est mauvais (≈ 0,70) et le challenger bon (≈ 0,97) : la barrière accepte. Avec l'ancien jeu de test Iris, la comparaison aurait favorisé l'ancien modèle et bloqué la correction.

### Instructions pas à pas

1. Lire `prepare_data.py`, les ajouts de `iris_data.py`, `train.py` et `promote.py`, et `summary.py`.
2. Lancer les tests de `tests/test_production_data.py`.
3. Lancer `prepare_data.py` sur les données de la Tâche 2 (sans entraîner) et regarder les fichiers produits.

### Commandes

`training/prepare_data.py` :

```python
"""Build the retraining dataset from LABELLED production data (Atelier 09).

1. download the most recent labelled predictions from the application (GET /api/labelled);
2. check that there is enough data (rows, rows per class);
3. split them into data/train.csv and data/holdout.csv (stratified, fixed seed).

Usage:
    python prepare_data.py --window 200 --min-rows 100 --min-per-class 15
Environment: APP_URL (default http://localhost:30080).
Exit code 1 if the data is not sufficient: a pipeline that runs this script stops there.
"""
import argparse
import csv
import io
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from sklearn.model_selection import train_test_split

from iris_data import FEATURES

CLASSES = ["setosa", "versicolor", "virginica"]


def download(app_url, window):
    url = f"{app_url.rstrip('/')}/api/labelled?limit={window}"
    with urllib.request.urlopen(url, timeout=30) as response:
        return list(csv.DictReader(io.StringIO(response.read().decode("utf-8"))))


def check(rows, min_rows, min_per_class):
    """Return the list of problems (empty list = the data is sufficient)."""
    counts = Counter(row["label"] for row in rows)
    problems = []
    if len(rows) < min_rows:
        problems.append(f"{len(rows)} labelled rows < minimum {min_rows}")
    for name in CLASSES:
        if counts[name] < min_per_class:
            problems.append(f"class {name}: {counts[name]} rows < minimum {min_per_class}")
    return problems


def split(rows, holdout, seed=42):
    labels = [row["label"] for row in rows]
    return train_test_split(rows, test_size=holdout, random_state=seed, stratify=labels)


def write(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FEATURES + ["label"])
        for row in rows:
            writer.writerow([row[name] for name in FEATURES] + [row["label"]])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build train/holdout CSV from labelled production data")
    parser.add_argument("--app-url", default=os.getenv("APP_URL", "http://localhost:30080"))
    parser.add_argument("--window", type=int, default=200, help="most recent labelled rows to use")
    parser.add_argument("--min-rows", type=int, default=100)
    parser.add_argument("--min-per-class", type=int, default=15)
    parser.add_argument("--holdout", type=float, default=0.3, help="share kept for evaluation")
    parser.add_argument("--out", default="data")
    args = parser.parse_args(argv)

    rows = download(args.app_url, args.window)
    counts = Counter(row["label"] for row in rows)
    print(f"Downloaded {len(rows)} labelled rows from {args.app_url}: {dict(counts)}")
    problems = check(rows, args.min_rows, args.min_per_class)
    if problems:
        print("NOT ENOUGH LABELLED DATA: " + "; ".join(problems))
        return 1

    train, holdout = split(rows, args.holdout)
    out = Path(args.out)
    write(train, out / "train.csv")
    write(holdout, out / "holdout.csv")
    print(f"Wrote {out / 'train.csv'} ({len(train)} rows) and {out / 'holdout.csv'} ({len(holdout)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

`training/iris_data.py` :

```python
"""Iris dataset with a FIXED train/test split, shared by train.py and promote.py,
and loading of CSV datasets built from production data (prepare_data.py, Atelier 09).

The labels are the species NAMES ("setosa", ...): the model predicts names directly,
so the serving code needs no extra mapping file.
"""
import csv

import numpy as np
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def load_splits():
    """Return X_train, X_test, y_train, y_test (always the same split)."""
    iris = load_iris()
    labels = iris.target_names[iris.target]
    return train_test_split(iris.data, labels, test_size=0.2, random_state=42, stratify=labels)


def load_csv(path):
    """Read a CSV with the 4 FEATURES and a "label" column. Return X (array), y (array of names)."""
    with open(path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    X = np.array([[float(row[name]) for name in FEATURES] for row in rows])
    y = np.array([row["label"] for row in rows])
    return X, y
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
    python train.py --model logreg --train-csv data/train.csv --holdout-csv data/holdout.csv
                                                      # production data (Atelier 09)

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

from iris_data import FEATURES, load_csv, load_splits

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
    parser.add_argument("--train-csv", help="training data (from prepare_data.py) instead of the Iris dataset")
    parser.add_argument("--holdout-csv", help="evaluation data (from prepare_data.py)")
    args = parser.parse_args(argv)
    if bool(args.train_csv) != bool(args.holdout_csv):
        parser.error("--train-csv and --holdout-csv must be given together")
    return args


def load_data(args):
    if args.train_csv:
        X_train, y_train = load_csv(args.train_csv)
        X_test, y_test = load_csv(args.holdout_csv)
        return X_train, X_test, y_train, y_test, "production"
    return (*load_splits(), "iris")


def main(argv=None):
    args = parse_args(argv)
    X_train, X_test, y_train, y_test, data_source = load_data(args)
    model, params = build_model(args)

    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(run_name=f"{args.model}") as run:
        mlflow.log_param("model_type", type(model).__name__)
        mlflow.log_params(params)
        mlflow.log_params({"data_source": data_source, "train_rows": len(X_train), "test_rows": len(X_test)})
        if args.holdout_csv:
            mlflow.log_artifact(args.holdout_csv, "data")       # evaluation data, for traceability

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
        python promote.py --holdout-csv data/holdout.csv     # evaluate on recent production data
"""
import argparse
import sys

import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from sklearn.metrics import accuracy_score

from iris_data import load_csv, load_splits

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
    parser.add_argument("--holdout-csv", help="evaluation data (default: the Iris test split)")
    args = parser.parse_args(argv)

    client = MlflowClient()
    # Champion AND challenger are evaluated on the SAME data. For retraining, this must be
    # RECENT production data: the question is "which model is better on today's flowers?"
    if args.holdout_csv:
        X_test, y_test = load_csv(args.holdout_csv)
        print(f"Evaluation data: {args.holdout_csv} ({len(y_test)} rows)")
    else:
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

`training/summary.py` :

```python
"""Write a Markdown summary of the model registry: shown on the page of a GitHub Actions
run (file $GITHUB_STEP_SUMMARY), or printed when run locally."""
import os

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

MODEL_NAME = "iris-classifier"


def main():
    client = MlflowClient()
    lines = ["## Model registry: iris-classifier", "",
             "| Alias | Version | Algorithm | Data | Test accuracy | Status |", "|---|---|---|---|---|---|"]
    for alias in ("champion", "challenger", "previous"):
        try:
            version = client.get_model_version_by_alias(MODEL_NAME, alias)
        except MlflowException:
            continue
        run = client.get_run(version.run_id)
        accuracy = run.data.metrics.get("test_accuracy")
        lines.append(f"| {alias} | {version.version} | {run.data.params.get('model_type')} | "
                     f"{run.data.params.get('data_source', 'iris')} | "
                     f"{accuracy:.3f} | {version.tags.get('validation_status', '')} |")
    text = "\n".join(lines) + "\n"
    target = os.getenv("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)
    print(text)


if __name__ == "__main__":
    main()
```

`training/tests/test_production_data.py` :

```python
"""Retraining on labelled production data: dataset checks, split, train on CSV,
quality gate on RECENT data. Temporary MLflow (SQLite), no server needed."""
import csv
import random
from pathlib import Path

import mlflow
import pytest
from mlflow import MlflowClient

import prepare_data
import promote
import train

IRIS = Path(__file__).resolve().parents[2] / "tests" / "iris.csv"


@pytest.fixture(autouse=True)
def local_mlflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)


def production_rows(n=200, shift=True, seed=0):
    """Labelled 'new supplier' flowers: petals +1.2 / +0.5 cm, same species."""
    rng = random.Random(seed)
    flowers = list(csv.DictReader(open(IRIS, encoding="utf-8")))
    rows = []
    for _ in range(n):
        flower = rng.choice(flowers)
        row = {name: float(flower[name]) + rng.gauss(0, 0.05) for name in prepare_data.FEATURES}
        if shift:
            row["petal_length"] += 1.2
            row["petal_width"] += 0.5
        rows.append({**{k: f"{v:.1f}" for k, v in row.items()}, "label": flower["species"]})
    return rows


def test_check_detects_missing_data():
    rows = production_rows(60)
    problems = prepare_data.check(rows, min_rows=100, min_per_class=15)
    assert any("< minimum 100" in problem for problem in problems)
    assert prepare_data.check(production_rows(200), 100, 15) == []


def test_check_detects_missing_class():
    rows = [row for row in production_rows(300) if row["label"] != "setosa"]
    assert any("class setosa" in problem for problem in prepare_data.check(rows, 100, 15))


def test_split_is_stratified_and_reproducible(tmp_path):
    rows = production_rows(200)
    train_rows, holdout_rows = prepare_data.split(rows, 0.3)
    assert len(train_rows) == 140 and len(holdout_rows) == 60
    assert prepare_data.split(rows, 0.3)[1] == holdout_rows
    prepare_data.write(holdout_rows, tmp_path / "data" / "holdout.csv")
    header = (tmp_path / "data" / "holdout.csv").read_text().splitlines()[0]
    assert header == "sepal_length,sepal_width,petal_length,petal_width,label"


def test_retrained_model_replaces_the_champion_on_drifted_data(tmp_path):
    train.main(["--model", "logreg"])                           # v1: original Iris data
    assert promote.main([]) == 0
    train_rows, holdout_rows = prepare_data.split(production_rows(200), 0.3)
    prepare_data.write(train_rows, tmp_path / "data" / "train.csv")
    prepare_data.write(holdout_rows, tmp_path / "data" / "holdout.csv")
    version = train.main(["--model", "logreg", "--train-csv", "data/train.csv", "--holdout-csv", "data/holdout.csv"])
    assert version == 2
    assert promote.main(["--holdout-csv", "data/holdout.csv"]) == 0   # v2 beats v1 on recent data
    client = MlflowClient()
    assert "champion" in client.get_model_version(train.MODEL_NAME, 2).aliases
    run = client.get_run(client.get_model_version(train.MODEL_NAME, 2).run_id)
    assert run.data.params["data_source"] == "production"
    assert run.data.params["train_rows"] == "140"


def test_train_csv_requires_holdout_csv():
    with pytest.raises(SystemExit):
        train.main(["--train-csv", "data/train.csv"])
```

**🪟 Sur Windows (PowerShell) :**

```powershell
cd training
python -m pytest -q tests/test_production_data.py
$env:APP_URL = "http://localhost:30080"
python prepare_data.py --window 200
Get-Content data\train.csv -TotalCount 4
(Get-Content data\holdout.csv).Count
cd ..
```

**🐧 Sur Ubuntu (bash) :**

```bash
cd training
python -m pytest -q tests/test_production_data.py
export APP_URL="http://$(minikube ip):30080"
python prepare_data.py --window 200
head -4 data/train.csv
wc -l data/holdout.csv
cd ..
```

### Résultats attendus

- `5 passed` : données insuffisantes détectées, classe manquante détectée, séparation stratifiée et reproductible, **modèle réentraîné sur des données dérivées qui remplace le champion**, options cohérentes.
- `prepare_data.py` : `Downloaded 200 labelled rows from …: {...}` (environ 65 par espèce), puis `Wrote data/train.csv (140 rows) and data/holdout.csv (60 rows)`.
- `train.csv` : l'en-tête `sepal_length,sepal_width,petal_length,petal_width,label` puis des fleurs ; `holdout.csv` : 61 lignes (en-tête + 60).
- Le dossier `training/data/` est ignoré par Git.

### Pourquoi est-ce important ?

C'est le cœur méthodologique de l'entraînement continu : **sur quelles données réentraîner, et sur quelles données décider**. Un pipeline automatique qui évaluerait sur de vieilles données confirmerait toujours l'ancien modèle ; un pipeline sans contrôle de quantité réentraînerait sur trois exemples.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `NOT ENOUGH LABELLED DATA` | Moins de 100 étiquettes ou d'une espèce | Relancez la Tâche 2 (`--feedback-rate 0.5`) |
| `URLError` / `Connection refused` | `APP_URL` absente ou fausse | Définissez `APP_URL` dans ce terminal |
| `ValueError: The least populated class in y has only 1 member` | Une espèce quasi absente (contrôle désactivé) | Ne baissez pas `--min-per-class` en dessous de 15 |
| `--train-csv and --holdout-csv must be given together` | Une seule option donnée | Donnez les deux |

---

## Tâche 4. Le pipeline d'entraînement continu, déclenché à la main

### Objectif

Simuler l'arrivée du nouveau fournisseur, constater la dérive et la baisse de précision, puis lancer **à la main** le workflow `Continuous training` et observer la correction.

### Explication du concept

Le workflow `continuous-training.yml` enchaîne, sur le runner de votre PC :

| Étape | Garde-fou | En cas d'échec |
|---|---|---|
| `prepare_data.py` | Assez de données étiquetées | Arrêt, production inchangée |
| `train.py --train-csv …` | — | Arrêt, production inchangée |
| `promote.py --holdout-csv …` | Challenger ≥ 0,9 **et** ≥ champion, sur les données récentes | Arrêt, production inchangée |
| `rollout restart` + `rollout status` | Pods prêts | Retour arrière du modèle |
| `smoke_test.py` | Application fonctionnelle | Retour arrière du modèle |
| `summary.py` | — (toujours exécuté) | Résumé sur la page de l'exécution |

Il a la même file d'attente (`concurrency: local-cluster`) que `ci-cd.yml` et `model-release.yml` : jamais deux opérations sur le cluster en même temps. L'entrée `reason` apparaît dans le **titre** de l'exécution (`run-name`) : on saura toujours pourquoi un modèle a changé.

Le moniteur de dérive relit le champion toutes les 30 secondes : dès que v2 est promu, sa **référence** devient le jeu d'entraînement de v2, sans aucune action de votre part.

### Instructions pas à pas

1. Lire `.github/workflows/continuous-training.yml`.
2. Envoyer 400 requêtes du **nouveau fournisseur**, avec 50 % de feedback.
3. Observer Grafana et Prometheus (**Alerts**) jusqu'à ce que `IrisDataDrift` et `IrisLowAccuracy` soient **firing**.
4. Sur GitHub : **Actions → Continuous training → Run workflow**, raison `manual: new supplier`, laisser les autres valeurs.
5. Suivre l'exécution (et le terminal du runner), puis vérifier le résultat.
6. Envoyer de nouveau 200 requêtes du nouveau fournisseur : la précision doit être revenue.

### Commandes

`.github/workflows/continuous-training.yml` :

```yaml
# CONTINUOUS TRAINING: retrain on RECENT LABELLED production data, then promote only if
# the new model beats the champion ON THAT RECENT DATA.
# Started by the retrain trigger (Alertmanager -> webhook -> GitHub API), or by hand.
name: Continuous training
run-name: "Continuous training (${{ inputs.reason }})"

on:
  workflow_dispatch:
    inputs:
      reason:
        description: Why (filled automatically by the retrain trigger)
        type: string
        default: manual
      model:
        description: Algorithm
        type: choice
        options: [logreg, rf]
        default: logreg
      window:
        description: Most recent labelled rows used
        type: number
        default: 200
      min_accuracy:
        description: Minimum accuracy on the recent holdout data
        type: number
        default: 0.9

permissions:
  contents: read

jobs:
  retrain:
    runs-on: [self-hosted, iris-lab]
    concurrency:
      group: local-cluster                # never two trainings/deployments at the same time
      cancel-in-progress: false
    env:
      MLFLOW_TRACKING_URI: ${{ vars.MLFLOW_TRACKING_URI }}
      APP_URL: ${{ vars.APP_URL }}
      BASE_URL: ${{ vars.APP_URL }}
      MLFLOW_DISABLE_TELEMETRY: "true"
      MLFLOW_DISABLE_AGENT_HINT: "1"
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          python-version: "3.12"
          activate-environment: true

      - name: Install training dependencies
        run: uv pip install -r training/requirements.txt

      - name: Build the dataset from labelled production data (guardrail - enough data)
        working-directory: training
        run: python prepare_data.py --window ${{ inputs.window }} --min-rows 100 --min-per-class 15

      - name: Train and register (alias challenger)
        working-directory: training
        run: python train.py --model ${{ inputs.model }} --train-csv data/train.csv --holdout-csv data/holdout.csv

      - name: Quality gate on recent data (challenger -> champion)
        id: gate
        working-directory: training
        run: python promote.py --min-accuracy ${{ inputs.min_accuracy }} --holdout-csv data/holdout.csv

      - name: Restart the model service (loads the new champion)
        run: kubectl -n iris rollout restart deployment/model-service

      - name: Wait for the new pods
        run: kubectl -n iris rollout status deployment/model-service --timeout=300s

      - name: Smoke test
        run: python tests/smoke_test.py

      - name: Model rollback (only if a step after the gate failed)
        if: failure() && steps.gate.outcome == 'success'
        working-directory: training
        run: python rollback.py

      - name: Restart the model service after rollback
        if: failure() && steps.gate.outcome == 'success'
        run: kubectl -n iris rollout restart deployment/model-service

      - name: Summary
        if: always()
        working-directory: training
        run: python summary.py
```

**🪟 Sur Windows (PowerShell) :**

```powershell
python tests/traffic.py --mode drift --count 400 --feedback-rate 0.5
Start-Process http://localhost:30900/alerts
# ... Run workflow sur GitHub, attendre la fin ...
$health = "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
kubectl -n iris exec deploy/backend -- python -c $health
Invoke-RestMethod http://localhost:30800/health
python tests/traffic.py --mode drift --count 200 --feedback-rate 0.5
```

**🐧 Sur Ubuntu (bash) :**

```bash
python tests/traffic.py --mode drift --count 400 --feedback-rate 0.5
xdg-open "http://$(minikube ip):30900/alerts"
# ... Run workflow sur GitHub, attendre la fin ...
kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
curl -s "http://$(minikube ip):30800/health"; echo
python tests/traffic.py --mode drift --count 200 --feedback-rate 0.5
```

### Résultats attendus

- Trafic du nouveau fournisseur : `observed accuracy` d'environ **70 %**, presque plus de `versicolor` prédites.
- Grafana : précision sous la ligne rouge, **Dérive détectée : OUI**. Prometheus : `IrisDataDrift` et `IrisLowAccuracy` **firing** (après 2 à 3 minutes).
- Le workflow, titre `Continuous training (manual: new supplier)` :
  - `Downloaded 200 labelled rows …` puis `Wrote data/train.csv (140 rows) and data/holdout.csv (60 rows)` ;
  - `Registered iris-classifier version 2 with alias 'challenger'` ;
  - `Evaluation data: data/holdout.csv (60 rows)`, `Challenger: version 2, accuracy 0.98` environ, `Champion: version 1, accuracy 0.73` environ, `APPROVED: version 2 is now 'champion'` ;
  - redémarrage, smoke test `ALL TESTS PASSED` ;
  - le résumé : `champion | 2 | LogisticRegression | production`, `previous | 1 | … | iris`.
- `/health` du service modèle : `"model_version": "2"`. `/health` du moniteur : `"reference_model_version": "2"`.
- Nouveau trafic du nouveau fournisseur : `observed accuracy` d'environ **97 %**. Grafana : la précision remonte (la courbe sur 10 minutes met quelques minutes à remonter), **Dérive détectée : NON**. Les alertes se résolvent.

### Pourquoi est-ce important ?

Vous venez de faire, avec un seul bouton, ce qui demandait plusieurs scripts et décisions à l'Atelier 08 : diagnostic chiffré, données adaptées, entraînement, comparaison loyale, déploiement sans coupure et vérification. Avant d'automatiser une procédure, on vérifie qu'elle fonctionne quand on la lance à la main.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Le job reste `Queued` | Runner arrêté, ou sans le label `iris-lab` | Relancez `run.cmd` / `run.sh` ; vérifiez les labels |
| `prepare_data` : `NOT ENOUGH LABELLED DATA` | Feedback insuffisant | Relancez `traffic.py … --feedback-rate 0.5` |
| `prepare_data` : `Connection refused` | Variable `APP_URL` du dépôt | 🪟 `http://localhost:30080` · 🐧 `http://<IP minikube>:30080` |
| `REJECTED` alors que la précision était mauvaise | Fenêtre de 200 lignes encore dominée par les anciennes données | Envoyez davantage de trafic étiqueté du nouveau fournisseur, puis relancez |
| La précision dans Grafana reste basse | Fenêtre de 10 minutes | Patientez : les anciennes étiquettes sortent progressivement de la fenêtre |

---

## Tâche 5. Alertmanager et le déclencheur en mode simulation

### Objectif

Comprendre comment une alerte devient une notification, puis une décision, en observant le déclencheur qui fonctionne depuis la Tâche 1 en **mode simulation**.

### Explication du concept

**Prometheus** évalue les règles ; **Alertmanager** décide quoi faire des alertes actives :

- il les **groupe** par nom (`group_by: [alertname]`) : les deux alertes `IrisFeatureDrift` (une par variable) forment une seule notification ;
- il attend `group_wait: 30s` avant d'envoyer un nouveau groupe (pour rassembler les alertes simultanées) ;
- il **répète** une alerte toujours active toutes les heures (`repeat_interval: 1h`) ;
- il prévient aussi quand l'alerte est **résolue** (`send_resolved: true`).

Le **déclencheur** (`retrain-trigger`) reçoit ces notifications (webhook) et décide, dans cet ordre :

| Décision | Condition |
|---|---|
| `ignore` | Aucune alerte **active** (`firing`) de la **liste blanche** (`IrisDataDrift`, `IrisLowAccuracy`) |
| `cooldown` | Un réentraînement a été lancé il y a moins de 30 minutes |
| `dry_run` | Mode simulation : décision journalisée, **aucun appel** à GitHub |
| `triggered` | Appel de l'API GitHub réussi (adresse de l'exécution dans `detail`) |
| `error` | Appel refusé ou injoignable ; le délai minimal ne démarre **pas** (on pourra réessayer) |

Le délai minimal est essentiel : `IrisDataDrift` et `IrisLowAccuracy` arrivent dans deux notifications séparées, à quelques secondes d'intervalle. Sans lui, la même dérive lancerait deux entraînements. Il est gardé en mémoire : le déclencheur doit avoir **une seule copie** (`replicas: 1`).

### Instructions pas à pas

1. Lire `config/alertmanager.yml`, `30-alertmanager.yaml`, `40-retrain-trigger.yaml`, `app/retrain-trigger/app/trigger.py`, `main.py` et les tests.
2. Ouvrir Alertmanager (port 30903) : les alertes de la Tâche 4 y sont (ou y ont été) groupées.
3. Lire l'historique du déclencheur : il a **déjà** pris des décisions pendant la Tâche 4.
4. Injecter une fausse alerte `IrisHighLatency` (hors liste blanche) puis une fausse `IrisDataDrift`, et lire les décisions.

### Commandes

`k8s-monitoring/config/alertmanager.yml` :

```yaml
# Alertmanager: receives the alerts from Prometheus, groups them, and NOTIFIES.
# Here every alert goes to the "retrain-trigger" webhook; the trigger decides
# (allow-list, cooldown, dry run) whether a retraining is started.
route:
  receiver: retrain-trigger
  group_by: [alertname]
  group_wait: 30s          # wait a little to group alerts that fire together
  group_interval: 2m       # new alerts in an existing group: notify after 2 min
  repeat_interval: 1h      # an alert still firing is sent again every hour

receivers:
  - name: retrain-trigger
    webhook_configs:
      - url: http://retrain-trigger:8000/alertmanager
        send_resolved: true
```

Ajout dans `k8s-monitoring/config/prometheus.yml` :

```yaml
# Where to SEND the alerts (Atelier 09): Alertmanager notifies the retrain trigger.
alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
```

`k8s-monitoring/30-alertmanager.yaml` :

```yaml
# Alertmanager: notification of the alerts evaluated by Prometheus.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: alertmanager
  labels:
    app: alertmanager
spec:
  replicas: 1
  selector:
    matchLabels:
      app: alertmanager
  template:
    metadata:
      labels:
        app: alertmanager
    spec:
      containers:
        - name: alertmanager
          image: prom/alertmanager:v0.35.1
          args:
            - --config.file=/etc/alertmanager/alertmanager.yml
            - --storage.path=/alertmanager
          ports:
            - name: http
              containerPort: 9093
          volumeMounts:
            - name: config
              mountPath: /etc/alertmanager
              readOnly: true
            - name: data
              mountPath: /alertmanager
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
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
      volumes:
        - name: config
          configMap:
            name: alertmanager-config
        - name: data
          emptyDir: {}
---
# NodePort 30903: Alertmanager UI and API from your PC.
apiVersion: v1
kind: Service
metadata:
  name: alertmanager
  labels:
    app: alertmanager
spec:
  type: NodePort
  selector:
    app: alertmanager
  ports:
    - name: http
      port: 9093
      targetPort: http
      nodePort: 30903
```

`k8s-monitoring/40-retrain-trigger.yaml` :

```yaml
# Retrain trigger: Alertmanager webhook -> guardrails -> GitHub Actions workflow_dispatch.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: retrain-trigger
  labels:
    app: retrain-trigger
spec:
  replicas: 1                      # ONE instance: the cooldown is kept in memory
  selector:
    matchLabels:
      app: retrain-trigger
  template:
    metadata:
      labels:
        app: retrain-trigger
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/path: /metrics
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: retrain-trigger
          image: iris-retrain-trigger:local
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8000
          envFrom:
            - secretRef:
                name: github-secret        # GITHUB_TOKEN, GITHUB_REPOSITORY
            - configMapRef:
                name: trigger-config       # allow-list, cooldown, DRY_RUN, workflow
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
          resources:
            requests:
              cpu: 20m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: retrain-trigger
  labels:
    app: retrain-trigger
spec:
  type: NodePort
  selector:
    app: retrain-trigger
  ports:
    - name: http
      port: 8000
      targetPort: http
      nodePort: 30810
```

`k8s-monitoring/kustomization.yaml` :

```yaml
# Observability: Prometheus (metrics + alert rules), Grafana (dashboards),
# Alertmanager (notifications) and the retrain trigger (Atelier 09).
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
  - 30-alertmanager.yaml
  - 40-retrain-trigger.yaml

secretGenerator:
  - name: grafana-secret
    envs:
      - grafana.env
  - name: github-secret            # fine-grained token of the repository (NOT committed)
    envs:
      - github.env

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
  - name: alertmanager-config
    files:
      - config/alertmanager.yml
  - name: trigger-config
    literals:
      - TRIGGER_ALERTS=IrisDataDrift,IrisLowAccuracy
      - COOLDOWN_SECONDS=1800          # at most one retraining every 30 minutes
      - DRY_RUN=true                   # Tâche 5: true (simulation); Tâche 6: false
      - WORKFLOW_FILE=continuous-training.yml
      - GIT_REF=main

images:
  - name: iris-retrain-trigger
    newTag: local
```

`app/retrain-trigger/app/trigger.py` :

```python
"""Decision logic of the retrain trigger (pure functions: easy to test) + GitHub call.

Guardrails, in this order:
  1. only FIRING alerts whose name is in the allow-list (TRIGGER_ALERTS) can trigger;
  2. COOLDOWN: at most one retraining every COOLDOWN_SECONDS (an alert that stays firing
     is sent again by Alertmanager: it must not start a retraining each time);
  3. DRY_RUN: decide and log, but call nothing (to test the chain safely).
The workflow itself adds the other guardrails: enough labelled data, quality gate, smoke test.
"""
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Config:
    repository: str = ""
    token: str = ""
    workflow: str = "continuous-training.yml"
    ref: str = "main"
    trigger_alerts: tuple = ("IrisDataDrift", "IrisLowAccuracy")
    cooldown_seconds: float = 1800
    dry_run: bool = True
    inputs: dict = field(default_factory=lambda: {"model": "logreg"})

    @classmethod
    def from_env(cls):
        alerts = os.getenv("TRIGGER_ALERTS", "IrisDataDrift,IrisLowAccuracy")
        return cls(
            repository=os.getenv("GITHUB_REPOSITORY", ""),
            token=os.getenv("GITHUB_TOKEN", ""),
            workflow=os.getenv("WORKFLOW_FILE", "continuous-training.yml"),
            ref=os.getenv("GIT_REF", "main"),
            trigger_alerts=tuple(name.strip() for name in alerts.split(",") if name.strip()),
            cooldown_seconds=float(os.getenv("COOLDOWN_SECONDS", "1800")),
            dry_run=os.getenv("DRY_RUN", "true").lower() != "false",
        )


def decide(payload, now, last_trigger, config):
    """Return {"action": ignore|cooldown|dry_run|trigger, "reason": ..., "alerts": [...]}."""
    alerts = payload.get("alerts", []) if isinstance(payload, dict) else []
    firing = sorted({alert.get("labels", {}).get("alertname", "")
                     for alert in alerts
                     if alert.get("status") == "firing"
                     and alert.get("labels", {}).get("alertname") in config.trigger_alerts})
    received = sorted({f"{a.get('labels', {}).get('alertname', '?')}:{a.get('status', '?')}" for a in alerts})
    if not firing:
        return {"action": "ignore", "reason": "no firing alert from the allow-list", "alerts": received}
    if last_trigger is not None and now - last_trigger < config.cooldown_seconds:
        remaining = int(config.cooldown_seconds - (now - last_trigger))
        return {"action": "cooldown", "reason": f"last retraining too recent ({remaining} s left)", "alerts": firing}
    if config.dry_run:
        return {"action": "dry_run", "reason": "DRY_RUN=true: the workflow is NOT started", "alerts": firing}
    return {"action": "trigger", "reason": "alert:" + ",".join(firing), "alerts": firing}


def dispatch_workflow(config, reason):
    """Start the GitHub Actions workflow (workflow_dispatch). Return (ok, detail)."""
    url = f"https://api.github.com/repos/{config.repository}/actions/workflows/{config.workflow}/dispatches"
    body = {"ref": config.ref, "inputs": {**config.inputs, "reason": reason}, "return_run_details": True}
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {config.token}",
        "X-GitHub-Api-Version": "2026-03-10",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            text = response.read().decode() or "{}"
            details = json.loads(text) if response.status == 200 else {}
            return True, details.get("html_url", f"HTTP {response.status}")
    except urllib.error.HTTPError as error:
        return False, f"HTTP {error.code}: {error.read().decode()[:200]}"
    except (urllib.error.URLError, TimeoutError) as error:
        return False, f"{type(error).__name__}: {error}"
```

`app/retrain-trigger/app/main.py` :

```python
"""Retrain trigger: receives the notifications of Alertmanager (webhook) and, when the
guardrails allow it, starts the "continuous-training" workflow on GitHub Actions.

Endpoints:
    POST /alertmanager   webhook called by Alertmanager
    GET  /history        last decisions
    GET  /health  /metrics
"""
import time
from collections import deque

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

from app.trigger import Config, decide, dispatch_workflow

config = Config.from_env()
state = {"last_trigger": None, "history": deque(maxlen=20)}

DECISIONS = Counter("iris_retrain_decisions_total", "Decisions taken for the received alerts", ["action"])
LAST_TRIGGER = Gauge("iris_retrain_last_trigger_timestamp_seconds", "Unix time of the last started retraining")
DRY_RUN = Gauge("iris_retrain_dry_run", "1 if the trigger only simulates (DRY_RUN=true)")
DRY_RUN.set(int(config.dry_run))


def handle(payload, now=None, dispatch=dispatch_workflow):
    now = time.time() if now is None else now
    decision = decide(payload, now, state["last_trigger"], config)
    if decision["action"] == "trigger":
        ok, detail = dispatch(config, decision["reason"])
        decision["action"] = "triggered" if ok else "error"
        decision["detail"] = detail
        if ok:
            state["last_trigger"] = now
            LAST_TRIGGER.set(now)
    DECISIONS.labels(decision["action"]).inc()
    decision["time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now))
    state["history"].appendleft(decision)
    print(f"[trigger] {decision}", flush=True)
    return decision


app = FastAPI(title="Iris retrain trigger", version="1.0.0")


@app.post("/alertmanager")
async def alertmanager(request: Request):
    return handle(await request.json())


@app.get("/history")
def history():
    return {"dry_run": config.dry_run, "cooldown_seconds": config.cooldown_seconds,
            "trigger_alerts": list(config.trigger_alerts), "decisions": list(state["history"])}


@app.get("/health")
def health():
    return {"status": "ok", "repository": config.repository, "workflow": config.workflow,
            "dry_run": config.dry_run, "token_configured": bool(config.token)}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
```

`app/retrain-trigger/tests/test_trigger.py` :

```python
"""Guardrails of the retrain trigger.  Run from app/retrain-trigger:  python -m pytest -q"""
import pytest

from app import main
from app.trigger import Config, decide


def alert(name, status="firing"):
    return {"status": status, "labels": {"alertname": name}}


def payload(*alerts):
    return {"version": "4", "status": "firing", "alerts": list(alerts)}


LIVE = Config(repository="me/repo", token="t", cooldown_seconds=1800, dry_run=False)


def test_ignores_alerts_outside_the_allow_list():
    assert decide(payload(alert("IrisHighLatency")), 1000, None, LIVE)["action"] == "ignore"


def test_ignores_resolved_alerts():
    assert decide(payload(alert("IrisDataDrift", "resolved")), 1000, None, LIVE)["action"] == "ignore"


def test_triggers_on_drift():
    decision = decide(payload(alert("IrisDataDrift"), alert("IrisHighLatency")), 1000, None, LIVE)
    assert decision == {"action": "trigger", "reason": "alert:IrisDataDrift", "alerts": ["IrisDataDrift"]}


def test_cooldown_blocks_a_second_trigger():
    assert decide(payload(alert("IrisLowAccuracy")), 1000 + 600, 1000, LIVE)["action"] == "cooldown"
    assert decide(payload(alert("IrisLowAccuracy")), 1000 + 1801, 1000, LIVE)["action"] == "trigger"


def test_dry_run_never_triggers():
    dry = Config(repository="me/repo", token="t", dry_run=True)
    assert decide(payload(alert("IrisDataDrift")), 1000, None, dry)["action"] == "dry_run"


@pytest.fixture()
def live_service(monkeypatch):
    monkeypatch.setattr(main, "config", LIVE)
    monkeypatch.setattr(main, "state", {"last_trigger": None, "history": main.deque(maxlen=20)})


def test_handle_calls_github_once_then_cooldown(live_service):
    calls = []

    def fake_dispatch(config, reason):
        calls.append(reason)
        return True, "https://github.com/me/repo/actions/runs/1"

    first = main.handle(payload(alert("IrisDataDrift")), now=1000, dispatch=fake_dispatch)
    second = main.handle(payload(alert("IrisDataDrift")), now=1300, dispatch=fake_dispatch)
    assert first["action"] == "triggered" and second["action"] == "cooldown"
    assert calls == ["alert:IrisDataDrift"]


def test_failed_call_does_not_start_the_cooldown(live_service):
    main.handle(payload(alert("IrisDataDrift")), now=1000, dispatch=lambda c, r: (False, "HTTP 401"))
    assert main.state["last_trigger"] is None
    retry = main.handle(payload(alert("IrisDataDrift")), now=1060, dispatch=lambda c, r: (True, "ok"))
    assert retry["action"] == "triggered"
```

**🪟 Sur Windows (PowerShell) :**

```powershell
Start-Process http://localhost:30903
(Invoke-RestMethod http://localhost:30810/history).decisions | Format-Table time, action, alerts, reason -AutoSize

$fake = '[{"labels": {"alertname": "IrisHighLatency", "severity": "warning", "source": "manual-test"}}]'
Invoke-RestMethod -Method Post -Uri http://localhost:30903/api/v2/alerts -ContentType "application/json" -Body $fake
$fake = '[{"labels": {"alertname": "IrisDataDrift", "severity": "critical", "source": "manual-test"}}]'
Invoke-RestMethod -Method Post -Uri http://localhost:30903/api/v2/alerts -ContentType "application/json" -Body $fake
Start-Sleep -Seconds 45
(Invoke-RestMethod http://localhost:30810/history).decisions | Select-Object -First 3 | Format-Table time, action, alerts, reason -AutoSize
kubectl -n monitoring logs deploy/retrain-trigger --tail 5
```

**🐧 Sur Ubuntu (bash) :**

```bash
AM="http://$(minikube ip):30903"; TRIGGER="http://$(minikube ip):30810"
xdg-open "$AM"
curl -s "$TRIGGER/history" | python -m json.tool | head -40

curl -s -X POST "$AM/api/v2/alerts" -H "Content-Type: application/json" \
  -d '[{"labels": {"alertname": "IrisHighLatency", "severity": "warning", "source": "manual-test"}}]'
curl -s -X POST "$AM/api/v2/alerts" -H "Content-Type: application/json" \
  -d '[{"labels": {"alertname": "IrisDataDrift", "severity": "critical", "source": "manual-test"}}]'
sleep 45
curl -s "$TRIGGER/history" | python -c "
import json, sys
for d in json.load(sys.stdin)['decisions'][:3]:
    print(d['time'], d['action'], d['alerts'], d['reason'])"
kubectl -n monitoring logs deploy/retrain-trigger --tail 5
```

### Résultats attendus

- Tests du déclencheur : `7 passed` (liste blanche, alertes résolues ignorées, déclenchement, délai minimal, simulation, un seul appel puis délai, échec sans délai).
- Alertmanager : les groupes `IrisDataDrift`, `IrisLowAccuracy`, `IrisFeatureDrift` de la Tâche 4 (s'ils sont encore actifs), puis les fausses alertes avec le label `source="manual-test"`.
- Historique avant injection : des décisions `dry_run` (`IrisDataDrift`, `IrisLowAccuracy`) datées de la Tâche 4, puis des `ignore` lors des notifications de résolution (`IrisDataDrift:resolved`).
- Après injection (environ 30 s, `group_wait`) : `ignore` pour `IrisHighLatency:firing` (hors liste blanche) et `dry_run` pour `IrisDataDrift` : `DRY_RUN=true: the workflow is NOT started`.
- Aucun nouveau workflow n'apparaît sur GitHub.

### Pourquoi est-ce important ?

Le mode simulation permet d'observer ce que l'automatisation **aurait fait** sur des alertes réelles, sans risque. C'est la bonne pratique avant d'activer toute action automatique sur la production : on vérifie la fréquence et la pertinence des décisions, puis on active.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Historique vide | Aucune alerte depuis le démarrage du déclencheur, ou pod redémarré (l'historique est en mémoire) | Injectez une fausse alerte |
| Alertmanager sans alerte | Prometheus n'envoie pas | Ouvrez `http://<adresse>:30900/api/v1/alertmanagers` : `alertmanager:9093` doit être dans `activeAlertmanagers` ; sinon lisez les journaux de Prometheus |
| Rien n'arrive au déclencheur | Adresse du webhook | `config/alertmanager.yml` : `http://retrain-trigger:8000/alertmanager` |
| Les fausses alertes disparaissent seules | Sans date de fin, Alertmanager les résout après 5 minutes | Normal |

---

## Tâche 6. Boucler la boucle : réentraînement automatique

### Objectif

Donner au déclencheur un jeton limité, désactiver la simulation, et observer une correction **entièrement automatique** : retour du fournisseur d'origine → alerte → workflow → v3 → résolution.

### Explication du concept

Le **jeton à granularité fine** est la clé du déclencheur. Il doit être aussi limité que possible :

- **un seul dépôt** : `mlops-ct-lab` ;
- **une seule permission** : *Actions : Read and write* (démarrer un workflow) ; aucun accès au code ;
- **une durée courte** (7 jours pour l'atelier).

Même si ce jeton fuitait, il ne permettrait que de lancer des workflows existants, qui gardent toutes leurs protections (données suffisantes, barrière de qualité, smoke test).

Scénario : le **fournisseur d'origine revient**. Pour le modèle v2 (entraîné sur les grandes fleurs), les fleurs normales sont une dérive : précision d'environ 70 %. Personne ne clique sur rien.

### Instructions pas à pas

1. Créer le jeton : **GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token** : nom `retrain-trigger`, expiration 7 jours, **Repository access : Only select repositories → mlops-ct-lab**, **Permissions → Repository permissions → Actions : Read and write**. Copiez-le.
2. Le mettre dans `k8s-monitoring/github.env` avec `GITHUB_REPOSITORY=<votre-login>/mlops-ct-lab`.
3. Dans `k8s-monitoring/kustomization.yaml`, passer `DRY_RUN=true` à `DRY_RUN=false`, puis redéployer.
4. Envoyer 400 requêtes **normales** avec 50 % de feedback, puis **ne rien faire** : observer Grafana, Alertmanager, l'historique du déclencheur, l'onglet **Actions** de GitHub.
5. À la fin du workflow, vérifier v3, et mesurer le délai total entre le début du trafic et le retour de la précision.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
code k8s-monitoring\github.env                     # GITHUB_TOKEN=github_pat_... et GITHUB_REPOSITORY=<login>/mlops-ct-lab
code k8s-monitoring\kustomization.yaml             # DRY_RUN=false
.\scripts\deploy-monitoring.ps1
Invoke-RestMethod http://localhost:30810/health

Get-Date -Format HH:mm:ss
python tests/traffic.py --mode normal --count 400 --feedback-rate 0.5
# Attendre (5 à 10 minutes) en observant Grafana, http://localhost:30903 et l'onglet Actions
(Invoke-RestMethod http://localhost:30810/history).decisions | Format-Table time, action, alerts, detail -AutoSize
kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
python tests/traffic.py --mode normal --count 200 --feedback-rate 0.5
Get-Date -Format HH:mm:ss
```

**🐧 Sur Ubuntu (bash) :**

```bash
code k8s-monitoring/github.env                     # GITHUB_TOKEN=github_pat_... et GITHUB_REPOSITORY=<login>/mlops-ct-lab
code k8s-monitoring/kustomization.yaml             # DRY_RUN=false
./scripts/deploy-monitoring.sh
TRIGGER="http://$(minikube ip):30810"
curl -s "$TRIGGER/health"; echo

date +%T
python tests/traffic.py --mode normal --count 400 --feedback-rate 0.5
# Attendre (5 à 10 minutes) en observant Grafana, http://<IP minikube>:30903 et l'onglet Actions
curl -s "$TRIGGER/history" | python -c "
import json, sys
for d in json.load(sys.stdin)['decisions'][:6]:
    print(d['time'], d['action'], d['alerts'], d.get('detail', ''))"
kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
python tests/traffic.py --mode normal --count 200 --feedback-rate 0.5
date +%T
```

### Résultats attendus

- `/health` du déclencheur : `"dry_run": false`, `"token_configured": true`.
- Trafic normal sur v2 : `observed accuracy` d'environ **70 %**, presque plus de `virginica` prédites.
- Après 2 à 3 minutes : `IrisDataDrift` puis `IrisLowAccuracy` **firing** ; dans Alertmanager, deux groupes.
- Historique du déclencheur : `triggered` pour `IrisDataDrift`, avec dans `detail` l'adresse `https://github.com/<login>/mlops-ct-lab/actions/runs/…` ; puis `cooldown` pour `IrisLowAccuracy` (`last retraining too recent`).
- GitHub : une exécution **démarrée par l'API**, titrée `Continuous training (alert:IrisDataDrift)`, verte : `Challenger: version 3, accuracy 0.97` environ contre `Champion: version 2, accuracy 0.72` environ, `APPROVED: version 3 is now 'champion'`.
- `/health` : `"model_version": "3"`. Grafana : le panneau de version passe de `v2` à `v3`, la dérive revient à **NON**, la précision remonte. Les alertes se résolvent (`IrisLowAccuracy` peut rester active jusqu'à 10 minutes, le temps que les mauvaises étiquettes sortent de la fenêtre ; le délai minimal empêche un second entraînement).
- Délai total, du début du trafic à la remontée de la précision : de l'ordre de **8 à 15 minutes**.

### Pourquoi est-ce important ?

C'est la boucle MLOps complète, **sans intervention humaine** : détection (Ateliers 08–09), décision (déclencheur), réentraînement et contrôle (Ateliers 07–09), déploiement sans coupure (Ateliers 06–07). Le délai mesuré est le **temps de rétablissement** du système : il dépend surtout de la vitesse d'arrivée des étiquettes et des durées `for` des alertes.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Historique : `error` avec `HTTP 401` | Jeton faux ou expiré | Nouveau jeton, mettez à jour `github.env`, `deploy-monitoring` |
| `error` avec `HTTP 403` / `Resource not accessible by personal access token` | Jeton sans la permission *Actions : Read and write*, ou pas sur ce dépôt | Modifiez le jeton (dépôt + permission) |
| `error` avec `HTTP 404` | `GITHUB_REPOSITORY` faux, ou workflow absent de `main` | Format `login/mlops-ct-lab` ; poussez `continuous-training.yml` sur `main` |
| `error` avec `HTTP 422` | Entrée inconnue ou branche absente | Vérifiez `GIT_REF=main` et les entrées du workflow |
| Toujours `dry_run` | `DRY_RUN` toujours à `true`, ou ConfigMap non réappliquée | Vérifiez `kustomization.yaml`, relancez `deploy-monitoring` |
| `cooldown` dès la première alerte | Un déclenchement réel a eu lieu il y a moins de 30 minutes | Attendez, ou lancez le workflow à la main |
| Le workflow est `REJECTED` | Fenêtre de 200 étiquettes encore mélangée | Envoyez plus de trafic normal étiqueté et relancez à la main |

---

## Tâche 7. Les garde-fous en action

### Objectif

Vérifier que l'automatisation **refuse** d'agir quand elle ne le doit pas : délai minimal, données insuffisantes, barrière de qualité.

### Explication du concept

Une automatisation qui modifie la production doit être conçue autant pour **ne pas agir** que pour agir. Les garde-fous de la chaîne, du premier au dernier :

| Garde-fou | Où | Ce qu'il empêche |
|---|---|---|
| Durées `for` des alertes et minimum de 20 étiquettes | Prometheus | Réagir à un pic passager ou à une mesure trop bruitée |
| Liste blanche des alertes | Déclencheur | Qu'une alerte de latence ou de disque lance un entraînement |
| Délai minimal (30 min) | Déclencheur | Plusieurs entraînements pour un même problème |
| Simulation (`DRY_RUN`) | Déclencheur | Toute action avant validation par l'équipe |
| Jeton limité | GitHub | Toute autre action que démarrer un workflow de ce dépôt |
| File unique `local-cluster` | Workflows | Deux opérations simultanées sur le cluster |
| Données suffisantes et équilibrées | `prepare_data.py` | Un modèle appris sur trois exemples |
| Barrière sur données récentes | `promote.py` | Un modèle moins bon que le champion |
| Smoke test + retour arrière | Workflow | Une application cassée après le changement |

### Instructions pas à pas

- **A. Délai minimal :** injecter une fausse `IrisDataDrift` (moins de 30 minutes après la Tâche 6) et lire la décision.
- **B. Données insuffisantes :** lancer le workflow à la main avec `window` = **50**.
- **C. Barrière de qualité :** lancer le workflow à la main avec `min_accuracy` = **1.01** (seuil volontairement impossible à atteindre, pour simuler un challenger insuffisant).
- Après B et C, vérifier que la production n'a pas changé (toujours v3).

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
# A
$fake = '[{"labels": {"alertname": "IrisDataDrift", "severity": "critical", "source": "manual-test"}}]'
Invoke-RestMethod -Method Post -Uri http://localhost:30903/api/v2/alerts -ContentType "application/json" -Body $fake
Start-Sleep -Seconds 45
(Invoke-RestMethod http://localhost:30810/history).decisions | Select-Object -First 1 | Format-List time, action, reason

# B et C : Actions -> Continuous training -> Run workflow (window 50, puis min_accuracy 1.01)
kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
```

**🐧 Sur Ubuntu (bash) :**

```bash
# A
curl -s -X POST "http://$(minikube ip):30903/api/v2/alerts" -H "Content-Type: application/json" \
  -d '[{"labels": {"alertname": "IrisDataDrift", "severity": "critical", "source": "manual-test"}}]'
sleep 45
curl -s "http://$(minikube ip):30810/history" | python -c "
import json, sys; d = json.load(sys.stdin)['decisions'][0]; print(d['time'], d['action'], d['reason'])"

# B et C : Actions -> Continuous training -> Run workflow (window 50, puis min_accuracy 1.01)
kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
```

### Résultats attendus

- **A.** `cooldown`, `last retraining too recent (… s left)`. Aucun nouveau workflow. (Si plus de 30 minutes se sont écoulées depuis la Tâche 6, le déclenchement est **réel** : un workflow démarre, et la barrière décide.)
- **B.** L'étape `Build the dataset…` échoue : `Downloaded 50 labelled rows …` puis `NOT ENOUGH LABELLED DATA: 50 labelled rows < minimum 100` (et parfois une espèce sous 15). Toutes les étapes suivantes sont **ignorées**, la version de modèle n'a pas changé ; l'étape `Summary` s'exécute quand même.
- **C.** Un challenger v4 est enregistré, puis `REJECTED: accuracy 0.9… < minimum 1.010` ; le redémarrage n'a pas lieu ; dans MLflow, v4 porte le tag `rejected`.
- Dans tous les cas, `/health` du service modèle affiche toujours `"model_version": "3"`.

### Pourquoi est-ce important ?

La confiance dans une automatisation vient de ses **refus** démontrés autant que de ses succès. Un pipeline d'entraînement continu sans garde-fous peut dégrader la production plus vite qu'un humain ne peut l'arrêter.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| A : `triggered` au lieu de `cooldown` | Plus de 30 minutes depuis la Tâche 6, ou pod du déclencheur redémarré (délai en mémoire) | Comportement attendu dans ce cas ; la barrière protège la production |
| B : le workflow réussit | Plus de 100 étiquettes dans les 50 dernières… impossible | Vérifiez que `window` vaut bien 50 |
| C : `APPROVED` | `min_accuracy` non modifié | Saisissez bien `1.01` dans le formulaire **Run workflow** |

---

## Tâche 8. Bilan de la chaîne MLOps et nettoyage

### Objectif

Relire la chaîne construite au fil des ateliers, remettre le déclencheur en simulation, et nettoyer.

### Explication du concept

| Étape de la chaîne | Atelier | Outil |
|---|---|---|
| Code, environnement, qualité | Jour 3 (Lab 1), 07 | Git, pre-commit, ruff, pytest |
| Données versionnées | Jour 4 (DVC) | DVC |
| Pipeline d'entraînement | Jour 4 (Lab 3), Jour 5 (Airflow) | scikit-learn, Airflow |
| Suivi des expériences, registre | Jour 5 (Lab 5), 07 | MLflow |
| Conteneurisation | 04, 05 | Docker, Docker Compose |
| Orchestration, auto-guérison, mises à jour | 06 | Kubernetes |
| CI/CD, barrière de qualité | 07 | GitHub Actions, ghcr.io |
| Surveillance, dérive, alertes | 08 | Prometheus, Grafana, Evidently |
| Vérité terrain, entraînement continu | **09** | Feedback, Alertmanager, déclencheur, API GitHub |

Dans cette chaîne, plus aucune étape ne dépend d'un geste manuel, mais **chaque étape automatique a un contrôle** et **chaque changement est traçable** : quel commit (image `sha-…`), quel modèle (version MLflow), entraîné sur quelles données (`reference/train.csv`, `data/holdout.csv`), pourquoi (`run-name` du workflow), décidé par quelle règle (historique du déclencheur).

### Instructions pas à pas

1. Remettre `DRY_RUN=true` et redéployer la surveillance.
2. Dans MLflow, ouvrir les versions v1 à v4 et retrouver, pour chacune : `data_source`, `train_rows`, la précision, le tag de validation.
3. Pousser l'état final sur GitHub.
4. Arrêter le runner (Ctrl+C), **révoquer le jeton** (GitHub → **Fine-grained tokens → Delete**), nettoyer le cluster.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
code k8s-monitoring\kustomization.yaml             # DRY_RUN=true
.\scripts\deploy-monitoring.ps1
Start-Process http://localhost:30500/#/models/iris-classifier
python training/summary.py

git add .
git status --short                                  # ni github.env ni training/data/
git commit -m "Atelier 09: declencheur remis en simulation"
git push

kubectl delete namespace monitoring
.\scripts\teardown.ps1 -Purge
kubectl delete namespace mlflow
deactivate
```

**🐧 Sur Ubuntu (bash) :**

```bash
code k8s-monitoring/kustomization.yaml             # DRY_RUN=true
./scripts/deploy-monitoring.sh
xdg-open "http://$(minikube ip):30500/#/models/iris-classifier"
python training/summary.py

git add .
git status --short                                  # ni github.env ni training/data/
git commit -m "Atelier 09: declencheur remis en simulation"
git push

kubectl delete namespace monitoring
./scripts/teardown.sh --purge
kubectl delete namespace mlflow
deactivate
minikube stop
```

### Résultats attendus

- `/health` du déclencheur : `"dry_run": true`.
- MLflow : v1 `data_source=iris` (`previous` ou `approved`), v2 et v3 `data_source=production`, `train_rows=140`, v3 `champion`, v4 `rejected`.
- `summary.py` : tableau avec `champion | 3`, `previous | 2`.
- `git status` ne liste ni `github.env`, ni `training/data/`, ni fichiers `secret.env`.
- Namespaces `monitoring`, `iris`, `mlflow` supprimés ; jeton supprimé sur GitHub.

### Pourquoi est-ce important ?

Une automatisation de production se **désactive** proprement (simulation, révocation des jetons) autant qu'elle s'active. Et la traçabilité de bout en bout est ce qui permet de répondre, des mois plus tard, à la question « pourquoi ce modèle a-t-il pris cette décision ? ».

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `github.env` apparaît dans `git status` | `.gitignore` | Ajoutez `k8s-monitoring/github.env` ; s'il a été commité, **révoquez le jeton immédiatement** |
| `summary.py` : `ConnectionError` | `MLFLOW_TRACKING_URI` non définie dans ce terminal | Redéfinissez-la |

---

## Bilan de l'atelier

### Compétences acquises

- Recueillir la vérité terrain et mesurer la précision réelle d'un modèle en production, avec une alerte robuste au bruit.
- Construire un jeu de réentraînement à partir de données de production étiquetées, avec contrôles de quantité et d'équilibre.
- Comparer challenger et champion sur des données récentes, et comprendre pourquoi l'ancien jeu de test ne convient plus.
- Relier Prometheus, Alertmanager, un webhook et l'API GitHub, avec un jeton à droits minimaux.
- Concevoir et démontrer des garde-fous : liste blanche, délai minimal, simulation, données suffisantes, barrière, smoke test, retour arrière.
- Mesurer le temps de rétablissement d'une boucle d'entraînement continu.

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| `POST /api/feedback {"id", "true_label"}` | Envoyer la vraie espèce d'une prédiction |
| `GET /api/labelled?limit=N` | Exporter les prédictions étiquetées récentes (CSV) |
| `python tests/traffic.py --feedback-rate 0.5` | Simuler des experts qui étiquettent la moitié des prédictions |
| `python prepare_data.py --window 200` | Construire `data/train.csv` et `data/holdout.csv` |
| `python train.py --train-csv … --holdout-csv …` | Entraîner sur les données de production |
| `python promote.py --holdout-csv …` | Barrière de qualité sur données récentes |
| `python summary.py` | Résumé du registre |
| `POST :30903/api/v2/alerts` | Injecter une alerte de test dans Alertmanager |
| `GET :30810/history` | Décisions du déclencheur |
| `DRY_RUN=true/false` (kustomization) | Simulation ou action réelle |

### QCM (10 questions)

**Q1.** Pourquoi la dérive des données ne suffit-elle pas à savoir si le modèle se trompe ?
- A. Elle est toujours fausse
- B. Elle indique que les entrées ont changé, pas si les prédictions sont fausses ; seule la vérité terrain mesure la performance
- C. Prometheus ne sait pas l'afficher
- D. Elle ne concerne que les images

**Q2.** Pourquoi l'alerte `IrisLowAccuracy` exige-t-elle plus de 20 étiquettes sur 10 minutes ?
- A. Pour économiser de la mémoire
- B. Sur très peu d'étiquettes, une seule erreur fait varier fortement la précision : l'alerte serait trop bruitée
- C. GitHub l'impose
- D. Le backend ne stocke que 20 étiquettes

**Q3.** Sur quelles données `promote.py` compare-t-il challenger et champion dans le pipeline d'entraînement continu ?
- A. Le jeu de test Iris d'origine
- B. Le holdout tiré des données étiquetées **récentes** : la question est « lequel est meilleur aujourd'hui ? »
- C. Les données d'entraînement du challenger
- D. Aucune : il fait confiance aux métriques enregistrées

**Q4.** Que fait `prepare_data.py` s'il n'y a que 50 prédictions étiquetées ?
- A. Il entraîne quand même
- B. Il s'arrête avec le code 1 : le workflow s'arrête, la production est inchangée
- C. Il complète avec des données inventées
- D. Il supprime le champion

**Q5.** Quel est le rôle d'Alertmanager ?
- A. Évaluer les règles d'alerte
- B. Recevoir les alertes de Prometheus, les grouper, les répéter et les notifier (ici, par webhook)
- C. Entraîner le modèle
- D. Stocker les métriques

**Q6.** `IrisDataDrift` et `IrisLowAccuracy` arrivent à quelques secondes d'intervalle. Pourquoi un seul entraînement démarre-t-il ?
- A. Alertmanager supprime la seconde
- B. Le délai minimal (*cooldown*) du déclencheur refuse un second réentraînement pendant 30 minutes
- C. GitHub refuse deux workflows
- D. Le runner est occupé

**Q7.** Pourquoi le déclencheur démarre-t-il en mode `DRY_RUN=true` ?
- A. Pour aller plus vite
- B. Pour observer les décisions qu'il aurait prises sur de vraies alertes, sans aucun risque, avant de l'activer
- C. Parce que le jeton n'est pas encore créé
- D. Parce qu'Alertmanager l'exige

**Q8.** Quelles permissions doit avoir le jeton du déclencheur ?
- A. Accès complet à tous les dépôts
- B. Un seul dépôt, permission *Actions : Read and write*, durée courte
- C. Lecture du code uniquement
- D. Administration du compte

**Q9.** Après la promotion de v2, pourquoi l'alerte de dérive disparaît-elle sans redémarrer le moniteur de dérive ?
- A. Le moniteur est désactivé
- B. Le moniteur relit le champion toutes les 30 s et prend comme nouvelle référence les données d'entraînement de v2, qui ressemblent aux données reçues
- C. Prometheus a supprimé la règle
- D. Les données ont été effacées

**Q10.** L'appel à l'API GitHub échoue (`HTTP 401`). Que fait le déclencheur ?
- A. Il réessaie en boucle toutes les secondes
- B. Il note `error` et ne démarre pas le délai minimal : une prochaine notification pourra réessayer
- C. Il démarre le délai minimal de 30 minutes
- D. Il passe en mode simulation définitivement

### Questions de réflexion

1. Dans la plupart des métiers, la vérité terrain arrive tard (jours, mois) et pour une petite partie des prédictions. Comment adapter la boucle (fenêtres plus longues, étiquetage actif des cas incertains, signaux indirects) ?
2. Le réentraînement utilise uniquement les 200 étiquettes les plus récentes. Avantages, risques (oubli des anciennes populations, données biaisées par le modèle lui-même), et alternatives (fenêtre glissante, pondération, mélange avec les données historiques) ?
3. Qu'est-ce qu'une **boucle de rétroaction** dangereuse, où les prédictions du modèle influencent les données qui servent à le réentraîner ? Donnez un exemple dans un autre domaine (recommandation, crédit).
4. Comparez trois déclencheurs de réentraînement : calendrier fixe (chaque nuit), arrivée de nouvelles données, alerte. Lequel choisiriez-vous pour quel cas ?
5. Faut-il toujours une validation humaine avant de remplacer un modèle en production ? Comment la combiner avec l'automatisation (environnement GitHub avec relecteur obligatoire, déploiement canary) ?
6. Comment ajouter le **versionnement des données** (DVC, Jour 4) à ce pipeline, pour pouvoir reconstruire exactement `train.csv` et `holdout.csv` d'une version de modèle ?

### Exercice final : validation humaine et notification

1. Créez un environnement GitHub `production` avec vous-même comme **Required reviewer** et ajoutez `environment: production` au job `retrain` de `continuous-training.yml`. Rejouez la Tâche 6 : le workflow démarre automatiquement, puis **attend votre approbation**. Mesurez le nouveau temps de rétablissement.
2. Ajoutez à `config/alertmanager.yml` une **seconde route** qui envoie les alertes de gravité `critical` vers un second webhook de test (par exemple un service `echo` que vous déployez, ou un service de webhook de test en ligne de votre choix), en plus du déclencheur (`continue: true`).
3. Ajoutez au tableau de bord un panneau **Temps depuis le dernier réentraînement** à partir de `iris_retrain_last_trigger_timestamp_seconds`.
4. **Bonus :** ajoutez au déclencheur un garde-fou **« pas plus de N réentraînements par jour »**, avec son test unitaire.
5. **À rendre :** les fichiers modifiés, une capture d'une exécution en attente d'approbation, et une capture du tableau de bord pendant la boucle automatique.

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | La dérive est un indice sur les entrées ; la vérité terrain mesure la performance. |
| 2 | **B** | Un minimum d'étiquettes rend la mesure statistiquement utilisable. |
| 3 | **B** | Comparer sur des données récentes répond à la vraie question et permet la correction. |
| 4 | **B** | Le code de sortie 1 arrête le job à la première étape. |
| 5 | **B** | Prometheus évalue, Alertmanager notifie. |
| 6 | **B** | Le délai minimal évite plusieurs entraînements pour un même incident. |
| 7 | **B** | La simulation valide le comportement avant toute action réelle. |
| 8 | **B** | Le principe du moindre privilège limite l'impact d'une fuite. |
| 9 | **B** | La référence suit le champion : l'architecture de l'Atelier 08 rend la correction visible automatiquement. |
| 10 | **B** | Un échec ne doit pas bloquer les tentatives suivantes. |

---

## Fin de l'atelier

- [ ] Le dépôt `mlops-ct-lab` est privé ; ni `github.env` ni `training/data/` n'y sont.
- [ ] La précision observée a été mesurée (≈ 97 %, ≈ 70 % pendant la dérive) et `IrisLowAccuracy` est passée **firing**.
- [ ] Le workflow `Continuous training` a été lancé à la main (v2) puis **automatiquement** (v3, titre `alert:IrisDataDrift`).
- [ ] L'historique du déclencheur montre `dry_run`, `ignore`, `triggered` et `cooldown`.
- [ ] Une exécution a été arrêtée par les données insuffisantes et une par la barrière de qualité ; la production n'a pas changé.
- [ ] Le déclencheur est remis en simulation, le jeton est supprimé, le runner arrêté.
- [ ] Les namespaces `monitoring`, `iris` et `mlflow` sont supprimés (🐧 et `minikube stop`).
