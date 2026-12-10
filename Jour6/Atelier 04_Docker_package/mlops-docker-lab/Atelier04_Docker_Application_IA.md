# Atelier 04 – Conteneuriser une application d'IA avec Docker

> **Cours :** MLOps Fundamentals · **Niveau :** Débutant · **Durée estimée :** 2 h 30 – 3 h
> **Fil rouge :** entraîner un modèle → générer `model.pkl` → écrire une API → écrire le `Dockerfile` → construire l'image → exécuter et tester le conteneur
> **Plateforme :** Windows + Docker Desktop + VS Code + PowerShell (🐧 = différences Linux/macOS/WSL)

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Installer et vérifier Docker](#tâche-1-installer-et-vérifier-docker)
- [Tâche 2. Préparer le projet et l'environnement Python](#tâche-2-préparer-le-projet-et-lenvironnement-python)
- [Tâche 3. Écrire et entraîner le modèle, générer le PKL](#tâche-3-écrire-et-entraîner-le-modèle-générer-le-pkl)
- [Tâche 4. Écrire l'API et la tester sans Docker](#tâche-4-écrire-lapi-et-la-tester-sans-docker)
- [Tâche 5. Écrire le Dockerfile](#tâche-5-écrire-le-dockerfile)
- [Tâche 6. Construire l'image Docker](#tâche-6-construire-limage-docker)
- [Tâche 7. Exécuter le conteneur](#tâche-7-exécuter-le-conteneur)
- [Tâche 8. Tester le conteneur](#tâche-8-tester-le-conteneur)
- [Tâche 9. Nettoyer et finaliser](#tâche-9-nettoyer-et-finaliser)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

Vous avez entraîné un modèle sur votre PC et il fonctionne. Un collègue essaie de le lancer : « ça ne marche pas chez moi » (autre version de Python, autre version de scikit-learn, bibliothèque manquante). C'est le problème classique du **« ça marche sur ma machine »**. **Docker** le résout : vous empaquetez l'application, le modèle et toutes les dépendances dans une **image**, qui s'exécute de la même façon partout (PC, serveur, cloud) sous forme de **conteneur**.

Dans cet atelier vous construisez, de A à Z, une petite application d'IA : un classifieur de fleurs d'iris, exposé par une **API REST**, puis conteneurisé.

### Vocabulaire Docker

| Terme | Définition simple | Analogie |
|---|---|---|
| **Image** | Modèle figé et en lecture seule : système minimal + Python + bibliothèques + votre code + votre modèle | La recette et les ingrédients emballés |
| **Conteneur** | Instance **en cours d'exécution** d'une image (un processus isolé) | Le plat préparé à partir de la recette |
| **Dockerfile** | Fichier texte qui décrit **comment construire** l'image, instruction par instruction | La recette écrite |
| **Couche (layer)** | Chaque instruction du Dockerfile crée une couche mise en cache | Les étapes de la recette |
| **Registry** | Dépôt d'images (Docker Hub…) | Une bibliothèque de recettes |
| **Port mapping** | `-p 8000:8000` relie un port de votre PC à un port du conteneur | Une porte vers l'intérieur du conteneur |

Un conteneur n'est **pas** une machine virtuelle : il partage le noyau de l'hôte, d'où un démarrage en quelques secondes.

### Architecture de l'atelier

```mermaid
flowchart LR
    T["train.py<br/>entraîne le modèle"] --> P[("model/model.pkl<br/>+ metadata.json")]
    P --> DF["Dockerfile<br/>recette de l'image"]
    A["app/main.py<br/>API FastAPI"] --> DF
    R["requirements.txt"] --> DF
    DF -- "docker build" --> I[("Image<br/>iris-api:1.0")]
    I -- "docker run -p 8000:8000" --> C["Conteneur<br/>iris-container"]
    U["Vous : navigateur,<br/>PowerShell, curl"] -- "http://localhost:8000" --> C
```

### Cycle de vie Docker

```mermaid
flowchart LR
    DF["Dockerfile"] -- "docker build" --> IMG["Image"]
    IMG -- "docker run" --> RUN["Conteneur<br/>en cours"]
    RUN -- "docker stop" --> STP["Conteneur<br/>arrêté"]
    STP -- "docker start" --> RUN
    STP -- "docker rm" --> GONE["Supprimé"]
    IMG -- "docker push" --> REG[("Registry")]
    REG -- "docker pull" --> IMG
```

### L'application d'IA

- **Dataset :** Iris, fourni avec scikit-learn (150 fleurs, 4 mesures, 3 espèces : `setosa`, `versicolor`, `virginica`). Aucun téléchargement.
- **Modèle :** `RandomForestClassifier` (100 arbres).
- **API :** FastAPI avec `GET /health`, `POST /predict` et une documentation interactive sur `/docs`.

### Objectifs pédagogiques

1. Installer Docker et vérifier son fonctionnement.
2. Entraîner un modèle et le sauvegarder dans un fichier `.pkl`.
3. Exposer le modèle via une API REST et la tester en local.
4. Écrire un `Dockerfile` en comprenant chaque instruction.
5. Construire une image, l'inspecter, l'exécuter et la tester.
6. Gérer le cycle de vie d'un conteneur (logs, arrêt, redémarrage, suppression).
7. Connaître les bonnes pratiques (cache des couches, utilisateur non-root, versions figées) et les limites de `pickle`.

### Base technique

| Composant | Version / remarque |
|---|---|
| Docker Desktop (Windows) | Backend **WSL 2** (par défaut) ; WSL ≥ 2.1.5, Windows 10 22H2 ou Windows 11 23H2 minimum ; virtualisation activée dans le BIOS/UEFI |
| Python (sur votre PC, pour l'entraînement) | 3.10 – 3.12 recommandé |
| Image de base | `python:3.12-slim` |
| scikit-learn | **1.6.1, figé** : un `.pkl` doit être rechargé avec la **même version** que celle qui l'a créé |
| API | FastAPI + Uvicorn |

> ⚠️ **Licence :** Docker Desktop est gratuit pour un usage personnel et pédagogique ; pour une entreprise, vérifiez les conditions d'abonnement de Docker. Sous Linux, vous pouvez utiliser Docker Engine.

### Livrables

- Les fichiers `train.py`, `app/main.py`, `requirements.txt`, `Dockerfile`, `.dockerignore`.
- Le fichier `model/model.pkl` généré par vous.
- L'image `iris-api:1.0` et un conteneur testé avec succès.
- Les réponses au QCM, aux questions de réflexion et l'exercice final.

### Arborescence finale

```text
mlops-docker-lab/
├── app/
│   ├── __init__.py
│   └── main.py          # API FastAPI
├── model/
│   ├── model.pkl        # généré par train.py
│   └── metadata.json    # généré par train.py
├── train.py             # entraînement
├── requirements.txt     # dépendances (figées pour scikit-learn)
├── Dockerfile           # recette de l'image
├── .dockerignore        # fichiers exclus de l'image
└── .gitignore
```

> ℹ️ **ZIP compagnon :** tous les fichiers ci-dessus (sauf `model/`, que vous générez) sont fournis dans le ZIP. Le code complet est aussi imprimé dans les tâches.

---

## Tâche 1. Installer et vérifier Docker

### Objectif

Disposer d'un Docker fonctionnel et exécuter votre premier conteneur.

### Explication du concept

Docker se compose d'un **client** (la commande `docker` que vous tapez) et d'un **démon** (le service qui construit et exécute réellement les conteneurs). Sous Windows, **Docker Desktop** installe les deux et utilise **WSL 2** pour faire tourner des conteneurs Linux. Si Docker Desktop n'est pas lancé, la commande `docker` répond mais ne peut pas joindre le démon.

### Instructions pas à pas

1. Télécharger **Docker Desktop for Windows** depuis le site officiel de Docker et lancer l'installateur.
2. Choisir le backend **WSL 2** quand l'installateur le propose, puis redémarrer Windows si demandé.
3. Ouvrir **Docker Desktop** depuis le menu Démarrer et attendre l'état « Engine running ».
4. Ouvrir un terminal PowerShell (ou le terminal de VS Code) et vérifier Docker.
5. Lancer le conteneur de test `hello-world`.

### Commandes

```powershell
wsl --version
docker --version
docker version
docker run hello-world
docker ps -a
```

🐧 Linux/WSL : `docker --version`, `docker run hello-world` (si besoin `sudo`, ou ajoutez votre utilisateur au groupe `docker`).

### Résultats attendus

- `docker --version` affiche une version, par exemple `Docker version 2x.x.x`.
- `docker version` affiche deux blocs **Client** et **Server** ; l'absence du bloc *Server* signale que Docker Desktop n'est pas démarré.
- `docker run hello-world` télécharge l'image (`Pulling from library/hello-world`) puis affiche `Hello from Docker!`.
- `docker ps -a` liste le conteneur `hello-world` avec le statut `Exited (0)` : il a fini son travail, c'est normal.

### Pourquoi est-ce important ?

Cette vérification isole les problèmes d'installation (virtualisation, WSL) avant d'écrire la moindre ligne de code. Si `hello-world` fonctionne, toute la chaîne (client → démon → registry → conteneur) fonctionne.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `error during connect … The system cannot find the file specified` / `Cannot connect to the Docker daemon` | Docker Desktop n'est pas lancé | Démarrez Docker Desktop, attendez « Engine running » |
| Docker Desktop ne démarre pas / erreur WSL | Virtualisation ou WSL absents/anciens | Activez la virtualisation dans le BIOS/UEFI ; `wsl --update` ; vérifiez WSL ≥ 2.1.5 |
| `permission denied` (Linux) | Utilisateur hors du groupe `docker` | `sudo usermod -aG docker $USER`, puis reconnectez-vous |
| `pull access denied` / timeout au téléchargement | Réseau/proxy | Vérifiez Internet ; configurez le proxy dans Docker Desktop |
| Docker Desktop interdit par la politique de l'entreprise | Licence | Demandez une alternative à votre administrateur |

---

## Tâche 2. Préparer le projet et l'environnement Python

### Objectif

Créer le dossier du projet, un environnement virtuel (comme au Lab 1) et installer les dépendances **aux mêmes versions que celles de l'image Docker**.

### Explication du concept

On entraîne le modèle **sur votre PC**, puis on copie le fichier `.pkl` dans l'image. Or un fichier `.pkl` est une sérialisation **Python** : la documentation de scikit-learn précise qu'il doit être rechargé avec les **mêmes versions** de paquets que lors de l'entraînement, et qu'aucune méthode supportée ne permet de charger un modèle entraîné avec une autre version de scikit-learn. C'est pourquoi un **seul** fichier `requirements.txt` sert aux deux endroits, avec `scikit-learn==1.6.1` figé.

### Instructions pas à pas

1. Créer le dossier `mlops-docker-lab` et l'ouvrir dans VS Code.
2. Créer et activer un environnement virtuel `venv`.
3. Créer `requirements.txt`.
4. Installer les dépendances et vérifier.

### Commandes

```powershell
mkdir mlops-docker-lab
cd mlops-docker-lab
code .
mkdir app, model

python --version
python -m venv venv
.\venv\Scripts\activate
python -m pip install --upgrade pip
```

🐧 `mkdir -p app model`, `python3 -m venv venv`, `source venv/bin/activate`.

Créez `requirements.txt` :

```text
# Same file used on your PC (training) AND inside the Docker image.
# scikit-learn is pinned: a .pkl must be loaded with the SAME version that created it.
scikit-learn==1.6.1
joblib>=1.4
fastapi>=0.115,<1.0
uvicorn>=0.30,<1.0
```

Créez aussi un fichier vide `app/__init__.py`, puis installez :

```powershell
New-Item app\__init__.py -ItemType File -Force | Out-Null
pip install -r requirements.txt
pip list | Select-String "scikit-learn|fastapi|uvicorn|joblib"
```

🐧 `touch app/__init__.py` ; `pip list | grep -Ei "scikit-learn|fastapi|uvicorn|joblib"`.

### Résultats attendus

- L'invite commence par `(venv)`.
- `python --version` affiche une version comprise entre 3.10 et 3.12.
- `pip list` montre `scikit-learn 1.6.1`, ainsi que `fastapi`, `uvicorn` et `joblib`.

### Pourquoi est-ce important ?

Figer la version de la bibliothèque qui crée le modèle est la règle n°1 du déploiement de modèles `pickle` : sans elle, le modèle peut mal se charger, donner de mauvais résultats ou faire planter l'application.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `Activate.ps1 cannot be loaded… scripts is disabled` | Politique PowerShell | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| `No matching distribution found for scikit-learn==1.6.1` | Python trop récent ou trop ancien | Utilisez Python 3.10–3.12 |
| `pip` introuvable | venv non activé | `.\venv\Scripts\activate` |
| `code .` ne fait rien | Commande `code` non installée | Ouvrez le dossier avec *File → Open Folder* |

---

## Tâche 3. Écrire et entraîner le modèle, générer le PKL

### Objectif

Écrire `train.py`, entraîner le modèle, mesurer sa précision et sauvegarder le résultat dans `model/model.pkl` avec un fichier `metadata.json`.

### Explication du concept

Entraîner, c'est ajuster les paramètres du modèle sur des données. Pour savoir s'il fonctionne, on garde 20 % des données **de côté** (jeu de test) et on mesure la précision (*accuracy*) dessus. Le modèle appris est ensuite **sérialisé** (transformé en octets) avec `joblib.dump` ; le fichier `.pkl` obtenu contient le modèle complet et peut être rechargé plus tard par `joblib.load` sans réentraîner. `metadata.json` conserve la description du modèle, notamment la version de scikit-learn utilisée, pratique pour diagnostiquer.

> ⚠️ **Sécurité :** `pickle` et `joblib` peuvent **exécuter du code** au chargement. Ne chargez **jamais** un `.pkl` provenant d'une source non fiable. Ici, vous chargez uniquement un fichier que vous avez vous-même produit.

### Instructions pas à pas

1. Créer `train.py` à la racine du projet.
2. Lancer l'entraînement.
3. Vérifier les fichiers générés.
4. Recharger le modèle dans Python et faire une prédiction de test.

### Commandes

Créez `train.py` :

```python
"""Train a small classifier on the Iris dataset and save it as model/model.pkl."""
import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

MODEL_DIR = Path("model")


def main():
    iris = load_iris()
    X_train, X_test, y_train, y_test = train_test_split(
        iris.data, iris.target, test_size=0.2, random_state=42, stratify=iris.target
    )

    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    accuracy = accuracy_score(y_test, model.predict(X_test))
    print(f"Train size: {len(X_train)} | Test size: {len(X_test)}")
    print(f"Test accuracy: {accuracy:.3f}")

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_DIR / "model.pkl")

    metadata = {
        "model_type": "RandomForestClassifier",
        "dataset": "iris",
        "classes": [str(c) for c in iris.target_names],
        "features": ["sepal_length", "sepal_width", "petal_length", "petal_width"],
        "test_accuracy": round(float(accuracy), 4),
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Saved: {MODEL_DIR / 'model.pkl'} and {MODEL_DIR / 'metadata.json'}")


if __name__ == "__main__":
    main()
```

```powershell
python train.py
Get-ChildItem model
Get-Content model\metadata.json
python -c "import joblib; m = joblib.load('model/model.pkl'); print(m.predict([[5.1, 3.5, 1.4, 0.2]]))"
```

🐧 `ls -l model`, `cat model/metadata.json`.

### Résultats attendus

```text
Train size: 120 | Test size: 30
Test accuracy: 0.900
Saved: model/model.pkl and model/metadata.json
```

(La graine aléatoire est fixée à 42 : avec scikit-learn 1.6.1 vous devez obtenir `0.900`.) Le dossier `model/` contient `model.pkl` (environ 165 Ko) et `metadata.json`, qui indique `"sklearn_version": "1.6.1"`. La dernière commande affiche `[0]` : classe 0 = `setosa`.

### Pourquoi est-ce important ?

Séparer **entraînement** (une fois, hors ligne) et **service** (en continu) est le principe de base du MLOps. Le `.pkl` est l'**artefact** qui fait le lien entre les deux.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: sklearn` | venv non activé / dépendances non installées | `.\venv\Scripts\activate`, `pip install -r requirements.txt` |
| Accuracy différente de 0.900 | Version de scikit-learn différente | Vérifiez `pip list` ; l'écart n'est pas grave mais gardez la version figée |
| `FileNotFoundError: model` | Dossier absent | `mkdir model` (le script le crée normalement) |
| Avertissement `InconsistentVersionWarning` au chargement | Versions différentes entre entraînement et chargement | Réinstallez avec `requirements.txt`, puis relancez `train.py` |

---

## Tâche 4. Écrire l'API et la tester sans Docker

### Objectif

Exposer le modèle avec une API REST FastAPI et vérifier qu'elle fonctionne **avant** de la conteneuriser.

### Explication du concept

Une **API REST** permet à d'autres programmes d'utiliser votre modèle via HTTP. FastAPI valide automatiquement les entrées grâce au schéma `IrisFeatures` (types et bornes) : une valeur invalide est refusée avec une erreur `422` sans toucher au modèle. Le modèle est chargé **une seule fois au démarrage** ; si le fichier manque ou est incompatible, l'application refuse de démarrer, ce qui est préférable à une erreur à chaque requête. Le chemin du modèle est configurable par la variable d'environnement `MODEL_PATH` (utile avec Docker).

**Règle d'or :** testez toujours l'application **hors Docker** d'abord. Si elle ne marche pas sur votre PC, elle ne marchera pas dans le conteneur, et le diagnostic y est plus difficile.

### Instructions pas à pas

1. Créer `app/main.py`.
2. Lancer le serveur avec Uvicorn.
3. Dans un second terminal, tester `/health` et `/predict`.
4. Ouvrir la documentation interactive sur `/docs`.
5. Arrêter le serveur avec `Ctrl+C`.

### Commandes

Créez `app/main.py` :

```python
"""Iris classifier served as a REST API with FastAPI."""
import json
import os
from pathlib import Path

import joblib
from fastapi import FastAPI
from pydantic import BaseModel, Field

MODEL_PATH = Path(os.getenv("MODEL_PATH", "model/model.pkl"))
METADATA_PATH = MODEL_PATH.with_name("metadata.json")

# Loaded ONCE at startup: if the file is missing or incompatible, the app refuses to start.
model = joblib.load(MODEL_PATH)
metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
CLASS_NAMES = metadata["classes"]

app = FastAPI(title="Iris classifier", version="1.0.0")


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
    return {"status": "ok", "model": metadata["model_type"],
            "test_accuracy": metadata["test_accuracy"],
            "sklearn_version": metadata["sklearn_version"]}


@app.post("/predict")
def predict(features: IrisFeatures):
    row = [[features.sepal_length, features.sepal_width,
            features.petal_length, features.petal_width]]
    class_id = int(model.predict(row)[0])
    proba = model.predict_proba(row)[0]
    return {
        "prediction": CLASS_NAMES[class_id],
        "class_id": class_id,
        "probabilities": {name: round(float(p), 3) for name, p in zip(CLASS_NAMES, proba)},
    }
```

Terminal 1 (venv activé, à la racine du projet) :

```powershell
uvicorn app.main:app --port 8000
```

Terminal 2 (🐧 ou WSL : voir plus bas) :

```powershell
Invoke-RestMethod http://localhost:8000/health

$body = '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body $body
```

🐧 Linux/macOS/WSL :

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" \
  -d '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
```

Ouvrez enfin `http://localhost:8000/docs` dans le navigateur.

### Résultats attendus

- Terminal 1 : `Uvicorn running on http://127.0.0.1:8000`.
- `/health` renvoie : `status: ok`, `model: RandomForestClassifier`, `test_accuracy: 0.9`, `sklearn_version: 1.6.1`.
- `/predict` renvoie `prediction: setosa`, `class_id: 0` et des probabilités proches de `setosa 1.0`, `versicolor 0.0`, `virginica 0.0`.
- Autres exemples à essayer : `6.0, 2.9, 4.5, 1.5` donne `versicolor` ; `6.9, 3.1, 5.4, 2.1` donne `virginica`.
- La page `/docs` (Swagger UI) permet d'essayer l'API via *POST /predict → Try it out → Execute*. Une valeur négative donne une réponse `422 Unprocessable Entity`.

### Pourquoi est-ce important ?

L'API est le **contrat** entre le modèle et le reste du système. La validation d'entrée protège le modèle des données absurdes, et le point `/health` est utilisé par Docker et les orchestrateurs pour savoir si le service est vivant.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `FileNotFoundError: model/model.pkl` | Entraînement non fait ou mauvais dossier | Lancez `python train.py` ; démarrez Uvicorn **depuis la racine du projet** |
| `ModuleNotFoundError: No module named 'app'` | Lancé depuis un autre dossier / `__init__.py` manquant | `cd mlops-docker-lab` ; créez `app/__init__.py` |
| `Address already in use` | Port 8000 occupé | Utilisez `--port 8001` ou arrêtez l'autre processus |
| `422 Unprocessable Entity` | JSON invalide ou valeurs hors bornes | Corrigez le corps de la requête |
| Erreur de guillemets avec `curl` sous PowerShell | PowerShell traite `curl` comme un alias | Utilisez `Invoke-RestMethod` (ou `curl.exe`) |

---

## Tâche 5. Écrire le Dockerfile

### Objectif

Écrire la recette de l'image : environnement, dépendances, code, modèle, utilisateur et commande de démarrage.

### Explication du concept

Un `Dockerfile` est lu **de haut en bas** ; chaque instruction (`FROM`, `RUN`, `COPY`…) crée une **couche** mise en cache. Si une instruction et tout ce qui la précède n'ont pas changé, Docker réutilise la couche au lieu de la reconstruire. D'où la règle : **mettre ce qui change rarement en premier** (installation des dépendances) et **ce qui change souvent en dernier** (votre code).

| Instruction | Rôle |
|---|---|
| `FROM` | Image de départ (`python:3.12-slim` : Python sur un Debian minimal) |
| `ENV` | Variables d'environnement (`PYTHONUNBUFFERED=1` : logs affichés immédiatement) |
| `WORKDIR` | Dossier de travail dans l'image |
| `COPY` | Copie des fichiers de votre PC vers l'image |
| `RUN` | Commande exécutée **pendant la construction** (installation) |
| `USER` | Utilisateur sous lequel le conteneur s'exécute (ici **non-root**, par sécurité) |
| `EXPOSE` | Indique le port d'écoute (documentation ; ne le publie pas) |
| `HEALTHCHECK` | Commande qui teste régulièrement que l'application répond |
| `CMD` | Commande exécutée **au démarrage du conteneur** |

Le serveur écoute sur `0.0.0.0` et non sur `127.0.0.1` : à l'intérieur d'un conteneur, `127.0.0.1` n'est joignable que depuis le conteneur lui-même, donc le port publié ne fonctionnerait pas.

Le fichier `.dockerignore` liste ce qu'on **n'envoie pas** à Docker au moment du build (environnement virtuel, `.git`, caches) : image plus petite, build plus rapide, aucun secret embarqué par erreur.

### Instructions pas à pas

1. Créer `Dockerfile` (sans extension) à la racine du projet.
2. Créer `.dockerignore`.
3. Vérifier la présence de tous les fichiers.

### Commandes

Créez `Dockerfile` :

```dockerfile
# 1) Base image: Python 3.12 on a minimal Debian ("slim")
FROM python:3.12-slim

# 2) Python/pip behaviour inside the container
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# 3) Working directory inside the image
WORKDIR /app

# 4) Install dependencies FIRST (this layer is cached as long as requirements.txt is unchanged)
COPY requirements.txt .
RUN pip install -r requirements.txt

# 5) Copy the application code and the trained model
COPY app ./app
COPY model ./model

# 6) Do not run as root: create an unprivileged user
RUN useradd --create-home --uid 10001 appuser
USER 10001

# 7) Documentation of the listening port (does not publish it by itself)
EXPOSE 8000

# 8) Let Docker check that the API answers
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# 9) Command executed when the container starts
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Créez `.dockerignore` :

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

```powershell
Get-ChildItem -Force
Get-ChildItem model
```

### Résultats attendus

La racine contient : `Dockerfile`, `.dockerignore`, `requirements.txt`, `train.py`, `app/`, `model/` (avec `model.pkl` et `metadata.json`) et `venv/`. `venv/` ne sera **pas** copié dans l'image grâce au `.dockerignore`.

### Pourquoi est-ce important ?

Le Dockerfile **est** la documentation exécutable de votre environnement : n'importe qui peut reconstruire exactement la même image. L'ordre des instructions détermine la vitesse de vos builds futurs.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| VS Code enregistre `Dockerfile.txt` | Extension ajoutée | Renommez en `Dockerfile` (sans extension) |
| `COPY model ./model` échoue au build | `model/` absent ou exclu | Lancez `python train.py` ; ne mettez pas `model/` dans `.dockerignore` |
| Image énorme | `venv/` copié | Vérifiez `.dockerignore` |
| Le port publié ne répond pas | Serveur sur `127.0.0.1` | Gardez `--host 0.0.0.0` dans `CMD` |

---

## Tâche 6. Construire l'image Docker

### Objectif

Transformer le Dockerfile en image `iris-api:1.0`, observer les couches et le cache.

### Explication du concept

`docker build` envoie le **contexte de build** (le dossier courant, filtré par `.dockerignore`) au démarrage, exécute les instructions et produit une image identifiée par un **nom:tag** (`iris-api:1.0`). Le tag identifie la **version** ; sans tag, Docker utilise `latest`, ce qui est ambigu. Le point `.` à la fin de la commande désigne le contexte de build.

### Instructions pas à pas

1. Vérifier que Docker Desktop est démarré.
2. Construire l'image.
3. Lister les images.
4. Examiner les couches avec `docker history`.
5. Modifier légèrement `app/main.py` (par exemple le message de `/`), reconstruire, et observer le cache.

### Commandes

```powershell
docker build -t iris-api:1.0 .
docker images
docker history iris-api:1.0
docker image inspect iris-api:1.0 --format "{{.Config.ExposedPorts}} {{.Config.User}} {{.Os}}/{{.Architecture}}"
```

Test du cache : modifiez le texte du message dans `root()` dans `app/main.py`, puis :

```powershell
docker build -t iris-api:1.1 .
```

🐧 Même commandes ; pour `--format`, utilisez des apostrophes : `--format '{{.Config.User}}'`.

### Résultats attendus

- Le build affiche des étapes `[1/7] FROM …`, `[2/7] WORKDIR`, … jusqu'à `naming to docker.io/library/iris-api:1.0`. La première construction prend quelques minutes (téléchargement de l'image de base et de scikit-learn).
- `docker images` montre `iris-api   1.0   <IMAGE ID>   …` avec une taille de plusieurs centaines de Mo (Python + scikit-learn + SciPy + NumPy).
- `docker history` liste les couches, la plus grosse étant celle du `pip install`.
- `inspect` affiche le port `8000/tcp`, l'utilisateur `10001` et `linux/amd64` (ou `arm64`).
- **Cache :** pendant le second build, les étapes de `requirements.txt` et du `pip install` affichent `CACHED` ; seule la copie du code est reconstruite, en quelques secondes. C'est la conséquence directe de l'ordre des instructions du Dockerfile.

### Pourquoi est-ce important ?

Une image est un **artefact versionné et immuable** : `iris-api:1.0` contiendra toujours exactement le même modèle et les mêmes dépendances. C'est ce qu'on déploie, partage ou archive.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `failed to connect to the docker API` | Docker Desktop arrêté | Lancez-le |
| `ERROR: … requires-python` ou version introuvable pendant `pip install` | Version de paquet incompatible avec Python 3.12 de l'image | Vérifiez `requirements.txt` ; ne changez pas l'image de base sans adapter les versions |
| `COPY failed: file not found` | Fichier/dossier absent ou ignoré | Vérifiez les noms et le `.dockerignore` |
| Build très lent | Gros contexte envoyé | Vérifiez que `venv/` est dans `.dockerignore` |
| Pas de cache | Ordre des instructions modifié | Gardez `COPY requirements.txt` puis `RUN pip install` **avant** `COPY app` |

---

## Tâche 7. Exécuter le conteneur

### Objectif

Démarrer un conteneur à partir de l'image, publier le port, lire les logs et entrer dans le conteneur.

### Explication du concept

`docker run` crée et démarre un conteneur. Les options importantes :

| Option | Rôle |
|---|---|
| `-d` | *Detached* : exécution en arrière-plan |
| `--name iris-container` | Nom lisible (sinon Docker en invente un) |
| `-p 8000:8000` | `port-de-votre-PC:port-du-conteneur` : rend l'API accessible sur `localhost:8000` |
| `--rm` | Supprime le conteneur à l'arrêt (utile pour les essais) |
| `-e VAR=valeur` | Définit une variable d'environnement |

Le conteneur s'arrête dès que son processus principal (ici Uvicorn) s'arrête : il vit **tant que `CMD` tourne**. Tout ce qui est écrit à l'intérieur disparaît à la suppression du conteneur.

### Instructions pas à pas

1. Lancer le conteneur en arrière-plan.
2. Vérifier son état avec `docker ps`.
3. Lire ses logs.
4. Entrer dans le conteneur et inspecter son contenu.
5. Observer l'état `healthy` après environ 30 secondes.

### Commandes

```powershell
docker run -d --name iris-container -p 8000:8000 iris-api:1.0
docker ps
docker logs iris-container
docker logs -f iris-container
```

(`Ctrl+C` arrête le suivi des logs, **pas** le conteneur.)

```powershell
docker exec -it iris-container sh
```

À l'intérieur du conteneur :

```bash
whoami
pwd
ls -l /app /app/model
python --version
pip list | grep -i scikit
exit
```

Après environ 30 secondes :

```powershell
docker ps
docker inspect --format "{{.State.Health.Status}}" iris-container
```

### Résultats attendus

- `docker run -d` affiche un long identifiant hexadécimal.
- `docker ps` montre `iris-container`, l'image `iris-api:1.0`, `0.0.0.0:8000->8000/tcp` et `Up …` ; le statut devient `(healthy)` après le premier contrôle.
- `docker logs` contient `Uvicorn running on http://0.0.0.0:8000` et `Application startup complete`.
- Dans le conteneur : `whoami` renvoie `appuser` (et non `root`), `pwd` renvoie `/app`, `/app/model` contient `model.pkl` et `metadata.json`, Python est en 3.12.x et scikit-learn en 1.6.1.
- `docker inspect` affiche `healthy`.

### Pourquoi est-ce important ?

`docker logs` et `docker exec` sont vos deux outils de diagnostic principaux. Vérifier que l'application tourne sans privilèges root dans le conteneur est une bonne pratique de sécurité.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `port is already allocated` / `Bind for 0.0.0.0:8000 failed` | Port 8000 déjà pris (Uvicorn local de la Tâche 4 encore actif) | Arrêtez Uvicorn (`Ctrl+C`) ou publiez un autre port : `-p 8001:8000` |
| `container name "/iris-container" is already in use` | Conteneur du même nom existant | `docker rm -f iris-container` |
| Conteneur en `Exited (1)` juste après le démarrage | Erreur au démarrage (modèle absent, import) | `docker logs iris-container` : lisez la dernière ligne de l'erreur |
| `docker exec … sh: not found` | Mauvaise commande | Utilisez `sh` (présent dans l'image slim) |
| Statut `unhealthy` | L'API ne répond pas sur `/health` | `docker logs` ; testez `/health` |

---

## Tâche 8. Tester le conteneur

### Objectif

Vérifier depuis votre PC que l'API conteneurisée répond comme en local, puis explorer le comportement du conteneur : arrêt, redémarrage, changement de port, erreur de configuration.

### Explication du concept

Du point de vue du client, le conteneur est un serveur comme un autre : mêmes URL, mêmes réponses. Si les résultats sont **identiques à ceux de la Tâche 4**, la conteneurisation a réussi : c'est le critère de validation d'un déploiement. Tester aussi les cas d'**échec** (modèle introuvable) montre pourquoi on charge le modèle au démarrage.

### Instructions pas à pas

1. Tester `/health`, `/` et `/predict` sur `localhost:8000`.
2. Comparer avec les résultats de la Tâche 4.
3. Tester les trois espèces et une entrée invalide depuis `/docs`.
4. Arrêter puis redémarrer le conteneur.
5. Lancer un second conteneur sur un autre port.
6. Provoquer une erreur de configuration avec `MODEL_PATH`.

### Commandes

```powershell
Invoke-RestMethod http://localhost:8000/
Invoke-RestMethod http://localhost:8000/health

$setosa     = '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
$versicolor = '{"sepal_length":6.0,"sepal_width":2.9,"petal_length":4.5,"petal_width":1.5}'
$virginica  = '{"sepal_length":6.9,"sepal_width":3.1,"petal_length":5.4,"petal_width":2.1}'
foreach ($b in $setosa, $versicolor, $virginica) {
  Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body $b | ConvertTo-Json -Compress
}
```

🐧 `curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{...}'`.

Ouvrez `http://localhost:8000/docs`, essayez *POST /predict* avec `sepal_length = -1` : réponse `422`.

Cycle de vie :

```powershell
docker stop iris-container
docker ps
docker ps -a
Invoke-RestMethod http://localhost:8000/health
docker start iris-container
Invoke-RestMethod http://localhost:8000/health
```

(Le deuxième `Invoke-RestMethod` échoue tant que le conteneur est arrêté.)

Second conteneur sur un autre port :

```powershell
docker run -d --name iris-container-2 -p 8001:8000 iris-api:1.0
Invoke-RestMethod http://localhost:8001/health
docker ps
```

Erreur de configuration volontaire :

```powershell
docker run --rm -e MODEL_PATH=/nope/model.pkl iris-api:1.0
```

### Résultats attendus

- `/` renvoie le message de bienvenue ; `/health` renvoie `status: ok`, `test_accuracy: 0.9`, `sklearn_version: 1.6.1`.
- Les trois prédictions donnent `setosa`, `versicolor`, `virginica` avec des probabilités dominantes (≈ 1.0 ; ≈ 0.98 pour `versicolor`), **identiques** à celles obtenues hors Docker.
- Entrée invalide : `422 Unprocessable Entity` avec le détail de la contrainte non respectée (valeur supérieure à 0).
- `docker stop` : le conteneur passe à `Exited` ; l'API ne répond plus (erreur de connexion). `docker start` : elle répond de nouveau en quelques secondes. Le conteneur est **conservé** entre les deux.
- Deux conteneurs coexistent : `0.0.0.0:8000->8000/tcp` et `0.0.0.0:8001->8000/tcp`. Même image, ports hôtes différents, **même port interne** 8000.
- La dernière commande échoue immédiatement avec une trace se terminant par `FileNotFoundError: … '/nope/model.pkl'` et le conteneur s'arrête (puis est supprimé grâce à `--rm`).

### Pourquoi est-ce important ?

Ces tests reproduisent des situations réelles : redémarrage après incident, plusieurs instances d'un même service (mise à l'échelle), configuration erronée détectée **dès le démarrage** plutôt que lors de la première requête d'un client.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `Unable to connect to the remote server` | Conteneur arrêté ou mauvais port | `docker ps` ; vérifiez le mapping `-p` |
| Réponse vide / connexion réinitialisée | Application pas encore démarrée | Attendez 2–3 s ; `docker logs` |
| Réponses différentes de la Tâche 4 | Image construite avec un autre `model.pkl` | Reconstruisez l'image après `python train.py` |
| `InconsistentVersionWarning` dans les logs | Le modèle a été entraîné avec une autre version de scikit-learn | Réinstallez `requirements.txt`, relancez `train.py` et reconstruisez |
| `curl` ne marche pas sous PowerShell | Alias vers `Invoke-WebRequest` | `curl.exe` ou `Invoke-RestMethod` |

---

## Tâche 9. Nettoyer et finaliser

### Objectif

Arrêter et supprimer conteneurs et images inutiles, versionner le projet avec Git et connaître les étapes suivantes (registry, bonnes pratiques).

### Explication du concept

Les conteneurs arrêtés et les images s'accumulent et occupent de l'espace disque. `docker rm` supprime des **conteneurs**, `docker rmi` des **images** (on ne peut pas supprimer une image utilisée par un conteneur). Pour le versionnement : on commite le **code et la recette** (`train.py`, `app/`, `Dockerfile`, `requirements.txt`), pas l'environnement virtuel. Le `model.pkl` est un artefact de 165 Ko ici ; pour des modèles volumineux, on utilise DVC (Lab 2) ou un registre de modèles.

### Instructions pas à pas

1. Arrêter et supprimer les conteneurs de l'atelier.
2. Marquer l'image avec un tag supplémentaire (simulation d'une publication).
3. Supprimer les images de test.
4. Versionner avec Git.

### Commandes

```powershell
docker stop iris-container iris-container-2
docker rm iris-container iris-container-2
docker ps -a

docker tag iris-api:1.0 iris-api:latest
docker images iris-api
docker rmi iris-api:1.1

git init -b main
git add Dockerfile .dockerignore .gitignore requirements.txt train.py app
git status --short
git commit -m "Atelier 04: IA containerisee avec Docker (FastAPI + scikit-learn)"
```

Publication optionnelle sur Docker Hub (compte gratuit requis) :

```powershell
docker login
docker tag iris-api:1.0 <votre-utilisateur-dockerhub>/iris-api:1.0
docker push <votre-utilisateur-dockerhub>/iris-api:1.0
```

Pour libérer de l'espace (supprime les images/conteneurs inutilisés, **à utiliser avec prudence**) :

```powershell
docker system df
docker image prune
```

### Résultats attendus

- `docker ps -a` n'affiche plus `iris-container` ni `iris-container-2` (il peut rester le conteneur `hello-world` de la Tâche 1).
- `docker images iris-api` montre `1.0` et `latest` avec le **même IMAGE ID** : un tag est un simple alias.
- `git status --short` liste les fichiers sources, pas `venv/` ni `__pycache__/`. Selon votre choix, `model/` est absent du commit (ajoutez-le explicitement si vous voulez le versionner).
- Après `docker push`, l'image est visible sur Docker Hub ; n'importe qui peut la récupérer avec `docker pull` (si le dépôt est public).

**Pour aller plus loin :**

| Sujet | Idée |
|---|---|
| Reproductibilité | Figer toutes les dépendances (`pip freeze`) ; épingler l'image de base avec un tag précis |
| Taille de l'image | Build multi-étapes, supprimer les outils inutiles |
| Plusieurs services | `docker compose` (API + base de données) |
| Sécurité | Ne jamais mettre de secrets dans l'image ; analyser les vulnérabilités ; éviter de charger des `.pkl` non fiables (envisager `skops` pour des modèles venant de l'extérieur) |
| Automatisation | Construire et publier l'image dans une CI (GitHub Actions) |
| Orchestration | Kubernetes pour déployer plusieurs réplicas |

### Pourquoi est-ce important ?

Un environnement propre évite les conflits de ports et de noms. Et un projet versionné avec son Dockerfile est reproductible par toute l'équipe : `git clone` puis `docker build` suffisent à retrouver l'application.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `image is being used by a stopped container` | Conteneur non supprimé | `docker rm <conteneur>` puis `docker rmi` |
| `unable to remove … conflict` | Image référencée par plusieurs tags | `docker rmi <nom:tag>` pour chaque tag |
| `denied: requested access to the resource is denied` (push) | Pas connecté ou mauvais nom de dépôt | `docker login` ; le nom doit commencer par votre identifiant Docker Hub |
| Le disque se remplit | Anciennes images / cache de build | `docker system df`, `docker image prune`, `docker builder prune` |

---

## Bilan de l'atelier

### Compétences acquises

- Installer et vérifier Docker (client, démon, `hello-world`).
- Entraîner un modèle scikit-learn et générer un fichier `.pkl` avec ses métadonnées.
- Exposer un modèle via une API REST validée (FastAPI) et la tester hors conteneur.
- Écrire un Dockerfile et un `.dockerignore` en justifiant l'ordre des instructions.
- Construire, inspecter, exécuter, tester, arrêter, redémarrer et supprimer des conteneurs et des images.
- Appliquer les bonnes pratiques : versions figées, utilisateur non-root, cache des couches, `HEALTHCHECK`.
- Connaître les limites de `pickle` (même version de bibliothèques, source de confiance).

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| `docker --version` / `docker version` | Vérifier le client et le démon |
| `docker run hello-world` | Tester l'installation |
| `docker build -t nom:tag .` | Construire une image depuis le Dockerfile |
| `docker images` | Lister les images |
| `docker history nom:tag` | Voir les couches d'une image |
| `docker run -d --name n -p 8000:8000 nom:tag` | Lancer un conteneur en arrière-plan avec port publié |
| `docker ps` / `docker ps -a` | Lister les conteneurs actifs / tous |
| `docker logs [-f] n` | Lire (suivre) les logs |
| `docker exec -it n sh` | Ouvrir un shell dans le conteneur |
| `docker stop n` / `docker start n` | Arrêter / redémarrer |
| `docker rm n` / `docker rmi nom:tag` | Supprimer un conteneur / une image |
| `docker tag src dst` | Ajouter un alias (tag) à une image |
| `docker push` / `docker pull` | Envoyer / récupérer une image sur un registry |

### QCM (10 questions)

**Q1.** Quelle est la différence entre une image et un conteneur ?
- A. Ce sont deux noms pour la même chose
- B. L'image est un modèle figé ; le conteneur est une instance en cours d'exécution de cette image
- C. Le conteneur est un fichier ; l'image est un processus
- D. L'image ne peut pas être partagée

**Q2.** À quoi sert le Dockerfile ?
- A. À stocker les données d'entraînement
- B. À décrire, instruction par instruction, comment construire l'image
- C. À lancer le conteneur
- D. À remplacer `requirements.txt`

**Q3.** Pourquoi copie-t-on `requirements.txt` et installe-t-on les dépendances **avant** de copier le code ?
- A. Pour que `pip` fonctionne plus vite
- B. Pour profiter du cache : tant que `requirements.txt` ne change pas, la couche d'installation n'est pas reconstruite
- C. C'est une obligation syntaxique
- D. Pour que le code soit chiffré

**Q4.** Que fait `-p 8000:8000` dans `docker run` ?
- A. Il fixe le mot de passe
- B. Il relie le port 8000 de votre PC au port 8000 du conteneur
- C. Il limite la mémoire
- D. Il supprime le conteneur à l'arrêt

**Q5.** Pourquoi Uvicorn est-il lancé avec `--host 0.0.0.0` dans le conteneur ?
- A. Pour que l'API accepte les connexions venant de l'extérieur du conteneur
- B. Pour accélérer le serveur
- C. Pour désactiver les logs
- D. Pour utiliser Windows

**Q6.** Pourquoi fige-t-on `scikit-learn==1.6.1` dans `requirements.txt` ?
- A. Pour réduire la taille de l'image
- B. Parce qu'un `.pkl` doit être rechargé avec la même version de scikit-learn que celle qui l'a créé
- C. Parce que FastAPI l'exige
- D. Pour choisir le port

**Q7.** Quel est le principal risque de sécurité d'un fichier `.pkl` ?
- A. Il est toujours chiffré
- B. Son chargement peut exécuter du code arbitraire : il ne faut charger que des fichiers de confiance
- C. Il consomme trop de CPU
- D. Il ne fonctionne que sous Windows

**Q8.** Que se passe-t-il quand on exécute `docker stop` puis `docker start` sur un conteneur ?
- A. Le conteneur est supprimé puis recréé
- B. Le même conteneur est arrêté puis relancé, sans reconstruire l'image
- C. L'image est reconstruite
- D. Le modèle est réentraîné

**Q9.** Pourquoi exécuter l'application avec `USER 10001` plutôt qu'en root ?
- A. Pour réduire les privilèges : un incident dans l'application a moins de conséquences
- B. Pour installer plus de paquets
- C. Pour changer le port
- D. Pour accélérer le build

**Q10.** Pourquoi tester l'API hors Docker (Tâche 4) avant de construire l'image ?
- A. Docker ne peut pas exécuter de Python
- B. Pour isoler les erreurs d'application des erreurs de conteneurisation : un bug y est plus simple à diagnostiquer
- C. Pour éviter d'écrire un Dockerfile
- D. C'est obligatoire avec FastAPI

### Questions de réflexion

1. Quels problèmes de « ça marche sur ma machine » Docker résout-il pour un projet de machine learning ? Lesquels ne résout-il pas ?
2. Pourquoi a-t-on besoin que l'environnement d'entraînement et celui de service aient les mêmes versions de scikit-learn ? Comment l'automatiser (indice : entraîner **dans** un conteneur) ?
3. Quelle est la différence entre `EXPOSE 8000` dans le Dockerfile et `-p 8000:8000` dans `docker run` ?
4. Quel est l'intérêt de mettre le modèle dans l'image plutôt que de le monter depuis le PC ? Quels sont les inconvénients (taille, réentraînement fréquent) ?
5. Que se passe-t-il pour les fichiers écrits dans un conteneur quand on le supprime ? Comment conserver des données (indice : volumes) ?
6. Quels risques présente le chargement d'un `.pkl` téléchargé sur Internet ?

### Exercice final : publier une version 2.0 du modèle

1. Dans `train.py`, remplacez `RandomForestClassifier(n_estimators=100, ...)` par `RandomForestClassifier(n_estimators=300, max_depth=4, random_state=42)`.
2. Relancez `python train.py` et notez la nouvelle `Test accuracy`.
3. Modifiez la version de l'API dans `app/main.py` (`version="2.0.0"`).
4. Construisez l'image `iris-api:2.0` et observez quelles couches sont en cache.
5. Lancez simultanément l'ancienne et la nouvelle version : `iris-api:1.0` sur le port 8000 et `iris-api:2.0` sur le port 8001.
6. Comparez `/health` des deux conteneurs (accuracy) et leurs prédictions sur les mêmes entrées.
7. **Bonus :** ajoutez un endpoint `GET /version` qui renvoie la version de l'API, reconstruisez `iris-api:2.1` et vérifiez que **seule** la couche de copie du code est reconstruite.
8. **À rendre :** sortie de `docker images iris-api`, de `docker ps` (deux conteneurs) et les deux réponses de `/health`.

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | L'image est le modèle figé ; le conteneur en est une instance en exécution. |
| 2 | **B** | Le Dockerfile décrit la construction de l'image, instruction par instruction. |
| 3 | **B** | Ce qui change rarement va en premier, pour réutiliser les couches en cache. |
| 4 | **B** | `-p hôte:conteneur` publie un port du conteneur sur votre machine. |
| 5 | **A** | `0.0.0.0` accepte les connexions venant de l'extérieur du conteneur ; `127.0.0.1` les refuserait. |
| 6 | **B** | Un modèle sérialisé doit être rechargé avec les mêmes versions de bibliothèques. |
| 7 | **B** | Le dépicklage peut exécuter du code : ne chargez que des fichiers de confiance. |
| 8 | **B** | `stop`/`start` conservent le même conteneur et la même image. |
| 9 | **A** | Un utilisateur non-root limite l'impact d'une faille. |
| 10 | **B** | Tester hors Docker isole les bugs applicatifs des problèmes de conteneurisation. |

---

## Fin de l'atelier

Vous avez terminé l'Atelier 04. Avant de fermer :

- [ ] `docker ps -a` ne montre plus de conteneurs de l'atelier (sauf si vous voulez les garder).
- [ ] L'API conteneurisée a donné les mêmes réponses que l'API locale.
- [ ] Le projet est commité dans Git sans `venv/`.
- [ ] Vous pouvez expliquer, avec vos mots, la différence entre image, conteneur et Dockerfile.
