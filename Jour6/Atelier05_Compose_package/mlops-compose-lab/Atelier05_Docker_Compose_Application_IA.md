# Atelier 05 – Application d'IA multi-conteneurs avec Docker Compose

> **Cours :** MLOps Fundamentals · **Niveau :** Débutant à intermédiaire · **Durée estimée :** 3 h – 3 h 30
> 
> **Prérequis :** Atelier 04 (image Docker du modèle Iris, `model.pkl`), Docker Desktop fonctionnel et **Python 3.12** sur votre PC (même version que les images ; `scikit-learn==1.6.1` ne s'installe pas facilement sur une version plus récente)
> 
> **Fil rouge :** front-end web → backend Flask → service modèle (`model.pkl`) + base de données PostgreSQL, le tout orchestré par `docker compose`
> 
> **Plateforme :** Windows + Docker Desktop + VS Code + PowerShell (🐧 = Linux/macOS/WSL)
> 
> **Droits d'auteur :** © 2026 Dr. Ing Maher HENI. Tous droits réservés: toute modification, partage de cet atelier doit être sous autorisation écrite par l'auteur.

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Vérifier Docker Compose et comprendre l'architecture](#tâche-1-vérifier-docker-compose-et-comprendre-larchitecture)
- [Tâche 2. Préparer le projet et le service modèle](#tâche-2-préparer-le-projet-et-le-service-modèle)
- [Tâche 3. Écrire le backend Flask avec SQLAlchemy](#tâche-3-écrire-le-backend-flask-avec-sqlalchemy)
- [Tâche 4. Écrire le front-end web](#tâche-4-écrire-le-front-end-web)
- [Tâche 5. Écrire le fichier compose.yaml](#tâche-5-écrire-le-fichier-composeyaml)
- [Tâche 6. Construire et démarrer la pile](#tâche-6-construire-et-démarrer-la-pile)
- [Tâche 7. Tester l'application multi-conteneurs](#tâche-7-tester-lapplication-multi-conteneurs)
- [Tâche 8. Exploiter, mettre à jour et nettoyer](#tâche-8-exploiter-mettre-à-jour-et-nettoyer)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

À l'Atelier 04, vous avez conteneurisé **un** service : l'API du modèle. Une vraie application d'IA en comporte plusieurs : une interface pour les utilisateurs, une logique métier, le modèle, une base de données pour garder l'historique. Lancer chacun avec un `docker run` séparé, dans le bon ordre, avec les bons réseaux et les bonnes variables, devient vite ingérable. **Docker Compose** décrit toute l'application dans **un seul fichier** (`compose.yaml`) et la démarre, la teste et l'arrête avec **une seule commande**.

### Architecture (votre schéma)

L'application suit le schéma à quatre conteneurs : C1 (front-end), C2 (backend), C3 (modèle `.pkl`), C4 (base de données). Les flèches sont à double sens : chaque échange est une requête suivie d'une réponse.

```mermaid
flowchart LR
    U["Navigateur<br/>localhost:8080"] --> C1
    subgraph COMPOSE["docker compose - réseau iris-app_default"]
        C1["C1 - frontend<br/>nginx : page web + proxy /api"]
        C2["C2 - backend<br/>Flask + SQLAlchemy"]
        C3["C3 - model-service<br/>FastAPI + model.pkl"]
        C4[("C4 - db<br/>PostgreSQL + volume pgdata")]
        C1 <-- "HTTP /api/*" --> C2
        C2 <-- "POST /predict" --> C3
        C2 <-- "SQL" --> C4
    end
```

| Conteneur | Service Compose | Rôle | Technologie | Port exposé à votre PC |
|---|---|---|---|---|
| **C1** | `frontend` | Page web pour tester le modèle ; relaie `/api/*` vers le backend | nginx + HTML/JavaScript | **8080** |
| **C2** | `backend` | Valide les requêtes, appelle le modèle, enregistre l'historique | Flask + SQLAlchemy + gunicorn | 5001 (pour les tests) |
| **C3** | `model-service` | Charge `model.pkl` et prédit (Atelier 04) | FastAPI + scikit-learn | aucun (réseau interne) |
| **C4** | `db` | Stocke les prédictions | PostgreSQL 16 | aucun (réseau interne) |

**Choix de sécurité :** le modèle et la base ne sont **pas** publiés sur votre PC ; seuls le front-end (et, pour les tests, le backend) le sont. Ils ne sont joignables que par les autres conteneurs.

### Vocabulaire Docker Compose

| Terme | Définition simple |
|---|---|
| **Service** | Une brique de l'application, décrite dans `compose.yaml` (`frontend`, `backend`…). Un service donne un ou plusieurs conteneurs |
| **Projet** | L'ensemble des services (ici `iris-app`, d'après la clé `name:`) |
| **Réseau** | Compose crée un réseau privé ; les services s'y joignent **par leur nom** (`http://model-service:8000`) |
| **Volume** | Stockage qui survit à la suppression des conteneurs (ici `pgdata` pour la base) |
| **`depends_on` + `healthcheck`** | Contrôle de l'**ordre de démarrage** : attendre qu'un service soit réellement *healthy*, pas seulement lancé |
| **`.env`** | Fichier de variables (identifiants de la base) lu automatiquement par Compose, **non versionné** |

### Déroulement d'une prédiction

```mermaid
sequenceDiagram
    participant N as Navigateur
    participant F as C1 frontend
    participant B as C2 backend
    participant M as C3 model-service
    participant D as C4 db
    N->>F: POST /api/predict
    F->>B: proxy vers backend:5000
    B->>B: valider les 4 mesures
    B->>M: POST /predict
    M-->>B: espèce + probabilités
    B->>D: INSERT dans predictions
    D-->>B: ok
    B-->>F: 201 + résultat
    F-->>N: résultat et historique mis à jour
```

### Objectifs pédagogiques

1. Décrire une application multi-conteneurs avec `compose.yaml`.
2. Faire communiquer des services par leur nom sur le réseau Compose.
3. Maîtriser l'ordre de démarrage (`healthcheck`, `depends_on: condition: service_healthy`).
4. Gérer la configuration et les secrets avec `.env` (non commité).
5. Persister des données avec un volume nommé et comprendre `down` contre `down -v`.
6. Tester la pile : interface, API, base de données, script de test automatique, scénarios de panne.
7. Exploiter la pile : logs, `exec`, reconstruction d'un seul service, nettoyage.

### Base technique

| Composant | Version / remarque |
|---|---|
| Docker Compose | **v2** (commande `docker compose`, avec un espace), inclus dans Docker Desktop. Pas de clé `version:` dans le fichier (obsolète) |
| Nom du fichier | `compose.yaml` (nom recommandé ; `docker-compose.yml` fonctionne aussi) |
| Backend | Python 3.12, Flask ≥ 3, SQLAlchemy ≥ 2 (style 2.0), psycopg2-binary, gunicorn |
| Modèle | Atelier 04 : FastAPI, **scikit-learn 1.6.1 figé** |
| Base | `postgres:16-alpine` |
| Front-end | `nginx:1.27-alpine` |

> ⚠️ Les mots de passe de cet atelier sont des valeurs d'exemple pour un **environnement local d'apprentissage**. En production, utilisez un gestionnaire de secrets.

### Livrables

- Un dossier `mlops-compose-lab` avec `compose.yaml`, `.env.example`, les dossiers `frontend/`, `backend/`, `model-service/` et `tests/`.
- Une pile de 4 conteneurs, tous `healthy`, utilisable sur `http://localhost:8080`.
- Un script `smoke_test.py` qui passe, et les scénarios de panne réalisés.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Arborescence finale

```text
mlops-compose-lab/
├── compose.yaml
├── .env                     # vos secrets locaux (non commité)
├── .env.example             # modèle commité
├── .gitignore
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── index.html
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt
│   ├── app.py               # routes Flask
│   ├── models.py            # modèle SQLAlchemy
│   ├── validation.py        # validation des entrées
│   └── tests/test_validation.py
├── model-service/           # = projet de l'Atelier 04
│   ├── Dockerfile  .dockerignore  requirements.txt  train.py
│   ├── app/{__init__.py, main.py}
│   └── model/{model.pkl, metadata.json}
└── tests/smoke_test.py
```

> ℹ️ **ZIP compagnon :** tous les fichiers sont fournis, sauf `model/model.pkl` (que vous générez, comme à l'Atelier 04) et `.env` (que vous créez à partir de `.env.example`).

---

## Tâche 1. Vérifier Docker Compose et comprendre l'architecture

### Objectif

Vérifier que Docker Compose fonctionne et comprendre le rôle de chaque conteneur avant d'écrire du code.

### Explication du concept

Sans Compose, il faudrait créer un réseau (`docker network create`), un volume, puis lancer quatre `docker run` avec leurs options, dans le bon ordre. Compose lit un fichier **déclaratif** : vous décrivez l'**état voulu** (quels services, quelles images, quels ports), et Compose crée ce qui manque. Au démarrage, il crée un **réseau par projet** dans lequel chaque service est joignable **par son nom** grâce à un DNS interne. C'est pourquoi le backend peut appeler `http://model-service:8000` sans connaître d'adresse IP.

### Instructions pas à pas

1. Démarrer Docker Desktop et attendre « Engine running ».
2. Vérifier les versions de Docker et de Compose.
3. Repérer sur le schéma de l'atelier les quatre conteneurs et le sens des échanges.

### Commandes

```powershell
docker --version
docker compose version
docker ps
```

### Résultats attendus

- `docker compose version` affiche `Docker Compose version v2.x.x`. Si la commande est inconnue, mettez à jour Docker Desktop.
- `docker ps` s'exécute sans erreur (la liste peut être vide).

### Pourquoi est-ce important ?

Comprendre qui parle à qui (et par quel nom) avant d'écrire le fichier évite l'erreur la plus fréquente avec Compose : utiliser `localhost` à la place du nom du service. Dans un conteneur, `localhost` désigne **ce conteneur**, pas votre PC ni les autres services.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `docker: 'compose' is not a docker command` | Ancienne installation | Mettez à jour Docker Desktop (Compose v2 inclus) |
| `docker-compose` fonctionne mais pas `docker compose` | Compose v1 autonome (ancien) | Utilisez Docker Desktop récent |
| `Cannot connect to the Docker daemon` | Docker Desktop arrêté | Lancez-le |

---

## Tâche 2. Préparer le projet et le service modèle

### Objectif

Créer le dossier du projet et y placer le service modèle de l'Atelier 04, avec son `model.pkl`.

### Explication du concept

Le conteneur **C3** est exactement l'application de l'Atelier 04 : FastAPI + `model.pkl`. On la réutilise **telle quelle**, dans un sous-dossier `model-service/` : c'est le principe d'une architecture à services, où chaque brique a son dossier, son Dockerfile et sa responsabilité. Le backend ne charge **pas** le fichier `.pkl` lui-même : il demande au service modèle de prédire via HTTP. Ainsi, le modèle peut être mis à jour ou remplacé sans toucher au backend.

### Instructions pas à pas

1. Créer le dossier `mlops-compose-lab` et l'ouvrir dans VS Code.
2. Copier le projet de l'Atelier 04 dans `model-service/` (sans `venv`).
3. Vérifier la présence de `model/model.pkl` (sinon l'entraîner).
4. Créer le fichier `.gitignore`.

### Commandes

```powershell
cd ..
mkdir mlops-compose-lab
cd mlops-compose-lab
code .
mkdir frontend, backend, tests

robocopy ..\mlops-docker-lab model-service /E /XD venv .git __pycache__
Get-ChildItem model-service
Get-ChildItem model-service\model
```

(`robocopy` renvoie un code de sortie entre 0 et 7 en cas de succès : ce n'est pas une erreur.)

🐧 `rsync -a --exclude venv --exclude .git ../mlops-docker-lab/ model-service/`.

Si le dossier de l'Atelier 04 n'existe plus (ou si vous utilisez le ZIP), entraînez le modèle :

```powershell
cd model-service
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python train.py
deactivate
cd ..
```

Créez `.gitignore` à la racine :

```text
.env
venv/
.venv/
__pycache__/
*.pyc
.pytest_cache/
```

### Résultats attendus

- `model-service/` contient `Dockerfile`, `requirements.txt`, `train.py`, `app/` et `model/`.
- `model-service/model/` contient `model.pkl` (environ 165 Ko) et `metadata.json`.
- Si vous avez entraîné : `Test accuracy: 0.900` (même valeur qu'à l'Atelier 04).

### Pourquoi est-ce important ?

Réutiliser des services existants et les composer est la manière normale de construire une application d'IA : le modèle, l'API métier et l'interface évoluent à des rythmes différents et peuvent être déployés indépendamment.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `model-service\model` vide ou absent | Atelier 04 sans `model.pkl` | Lancez `python train.py` dans `model-service` |
| `robocopy` introuvable (Linux/macOS) | Commande Windows | Utilisez `rsync` ou `cp -r` en excluant `venv` |
| Dossier `venv` copié dans `model-service` | Exclusion oubliée | Supprimez-le (il est de toute façon ignoré par `.dockerignore`) |

---

## Tâche 3. Écrire le backend Flask avec SQLAlchemy

### Objectif

Écrire l'API Flask qui valide les mesures, interroge le service modèle, enregistre chaque prédiction en base avec SQLAlchemy, et expose l'historique.

### Explication du concept

- **Flask** est un framework web minimal ; en conteneur, on le lance avec **gunicorn** (serveur de production) plutôt qu'avec le serveur de développement.
- **SQLAlchemy** est un ORM : vous décrivez une table sous forme de classe Python (`Prediction`), et SQLAlchemy génère le SQL. Seule l'URL de connexion (`DATABASE_URL`) change entre SQLite et PostgreSQL : `postgresql+psycopg2://utilisateur:motdepasse@db:5432/irisdb`. Le nom d'hôte `db` est le **nom du service** Compose.
- **Configuration par variables d'environnement** : l'URL de la base et celle du service modèle viennent de l'environnement du conteneur, jamais du code.
- **Liveness et readiness** : `/api/live` répond tant que le processus tourne (sert au healthcheck Docker) ; `/api/health` vérifie en plus la base et le modèle (état de la pile pour l'interface).
- **Gestion des pannes** : si le modèle ou la base est injoignable, l'API répond `503` avec un message clair au lieu de planter.
- **`--preload` de gunicorn** : l'application (et la création des tables) est initialisée **une seule fois** avant de créer les workers, ce qui évite que deux workers créent les tables en même temps.

| Route | Méthode | Rôle |
|---|---|---|
| `/api/live` | GET | Le processus répond (healthcheck Docker) |
| `/api/health` | GET | Base **et** modèle accessibles (200) ou dégradé (503) |
| `/api/predict` | POST | Valide, prédit via C3, enregistre dans C4 |
| `/api/history?limit=N` | GET | Dernières prédictions |
| `/api/stats` | GET | Total et nombre par espèce |
| `/api/history` | DELETE | Vide l'historique (utile pour les tests) |

### Instructions pas à pas

1. Créer `backend/requirements.txt`.
2. Créer `validation.py`, `models.py` et `app.py`.
3. Créer `backend/tests/test_validation.py` et lancer les tests unitaires **sur votre PC**.
4. Créer `backend/Dockerfile` et `backend/.dockerignore`.

### Commandes

`backend/requirements.txt` :

```text
Flask>=3.0,<4
SQLAlchemy>=2.0,<3
psycopg2-binary>=2.9
requests>=2.31
gunicorn>=22.0
```

`backend/validation.py` :

```python
"""Input validation (pure Python: easy to unit-test without Flask or a database)."""

FIELDS = ("sepal_length", "sepal_width", "petal_length", "petal_width")


def validate_payload(payload):
    """Return (features, None) if the payload is valid, otherwise (None, error_message)."""
    if not isinstance(payload, dict):
        return None, "a JSON object is expected"
    features = {}
    for name in FIELDS:
        if name not in payload:
            return None, f"missing field: {name}"
        value = payload[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, f"{name} must be a number"
        if not (0 < value < 20):
            return None, f"{name} must be between 0 and 20 (exclusive)"
        features[name] = float(value)
    return features, None
```

`backend/models.py` :

```python
"""Database model (SQLAlchemy 2.0 declarative style)."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Prediction(Base):
    """One row per prediction requested through the web application."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    sepal_length: Mapped[float] = mapped_column(Float)
    sepal_width: Mapped[float] = mapped_column(Float)
    petal_length: Mapped[float] = mapped_column(Float)
    petal_width: Mapped[float] = mapped_column(Float)
    prediction: Mapped[str] = mapped_column(String(32))
    confidence: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[float] = mapped_column(Float)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "created_at": self.created_at.isoformat(),
            "sepal_length": self.sepal_length,
            "sepal_width": self.sepal_width,
            "petal_length": self.petal_length,
            "petal_width": self.petal_width,
            "prediction": self.prediction,
            "confidence": self.confidence,
            "latency_ms": self.latency_ms,
        }
```

`backend/app.py` :

```python
"""Flask backend: glue between the web front-end, the model service and the database."""
import os
import time

import requests
from flask import Flask, jsonify, request
from sqlalchemy import create_engine, delete, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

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

    @app.get("/api/live")
    def live():
        """Liveness: the process answers. Used by the Docker healthcheck."""
        return jsonify(status="alive")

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

        record = Prediction(
            **features,
            prediction=label,
            confidence=max(probabilities.values()),
            latency_ms=latency_ms,
        )
        try:
            with Session() as session:
                session.add(record)
                session.commit()
                body = record.to_dict()
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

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

`backend/tests/test_validation.py` :

```python
"""Unit tests of the input validation.  Run from the backend folder: python -m pytest -q"""
import pytest

from validation import validate_payload

VALID = {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2}


def test_valid_payload():
    features, error = validate_payload(VALID)
    assert error is None
    assert features == VALID


def test_integers_are_accepted_and_converted():
    features, error = validate_payload({**VALID, "sepal_length": 5})
    assert error is None and features["sepal_length"] == 5.0


@pytest.mark.parametrize("payload", [None, [], "text", 42])
def test_payload_must_be_an_object(payload):
    assert validate_payload(payload)[1] == "a JSON object is expected"


def test_missing_field():
    payload = dict(VALID)
    del payload["petal_width"]
    assert validate_payload(payload)[1] == "missing field: petal_width"


@pytest.mark.parametrize("value", ["5.1", None, True, [1]])
def test_wrong_type(value):
    assert "must be a number" in validate_payload({**VALID, "sepal_width": value})[1]


@pytest.mark.parametrize("value", [0, -1, 20, 100, float("nan")])
def test_out_of_range(value):
    assert "between 0 and 20" in validate_payload({**VALID, "petal_length": value})[1]
```

Tests unitaires (seul `pytest` est nécessaire : `validation.py` n'utilise ni Flask ni la base) :

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install pytest
python -m pytest -q
deactivate
cd ..
```

`backend/Dockerfile` :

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

# --preload: the app (and the table creation) is initialised ONCE before the workers fork
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--preload", "app:create_app()"]
```

`backend/.dockerignore` :

```text
__pycache__/
*.pyc
.pytest_cache/
tests/
venv/
.venv/
```

### Résultats attendus

- `pytest` : `16 passed` (cas valides, type incorrect, valeurs hors bornes, champ manquant, charge utile qui n'est pas un objet).
- Le backend n'est pas encore lançable seul : il a besoin de PostgreSQL et du service modèle, que Compose va fournir.

### Pourquoi est-ce important ?

Séparer la **validation** (pure, testable sans infrastructure) du reste du code permet de tester vite, avant tout `docker build`. Et un backend qui répond `503` clairement quand une dépendance tombe est bien plus facile à diagnostiquer qu'un backend qui plante.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: validation` (pytest) | Lancé depuis un autre dossier | `cd backend` puis `python -m pytest -q` |
| `TypeError: unsupported operand type(s) for \|` | Python < 3.10 sur votre PC | Ce code ne tourne que dans le conteneur (Python 3.12) ; les tests unitaires n'importent que `validation.py` |
| `Dockerfile.txt` créé par VS Code | Extension ajoutée | Renommez en `Dockerfile` |
| Erreur de syntaxe copiée | Copier-coller partiel | Recopiez le fichier en entier |

---

## Tâche 4. Écrire le front-end web

### Objectif

Créer une page web qui permet de saisir les 4 mesures, de tester le modèle, de voir les probabilités et l'historique, servie par nginx.

### Explication du concept

Le front-end est un simple fichier **HTML + JavaScript**, sans framework : il appelle l'API avec `fetch("/api/predict")`. Il est servi par **nginx**, qui joue aussi le rôle de **reverse proxy** : toute requête dont l'URL commence par `/api/` est transmise au backend (`proxy_pass http://backend:5000`). Résultat : le navigateur ne parle qu'à **un seul serveur** (`localhost:8080`), il n'y a pas de problème de CORS, et le backend n'a pas besoin d'être exposé à Internet. Le JavaScript écrit les résultats avec `textContent` (et non `innerHTML`) pour éviter l'injection de code.

### Instructions pas à pas

1. Créer `frontend/index.html`.
2. Créer `frontend/nginx.conf`.
3. Créer `frontend/Dockerfile`.

### Commandes

`frontend/index.html` :

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Iris classifier</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #1f2937; }
  h1 { margin-bottom: .2rem; }
  .card { border: 1px solid #d1d5db; border-radius: 8px; padding: 1rem 1.2rem; margin: 1rem 0; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .8rem; }
  label { display: block; font-size: .85rem; color: #4b5563; }
  input { width: 100%; padding: .4rem; box-sizing: border-box; }
  button { padding: .5rem 1rem; margin: .6rem .4rem 0 0; cursor: pointer; }
  table { width: 100%; border-collapse: collapse; font-size: .9rem; }
  th, td { border-bottom: 1px solid #e5e7eb; padding: .35rem; text-align: left; }
  .bar { background: #e5e7eb; height: 10px; border-radius: 5px; overflow: hidden; }
  .bar > div { background: #2563eb; height: 100%; }
  .ok { color: #047857; } .ko { color: #b91c1c; }
</style>
</head>
<body>
<h1>Iris classifier</h1>
<div>System status: <strong id="status">checking...</strong></div>

<div class="card">
  <h3>Measurements (cm)</h3>
  <div class="grid">
    <div><label for="sepal_length">Sepal length</label><input id="sepal_length" type="number" step="0.1" value="5.1"></div>
    <div><label for="sepal_width">Sepal width</label><input id="sepal_width" type="number" step="0.1" value="3.5"></div>
    <div><label for="petal_length">Petal length</label><input id="petal_length" type="number" step="0.1" value="1.4"></div>
    <div><label for="petal_width">Petal width</label><input id="petal_width" type="number" step="0.1" value="0.2"></div>
  </div>
  <button id="predict">Predict</button>
  <button data-sample="5.1,3.5,1.4,0.2">Sample: setosa</button>
  <button data-sample="6.0,2.9,4.5,1.5">Sample: versicolor</button>
  <button data-sample="6.9,3.1,5.4,2.1">Sample: virginica</button>
</div>

<div class="card" id="result" hidden>
  <h3>Result: <span id="label"></span></h3>
  <div id="probs"></div>
  <small id="meta"></small>
</div>
<div class="card ko" id="error" hidden></div>

<div class="card">
  <h3>History (last 10)</h3>
  <table>
    <thead><tr><th>#</th><th>Time (UTC)</th><th>Measurements</th><th>Prediction</th><th>Confidence</th></tr></thead>
    <tbody id="history"></tbody>
  </table>
</div>

<script>
const FIELDS = ["sepal_length", "sepal_width", "petal_length", "petal_width"];
const $ = (id) => document.getElementById(id);

async function refreshStatus() {
  try {
    const r = await fetch("/api/health");
    const body = await r.json();
    $("status").textContent = r.ok ? "all services OK" : "degraded (" + JSON.stringify(body) + ")";
    $("status").className = r.ok ? "ok" : "ko";
  } catch (e) {
    $("status").textContent = "backend unreachable";
    $("status").className = "ko";
  }
}

async function refreshHistory() {
  try {
    const r = await fetch("/api/history?limit=10");
    if (!r.ok) return;
    const rows = await r.json();
    const tbody = $("history");
    tbody.replaceChildren();
    for (const row of rows) {
      const tr = document.createElement("tr");
      const values = [
        row.id,
        row.created_at.replace("T", " ").slice(0, 19),
        FIELDS.map((f) => row[f]).join(", "),
        row.prediction,
        (row.confidence * 100).toFixed(1) + " %",
      ];
      for (const v of values) {
        const td = document.createElement("td");
        td.textContent = v;
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  } catch (e) { /* ignore */ }
}

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = false;
  $("result").hidden = true;
}

async function predict() {
  const payload = {};
  for (const f of FIELDS) payload[f] = parseFloat($(f).value);
  $("error").hidden = true;
  try {
    const r = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await r.json();
    if (!r.ok) { showError("Error " + r.status + ": " + (body.error || "unknown")); refreshStatus(); return; }
    $("label").textContent = body.prediction;
    const probs = $("probs");
    probs.replaceChildren();
    for (const [name, p] of Object.entries(body.probabilities)) {
      const line = document.createElement("div");
      line.textContent = name + ": " + (p * 100).toFixed(1) + " %";
      const bar = document.createElement("div");
      bar.className = "bar";
      const fill = document.createElement("div");
      fill.style.width = (p * 100) + "%";
      bar.appendChild(fill);
      probs.append(line, bar);
    }
    $("meta").textContent = "Saved as #" + body.id + " - model service latency " + body.latency_ms + " ms";
    $("result").hidden = false;
    refreshHistory();
  } catch (e) {
    showError("Backend unreachable");
  }
}

$("predict").addEventListener("click", predict);
document.querySelectorAll("button[data-sample]").forEach((btn) =>
  btn.addEventListener("click", () => {
    btn.dataset.sample.split(",").forEach((v, i) => { $(FIELDS[i]).value = v; });
    predict();
  })
);
refreshStatus();
refreshHistory();
setInterval(refreshStatus, 10000);
</script>
</body>
</html>
```

`frontend/nginx.conf` :

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Static front-end
    location / {
        try_files $uri $uri/ =404;
    }

    # Reverse proxy: /api/* is forwarded to the Flask backend (same origin, no CORS needed)
    location /api/ {
        # Docker internal DNS, re-resolved every 10 s: the backend IP can change
        # when its container is recreated (docker compose up -d --build backend)
        resolver 127.0.0.11 valid=10s ipv6=off;
        set $backend_upstream http://backend:5000;
        proxy_pass $backend_upstream;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

`frontend/Dockerfile` :

```dockerfile
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html

HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
```

### Résultats attendus

Trois fichiers dans `frontend/`. Le front-end ne peut pas encore être testé : il a besoin du backend. Notez le point important dans `nginx.conf` : le nom `backend` est le **nom du service Compose**, résolu par le DNS interne du réseau (`127.0.0.11`). Par défaut, nginx ne résout un nom qu'**une seule fois**, au démarrage : si le conteneur backend est recréé (Tâche 8) et change d'adresse IP, nginx continuerait d'envoyer les requêtes à l'ancienne adresse (`502 Bad Gateway`). La directive `resolver … valid=10s` et la variable `$backend_upstream` obligent nginx à refaire la résolution toutes les 10 secondes.

### Pourquoi est-ce important ?

Un reverse proxy devant les services est le motif standard des applications web conteneurisées : un point d'entrée unique, des services internes cachés, et la possibilité d'ajouter HTTPS ou de l'authentification à un seul endroit.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| (plus tard) `host not found in upstream "backend"` | nginx démarre avant le backend | Gardé par `depends_on: service_healthy` dans `compose.yaml` |
| (plus tard) `502 Bad Gateway` après `up -d --build backend` | nginx a gardé l'ancienne IP du backend | Vérifiez les lignes `resolver` et `set $backend_upstream` dans `nginx.conf`, puis `docker compose up -d --build frontend` |
| Page blanche | Erreur JavaScript | Console du navigateur (F12) ; recopiez `index.html` en entier |
| `404` sur `/` | `index.html` absent de l'image | Vérifiez `COPY index.html …` dans le Dockerfile |

---

## Tâche 5. Écrire le fichier compose.yaml

### Objectif

Décrire les 4 services, leur réseau, leur volume, leurs variables et leur ordre de démarrage dans `compose.yaml`, et fournir les secrets via `.env`.

### Explication du concept

| Clé | Rôle dans ce fichier |
|---|---|
| `name: iris-app` | Nom du projet : préfixe des conteneurs (`iris-app-backend-1`), du réseau (`iris-app_default`) et du volume |
| `build: ./backend` | Construire l'image à partir du Dockerfile de ce dossier |
| `image: postgres:16-alpine` | Utiliser une image **existante** (pas de build) |
| `ports: "8080:80"` | Publier : `port-du-PC:port-du-conteneur` |
| `environment` | Variables d'environnement du conteneur ; `${VAR}` est remplacé par la valeur du fichier `.env` |
| `depends_on` + `condition: service_healthy` | Attendre que le service soit **sain** (healthcheck OK) avant de démarrer celui-ci |
| `healthcheck` | Commande qui teste l'état du service (`pg_isready` pour PostgreSQL, `/health` et `/api/live` pour le modèle et le backend). Un `healthcheck` écrit dans `compose.yaml` **remplace** le `HEALTHCHECK` du Dockerfile : ici on le vérifie toutes les 5 s au lieu de 15 à 30 s, car Docker n'exécute le premier test qu'après un `interval` complet |
| `${VAR:?message}` | Variable **obligatoire** : si elle manque (`.env` absent), Compose s'arrête avec ce message au lieu d'utiliser une chaîne vide |
| `volumes: pgdata:/var/lib/postgresql/data` | Stocke les données de la base dans un **volume nommé** qui survit aux conteneurs |
| `restart: unless-stopped` | Redémarrer le conteneur après un crash (sauf arrêt manuel) |
| `$${POSTGRES_USER}` | Le doublement `$$` empêche Compose d'interpoler : la variable est lue **dans le conteneur** |

L'ordre de démarrage résultant :

```mermaid
flowchart LR
    DB["db<br/>healthcheck pg_isready"] --> BE["backend<br/>healthcheck /api/live"]
    MS["model-service<br/>healthcheck /health"] --> BE
    BE --> FE["frontend<br/>healthcheck HTTP"]
```

Le réseau et le volume `pgdata` sont créés automatiquement. Aucun `networks:` explicite n'est nécessaire : tous les services rejoignent le réseau par défaut du projet.

### Instructions pas à pas

1. Créer `.env.example`, puis le copier en `.env`.
2. Créer `compose.yaml`.
3. Valider le fichier avec `docker compose config`.

### Commandes

`.env.example` (commité) :

```text
POSTGRES_USER=iris
POSTGRES_PASSWORD=change_me_please
POSTGRES_DB=irisdb
```

`compose.yaml` :

```yaml
name: iris-app

services:
  frontend:
    build: ./frontend
    ports:
      - "8080:80"
    depends_on:
      backend:
        condition: service_healthy
    restart: unless-stopped

  backend:
    build: ./backend
    environment:
      DATABASE_URL: postgresql+psycopg2://${POSTGRES_USER:?Create .env from .env.example}:${POSTGRES_PASSWORD:?Create .env from .env.example}@db:5432/${POSTGRES_DB:?Create .env from .env.example}
      MODEL_SERVICE_URL: http://model-service:8000
    ports:
      - "5001:5000"
    depends_on:
      db:
        condition: service_healthy
      model-service:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/live')"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 15s
    restart: unless-stopped

  model-service:
    build: ./model-service
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 10s
    restart: unless-stopped

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER:?Create .env from .env.example}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Create .env from .env.example}
      POSTGRES_DB: ${POSTGRES_DB:?Create .env from .env.example}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 10
    restart: unless-stopped

volumes:
  pgdata:
```

```powershell
Copy-Item .env.example .env
docker compose config --quiet
echo "exit code: $LASTEXITCODE"
docker compose config --services
```

🐧 `cp .env.example .env`.

> ⚠️ `docker compose config` (sans `--quiet`) affiche le fichier **avec les valeurs du `.env`, mot de passe compris** : ne publiez jamais cette sortie.

### Résultats attendus

- `docker compose config --quiet` n'affiche rien et le code de sortie vaut `0`.
- `docker compose config --services` liste les quatre services : `db`, `model-service`, `backend`, `frontend` (dans un ordre qui peut varier).
- `.env` existe et n'apparaît **pas** dans `git status` (il est dans `.gitignore`).

### Pourquoi est-ce important ?

Ce fichier est la **documentation exécutable** de l'application : un nouveau collègue le lit, copie `.env.example` en `.env`, lance une commande, et obtient la pile complète. La séparation `compose.yaml` (commité) / `.env` (secrets locaux) est la base de la gestion de configuration.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `required variable POSTGRES_USER is missing a value: Create .env from .env.example` | `.env` absent ou mal nommé | Créez `.env` à côté de `compose.yaml` (`Copy-Item .env.example .env`) |
| `yaml: line N: mapping values are not allowed` | Indentation | YAML : espaces uniquement, jamais de tabulations |
| `services.xxx.depends_on … condition` | Ancienne syntaxe ou version Compose | Utilisez Compose v2 |
| `.env.txt` créé | Extension ajoutée | Nom exact : `.env` |

---

## Tâche 6. Construire et démarrer la pile

### Objectif

Construire les trois images, démarrer les quatre conteneurs et observer l'ordre de démarrage, les healthchecks et la résolution DNS.

### Explication du concept

`docker compose up -d --build` construit les images qui ont un `build:`, crée le réseau et le volume, puis démarre les services **dans l'ordre imposé par `depends_on`** : `db` et `model-service` d'abord, `backend` quand les deux sont sains, `frontend` en dernier. Le statut `healthy` dans `docker compose ps` signifie que le healthcheck passe. Le premier build est long (téléchargement des images de base et de scikit-learn) ; les suivants profitent du cache de couches vu à l'Atelier 04.

### Instructions pas à pas

1. Construire et démarrer en arrière-plan.
2. Lister les services et vérifier leur état.
3. Lire les logs de chaque service.
4. Vérifier la résolution des noms de service depuis le backend.
5. Inspecter le réseau et le volume créés.

### Commandes

```powershell
docker compose up -d --build
docker compose ps
docker compose logs --tail 15 backend
docker compose logs --tail 5 model-service
docker compose logs --tail 5 db

docker compose exec backend python -c "import socket; print(socket.gethostbyname('model-service'), socket.gethostbyname('db'))"
docker network ls
docker volume ls
docker compose images
```

### Résultats attendus

- Pendant le démarrage, des lignes `Container iris-app-db-1 Healthy`, `Container iris-app-model-service-1 Healthy`, puis `Container iris-app-backend-1 Healthy`, et enfin `Container iris-app-frontend-1 Started`.
- `docker compose ps` : **quatre** conteneurs `iris-app-…-1` ; `db`, `model-service`, `backend` et `frontend` en `Up … (healthy)` après 30 à 45 secondes environ (les services démarrent les uns après les autres ; comptez jusqu'à une minute sur une machine lente). Ports visibles : `0.0.0.0:8080->80/tcp` pour le frontend, `0.0.0.0:5001->5000/tcp` pour le backend ; **aucun port publié** pour `db` (seulement `5432/tcp`) et `model-service` (`8000/tcp`).
- Les logs du backend montrent gunicorn : `Listening at: http://0.0.0.0:5000` et deux `Booting worker`. Ceux de `db` finissent par `database system is ready to accept connections`.
- La résolution DNS affiche deux adresses IP privées (du type `172.x.x.x`), preuve que les services se trouvent par leur nom.
- `docker network ls` contient `iris-app_default` ; `docker volume ls` contient `iris-app_pgdata`.

### Pourquoi est-ce important ?

L'ordre de démarrage est la source n°1 de pannes « ça marche une fois sur deux » dans les applications multi-conteneurs. Avec `service_healthy`, la pile démarre de façon **déterministe**, même sur une machine lente.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `port is already allocated` (8080 ou 5001) | Port utilisé par un autre programme ou conteneur de l'Atelier 04 | Arrêtez-le (`docker ps`, `docker stop …`) ou changez le port à gauche du `:` |
| `COPY model ./model: not found` (build `model-service`) | `model.pkl` absent | Tâche 2 : `python train.py` dans `model-service` |
| `dependency failed to start: container iris-app-model-service-1 is unhealthy`, et `docker compose logs model-service` montre `FileNotFoundError: … model/model.pkl` | Dossier `model/` présent mais sans `model.pkl` (cas d'un dépôt cloné : seul `.gitkeep` est versionné) | `cd model-service` ; `python train.py` ; `cd ..` ; `docker compose up -d --build` |
| `dependency failed to start: container … is unhealthy` | Un service ne devient pas sain | `docker compose logs <service>` : lisez la dernière erreur |
| `db` : `password authentication failed` ou `role "iris" does not exist` | Volume créé avec d'anciens identifiants | `docker compose down -v` puis `up -d --build` (les variables `POSTGRES_*` ne sont lues qu'à la **première** initialisation du volume) |
| `backend` redémarre en boucle | `DATABASE_URL` invalide / `.env` incomplet | `docker compose logs backend`, `docker compose config` |
| `no configuration file provided: not found` | Mauvais dossier | Placez-vous dans `mlops-compose-lab` |

---

## Tâche 7. Tester l'application multi-conteneurs

### Objectif

Valider la pile à plusieurs niveaux : interface, API, base de données, script de test automatique, persistance et scénarios de panne.

### Explication du concept

Tester une application multi-conteneurs, c'est vérifier **le chemin complet** (navigateur → frontend → backend → modèle → base) mais aussi son comportement quand une brique tombe. Les niveaux de test : (A) manuel via l'interface, (B) API via HTTP, (C) contenu de la base, (D) test automatisé réutilisable, (E) persistance des données, (F) résilience aux pannes.

### Instructions pas à pas

**A. Interface web.** Ouvrez `http://localhost:8080`. Vérifiez l'état « all services OK ». Cliquez sur chacun des trois boutons d'exemple, puis saisissez vos propres valeurs et cliquez sur **Predict**.

**B. API via PowerShell** (par le proxy nginx sur 8080, puis directement sur le backend sur 5001) :

```powershell
Invoke-RestMethod http://localhost:8080/api/health
Invoke-RestMethod http://localhost:5001/api/live

$body = '{"sepal_length":6.9,"sepal_width":3.1,"petal_length":5.4,"petal_width":2.1}'
Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/predict -ContentType "application/json" -Body $body

Invoke-RestMethod "http://localhost:8080/api/history?limit=3"
Invoke-RestMethod http://localhost:8080/api/stats

$bad = '{"sepal_length":-1}'
try { Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/predict -ContentType "application/json" -Body $bad } catch { $_.Exception.Response.StatusCode.value__; $_.ErrorDetails.Message }
```

🐧 `curl -s localhost:8080/api/health`, `curl -s -X POST localhost:8080/api/predict -H "Content-Type: application/json" -d '{...}'`.

**C. Base de données** (PostgreSQL, depuis le conteneur `db`) :

```powershell
docker compose exec db psql -U iris -d irisdb -c "\dt"
docker compose exec db psql -U iris -d irisdb -c "SELECT id, prediction, round(confidence::numeric,2) AS confidence, latency_ms FROM predictions ORDER BY id DESC LIMIT 5;"
```

**D. Script de test automatique** (bibliothèque standard Python, aucune installation). Créez `tests/smoke_test.py` :

```python
"""Smoke test of the whole stack (standard library only).

Usage:  python tests/smoke_test.py
        BASE_URL=http://localhost:5001 python tests/smoke_test.py   # directly on the backend
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv("BASE_URL", "http://localhost:8080").rstrip("/")
FAILURES = []


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def check(name, condition, detail=""):
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        FAILURES.append(name)


def main() -> int:
    status, body = call("GET", "/api/health")
    check("health is OK", status == 200, f"-> {status} {body.strip()}")

    status, body = call("GET", "/api/stats")
    total_before = json.loads(body)["total"] if status == 200 else 0

    samples = {
        "setosa": {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2},
        "versicolor": {"sepal_length": 6.0, "sepal_width": 2.9, "petal_length": 4.5, "petal_width": 1.5},
        "virginica": {"sepal_length": 6.9, "sepal_width": 3.1, "petal_length": 5.4, "petal_width": 2.1},
    }
    for expected, payload in samples.items():
        status, body = call("POST", "/api/predict", payload)
        label = json.loads(body).get("prediction") if status == 201 else None
        check(f"predict {expected}", status == 201 and label == expected, f"-> {status} {label}")

    status, body = call("POST", "/api/predict", {"sepal_length": -1})
    check("invalid input rejected", status == 400, f"-> {status} {body.strip()}")

    status, body = call("GET", "/api/stats")
    total_after = json.loads(body)["total"] if status == 200 else -1
    check("3 predictions stored in the database", total_after - total_before == 3,
          f"-> {total_before} then {total_after}")

    status, body = call("GET", "/api/history?limit=3")
    check("history returns 3 rows", status == 200 and len(json.loads(body)) == 3)

    if BASE_URL.endswith(":8080"):
        status, body = call("GET", "/")
        check("front-end page is served", status == 200 and "Iris classifier" in body)

    print("\nRESULT:", "ALL TESTS PASSED" if not FAILURES else f"{len(FAILURES)} FAILURE(S): {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
```

```powershell
python tests\smoke_test.py
$env:BASE_URL = "http://localhost:5001"; python tests\smoke_test.py; Remove-Item Env:BASE_URL
```

**E. Persistance :**

```powershell
Invoke-RestMethod http://localhost:8080/api/stats
docker compose down
docker compose ps
docker compose up -d
Invoke-RestMethod http://localhost:8080/api/stats
```

**F. Pannes simulées :**

```powershell
# F1 - le service modèle tombe
docker compose stop model-service
Invoke-RestMethod http://localhost:8080/api/live
try { Invoke-RestMethod http://localhost:8080/api/health } catch { $_.ErrorDetails.Message }
try { Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/predict -ContentType "application/json" -Body $body } catch { $_.Exception.Response.StatusCode.value__; $_.ErrorDetails.Message }
docker compose ps
docker compose start model-service

# F2 - la base tombe
docker compose stop db
try { Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/predict -ContentType "application/json" -Body $body } catch { $_.Exception.Response.StatusCode.value__; $_.ErrorDetails.Message }
docker compose start db
Start-Sleep -Seconds 10
Invoke-RestMethod http://localhost:8080/api/health
```

### Résultats attendus

- **A.** Les trois exemples donnent `setosa`, `versicolor`, `virginica` avec des barres de probabilité (≈ 100 %, ≈ 98 %, ≈ 100 %) ; le tableau d'historique se remplit avec la plus récente en haut ; l'état affiche « all services OK » en vert.
- **B.** `/api/health` : `status: ok`, `database: ok`, `model_service: ok`. `/api/predict` répond `201` avec `id`, `prediction: virginica`, `probabilities`, `latency_ms` (quelques dizaines de millisecondes). `/api/history` renvoie les lignes les plus récentes ; `/api/stats` donne `total` et `per_class`. La requête invalide renvoie **400** avec `missing field: sepal_width`.
- **C.** `\dt` liste la table `predictions` ; le `SELECT` montre les prédictions faites depuis l'interface et l'API.
- **D.** Huit contrôles `[PASS]` et `RESULT: ALL TESTS PASSED` (sur le port 8080) ; sept contrôles sur le port 5001 (le test de la page web n'est exécuté que sur 8080).
- **E.** Le total est **identique** avant `down` et après `up -d` : le volume `pgdata` a conservé les données. `docker compose ps` après `down` n'affiche plus aucun conteneur.
- **F1.** `/api/live` répond encore `alive` : le backend reste **sain** (c'est le rôle de la liveness) ; `/api/health` renvoie **503** avec `model_service: down` et `status: degraded` ; `/api/predict` renvoie **503** `model service unavailable` ; dans l'interface, l'état passe en rouge « degraded » en moins de 10 secondes. Après `start`, tout redevient normal.
- **F2.** `/api/predict` renvoie **503** `database unavailable` (le modèle a répondu, mais l'enregistrement a échoué). Après redémarrage de `db`, `/api/health` revient à `ok` : le pool de connexions (`pool_pre_ping`) détecte les connexions mortes et en rouvre.

### Pourquoi est-ce important ?

Une application qui n'est testée que quand tout va bien casse au premier incident. Vérifier la persistance, les codes d'erreur et la récupération après panne est ce qui rend une pile multi-conteneurs **exploitable**. Le script `smoke_test.py` peut aussi être lancé en CI après `docker compose up -d`.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `502 Bad Gateway` depuis `localhost:8080/api/…` | nginx ne joint pas le backend | `docker compose ps` ; `docker compose logs backend` |
| Page web OK mais statut « backend unreachable » | Backend arrêté | `docker compose up -d backend` |
| `psql: role "iris" does not exist` | `.env` modifié après la création du volume | `docker compose down -v` puis relancez |
| `Unable to connect to the remote server` | Mauvais port / pile arrêtée | `docker compose ps` ; ports 8080 et 5001 |
| `smoke_test.py` : `health is OK` en FAIL | Pile pas encore saine | Attendez 15 s ; `docker compose ps` |
| `3 predictions stored` en FAIL | Un autre utilisateur écrit en même temps | Relancez le test |
| `Invoke-RestMethod` lève une exception (400/503) | Comportement normal de PowerShell pour les codes d'erreur | Utilisez `try/catch` comme ci-dessus |

---

## Tâche 8. Exploiter, mettre à jour et nettoyer

### Objectif

Savoir diagnostiquer la pile, mettre à jour **un seul** service, arrêter proprement et versionner le projet.

### Explication du concept

- **Logs et shell :** `docker compose logs -f <service>` suit les journaux ; `docker compose exec <service> sh` ouvre un shell dans un conteneur en marche.
- **Mise à jour ciblée :** après une modification du code du backend, `docker compose up -d --build backend` reconstruit et remplace **uniquement** ce service ; les autres ne bougent pas. Les couches en cache rendent le rebuild rapide.
- **`down` contre `down -v` :** `docker compose down` supprime conteneurs et réseau mais **conserve les volumes** (donc les données) ; `docker compose down -v` supprime aussi les volumes : **la base est effacée**.
- **`stop` / `start` / `restart`** conservent les conteneurs ; **`up`** crée ou met à jour ceux qui diffèrent du fichier.

### Instructions pas à pas

1. Suivre les logs du backend pendant une prédiction.
2. Modifier le backend (ajout d'un champ dans `/api/live`), reconstruire uniquement ce service et vérifier.
3. Ouvrir un shell dans le backend.
4. Arrêter la pile en conservant les données.
5. Tout supprimer, volume compris.
6. Versionner avec Git.

### Commandes

```powershell
docker compose logs -f backend
```
(dans un second terminal : déclenchez une prédiction ; `Ctrl+C` quitte le suivi.)

Dans `backend/app.py`, remplacez `return jsonify(status="alive")` par `return jsonify(status="alive", version="1.1")`, puis :

```powershell
docker compose up -d --build backend
docker compose ps
Invoke-RestMethod http://localhost:5001/api/live

docker compose exec backend sh -c "whoami && python --version && pip list | grep -i -E 'flask|sqlalchemy|gunicorn'"

docker compose stop
docker compose ps -a
docker compose start

docker compose down
docker volume ls
docker compose down -v
docker volume ls
```

Versionnement (le fichier `.env` doit rester hors de Git) :

```powershell
git init -b main
git add .gitignore .env.example compose.yaml frontend backend model-service tests
git status --short
git commit -m "Atelier 05: application multi-conteneurs avec Docker Compose"
```

### Résultats attendus

- Dans les logs, une ligne d'accès par requête (`POST /api/predict`…). 
- Après `up -d --build backend` : seul `backend` est reconstruit et recréé (`Container iris-app-backend-1 Recreated`) ; les trois autres conteneurs gardent leur `STATUS` d'origine. `/api/live` renvoie `status: alive` et `version: 1.1`.
- Dans le conteneur : `appuser` (non-root), `Python 3.12.x`, et les trois paquets listés.
- Après `docker compose stop` puis `ps -a` : conteneurs `Exited`, `start` les relance. Après `down` : plus de conteneur mais `iris-app_pgdata` **existe encore**. Après `down -v` : le volume a disparu et la base est vide au prochain démarrage.
- `git status --short` ne liste ni `.env` ni `venv/`.

### Pourquoi est-ce important ?

En exploitation, on passe plus de temps à lire des logs, mettre à jour un service et gérer des volumes qu'à écrire du code. Savoir quelle commande conserve les données (`down`) et laquelle les détruit (`down -v`) évite la perte de données la plus courante.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| La modification n'apparaît pas | Image non reconstruite | `docker compose up -d --build backend` |
| `docker compose exec … is not running` | Service arrêté | `docker compose ps` ; `docker compose up -d` |
| `.env` visible dans `git status` | `.gitignore` incomplet | Ajoutez `.env` ; `git rm --cached .env` si déjà ajouté, et changez le mot de passe |
| Espace disque qui diminue | Images et caches de build anciens | `docker image prune`, `docker builder prune` (avec prudence) |
| `network … has active endpoints` | Conteneur extérieur au projet encore attaché | `docker compose down --remove-orphans` |

---

## Bilan de l'atelier

### Compétences acquises

- Décrire une application à quatre services avec `compose.yaml` (build, images, ports, variables, volumes).
- Faire communiquer des services par leur nom sur le réseau Compose et placer un reverse proxy devant l'API.
- Maîtriser l'ordre de démarrage avec `healthcheck` et `depends_on: service_healthy`.
- Utiliser SQLAlchemy avec PostgreSQL dans un backend Flask, et gérer les pannes (`503`).
- Séparer configuration (`.env`) et code, et comprendre la persistance (volume, `down` contre `down -v`).
- Tester une pile multi-conteneurs : interface, API, base, script automatique, persistance, pannes.
- Exploiter la pile : logs, shell, mise à jour ciblée, nettoyage.

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| `docker compose version` | Vérifier Compose v2 |
| `docker compose config [--quiet \| --services]` | Valider le fichier / lister les services |
| `docker compose up -d --build` | Construire et démarrer toute la pile |
| `docker compose up -d --build <service>` | Reconstruire et remplacer un seul service |
| `docker compose ps [-a]` | État des conteneurs |
| `docker compose logs [-f] [--tail N] <service>` | Lire / suivre les logs |
| `docker compose exec <service> <cmd>` | Exécuter une commande dans un conteneur |
| `docker compose stop` / `start` / `restart` | Arrêter / relancer sans supprimer |
| `docker compose down` | Supprimer conteneurs et réseau (volumes conservés) |
| `docker compose down -v` | Supprimer aussi les volumes (**données effacées**) |
| `docker compose images` | Images utilisées par la pile |
| `docker volume ls` / `docker network ls` | Lister volumes / réseaux |

### QCM (10 questions)

**Q1.** À quoi sert Docker Compose ?
- A. À entraîner des modèles
- B. À décrire et lancer une application multi-conteneurs avec un seul fichier et une seule commande
- C. À remplacer Git
- D. À compiler du Python

**Q2.** Comment le backend joint-il le service modèle sur le réseau Compose ?
- A. Par `localhost:8000`
- B. Par l'adresse IP de votre PC
- C. Par le nom du service : `http://model-service:8000`
- D. Il ne peut pas

**Q3.** Que fait `depends_on` avec `condition: service_healthy` ?
- A. Il attend que le service dépendant soit lancé, sans vérifier son état
- B. Il attend que le healthcheck du service dépendant réussisse avant de démarrer le service
- C. Il supprime le service dépendant
- D. Il copie les fichiers

**Q4.** Pourquoi la base de données n'a-t-elle pas de `ports:` dans `compose.yaml` ?
- A. C'est un oubli
- B. Elle n'a besoin d'être joignable que par les autres conteneurs : ne pas la publier réduit la surface d'attaque
- C. PostgreSQL ne supporte pas les ports
- D. Le port est obligatoire ailleurs

**Q5.** Quelle est la différence entre `docker compose down` et `docker compose down -v` ?
- A. Aucune
- B. `down -v` supprime aussi les volumes, donc les données de la base
- C. `down` supprime les volumes ; `down -v` non
- D. `-v` affiche plus de logs

**Q6.** Pourquoi les identifiants de la base sont-ils dans `.env` et non dans `compose.yaml` ?
- A. Pour ne pas commiter les secrets : `.env` est ignoré par Git, `.env.example` sert de modèle
- B. Pour accélérer le build
- C. Parce que Compose l'exige
- D. Pour chiffrer la base

**Q7.** Pourquoi distingue-t-on `/api/live` et `/api/health` dans le backend ?
- A. Ce sont deux noms pour la même chose
- B. `/live` indique que le processus répond (healthcheck Docker) ; `/health` vérifie aussi la base et le modèle
- C. `/live` écrit dans la base
- D. `/health` est réservé à nginx

**Q8.** Dans `nginx.conf`, que fait `location /api/ { proxy_pass http://backend:5000; }` ?
- A. Il sert les fichiers HTML
- B. Il transmet les requêtes `/api/*` au backend, ce qui donne un seul point d'entrée pour le navigateur
- C. Il chiffre les requêtes
- D. Il supprime les requêtes

**Q9.** Le service modèle est arrêté. Quelle est la réponse attendue de `POST /api/predict` ?
- A. `201` avec une prédiction
- B. `503` « model service unavailable », sans planter le backend
- C. Le conteneur backend est supprimé
- D. `200` avec une prédiction vide

**Q10.** Vous avez changé `POSTGRES_PASSWORD` dans `.env` après un premier démarrage et la base refuse la connexion. Pourquoi ?
- A. Le mot de passe est trop court
- B. Les variables `POSTGRES_*` ne sont lues qu'à l'initialisation du volume : il faut `down -v` pour recréer la base avec les nouvelles valeurs
- C. Compose ne lit pas `.env`
- D. nginx bloque la connexion

### Questions de réflexion

1. Pourquoi `localhost` ne fonctionne-t-il pas pour relier deux conteneurs ? Que désigne-t-il dans un conteneur ?
2. Quels avantages et inconvénients y a-t-il à séparer le modèle dans son propre service (C3) plutôt que de charger `model.pkl` directement dans le backend Flask ?
3. Qu'est-ce qui garantit que le backend ne démarre pas avant que PostgreSQL soit prêt ? Que se passerait-il sans `healthcheck` ?
4. Dans quels cas faut-il utiliser `down -v` ? Quel est le risque ?
5. Quelle mesure de sécurité simple l'architecture applique-t-elle à la base et au modèle ? Quelles autres mesures ajouteriez-vous en production (secrets, HTTPS, utilisateur non-root, limites de ressources) ?
6. Comment feriez-vous passer cette pile à plusieurs instances du backend (indice : `docker compose up --scale`, équilibrage de charge) ? Quelles limites rencontrez-vous avec des ports publiés ?

### Exercice final : ajouter Adminer sous un profil de débogage

Ajoutez à `compose.yaml` un service **Adminer** (interface web d'administration de base de données) qui ne démarre **que sur demande**.

1. Ajoutez le service suivant, avec `profiles` pour qu'il soit ignoré par défaut :
   ```yaml
     adminer:
       image: adminer:4
       profiles: ["debug"]
       ports:
         - "8081:8080"
       depends_on:
         db:
           condition: service_healthy
   ```
2. Vérifiez qu'un `docker compose up -d` classique **ne** démarre **pas** Adminer (`docker compose ps`).
3. Démarrez-le avec `docker compose --profile debug up -d` et ouvrez `http://localhost:8081`. Connectez-vous avec : système **PostgreSQL**, serveur **`db`**, utilisateur, mot de passe et base de votre `.env`.
4. Faites quelques prédictions depuis l'interface web, puis retrouvez-les dans la table `predictions` via Adminer.
5. Arrêtez-le : `docker compose --profile debug down` (sans `-v`).
6. **Bonus :** ajoutez dans le backend une route `GET /api/history.csv` qui exporte l'historique au format CSV, reconstruisez **uniquement** le backend, et testez-la.
7. **À rendre :** le `compose.yaml` modifié, la sortie de `docker compose --profile debug ps`, et une capture d'Adminer montrant la table (sans afficher le mot de passe).

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | Compose décrit toute l'application dans un fichier et la gère avec une commande. |
| 2 | **C** | Les services se joignent par leur nom grâce au DNS du réseau Compose. |
| 3 | **B** | La condition `service_healthy` attend que le healthcheck passe. |
| 4 | **B** | Non publiée, la base n'est joignable que depuis le réseau interne. |
| 5 | **B** | `down -v` supprime aussi les volumes nommés, donc les données. |
| 6 | **A** | `.env` est exclu de Git ; `.env.example` documente les variables sans secret. |
| 7 | **B** | Liveness (processus vivant) et readiness (dépendances accessibles) sont deux notions distinctes. |
| 8 | **B** | nginx joue le rôle de reverse proxy : un seul point d'entrée, pas de CORS. |
| 9 | **B** | Le backend capte l'erreur et répond 503 sans s'arrêter. |
| 10 | **B** | Les variables `POSTGRES_*` ne servent qu'à la première initialisation du volume. |

---

## Fin de l'atelier

Vous avez terminé l'Atelier 05. Avant de fermer :

- [ ] Les quatre services sont `healthy` et `smoke_test.py` affiche `ALL TESTS PASSED`.
- [ ] Vous avez testé la persistance (`down` puis `up`) et au moins une panne simulée.
- [ ] `.env` n'est pas dans Git.
- [ ] La pile est arrêtée proprement (`docker compose down`) ; utilisez `down -v` uniquement si vous voulez effacer les données.
