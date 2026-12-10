# Atelier 03 – Automatiser et planifier des pipelines d'entraînement ML avec Apache Airflow

> **Cours :** MLOps Fundamentals ·
> **Niveau :** Débutant à intermédiaire ·
> **Durée estimée :** 4 h – 4 h 30
> **Dataset :** MovieLens *ml-latest-small* (GroupLens) ·
> **Orchestrateur :** Apache Airflow 3.x
> **Plateforme :** Windows 10/11 avec
> **WSL2 (Ubuntu)** + VS Code. Les utilisateurs Ubuntu/Linux natifs sautent la partie WSL.
> **Continuité :** Lab 1 (GitHub, venv, pre-commit) et Lab 2 (DVC). Le Lab 2 n'est pas requis pour exécuter celui-ci.

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Préparer l'environnement WSL2 et Python](#tâche-1-préparer-lenvironnement-wsl2-et-python)
- [Tâche 2. Installer Apache Airflow](#tâche-2-installer-apache-airflow)
- [Tâche 3. Démarrer Airflow et explorer l'interface](#tâche-3-démarrer-airflow-et-explorer-linterface)
- [Tâche 4. Écrire et exécuter son premier Dag](#tâche-4-écrire-et-exécuter-son-premier-dag)
- [Tâche 5. Découvrir MovieLens et écrire la logique ML testable](#tâche-5-découvrir-movielens-et-écrire-la-logique-ml-testable)
- [Tâche 6. Construire le Dag du pipeline d'entraînement](#tâche-6-construire-le-dag-du-pipeline-dentraînement)
- [Tâche 7. Planifier le pipeline](#tâche-7-planifier-le-pipeline)
- [Tâche 8. Rendre le pipeline robuste](#tâche-8-rendre-le-pipeline-robuste)
- [Tâche 9. Finaliser, tester et versionner](#tâche-9-finaliser-tester-et-versionner)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

Votre équipe a un modèle de recommandation de films. Aujourd'hui, un data scientist le réentraîne « à la main » : il télécharge les données, lance des scripts dans un certain ordre, regarde une métrique et copie le modèle quelque part. C'est lent, non reproductible, et personne ne sait si l'entraînement de cette nuit a réussi. Vous allez remplacer cette routine par un **pipeline orchestré par Apache Airflow** : téléchargement, validation, préparation, entraînement, évaluation, décision de mise en production, le tout **planifié**, **surveillé** et **relançable**.

### Qu'est-ce qu'Airflow ?

Apache Airflow est un orchestrateur de workflows : vous décrivez en **Python** un graphe de tâches (un **Dag**, *Directed Acyclic Graph*), Airflow décide **quand** et **dans quel ordre** les exécuter, relance en cas d'échec, conserve l'historique et fournit une interface web. Airflow **orchestre** ; le calcul lourd est fait par vos scripts, votre cluster ou vos services.

| Concept | Définition |
|---|---|
| **Dag** | Le workflow : un ensemble de tâches et leurs dépendances, sans cycle |
| **Task** | Une unité de travail (une fonction Python, une commande Bash…) |
| **Operator / `@task`** | Modèle de tâche : `BashOperator`, `EmptyOperator`, ou une fonction décorée `@task` (TaskFlow) |
| **Dag run** | Une exécution complète du Dag pour un intervalle de données donné |
| **Task instance** | L'exécution d'une tâche dans un Dag run (avec un état : `success`, `failed`, `up_for_retry`…) |
| **Scheduler** | Décide quelles tâches lancer et quand |
| **Dag processor** | Lit les fichiers `.py` du dossier `dags/` et les enregistre |
| **API server** | Sert l'interface web et l'API ; les tâches communiquent avec lui |
| **Triggerer** | Gère les tâches « en attente » asynchrones (capteurs différables) |
| **Metadata database** | Base qui stocke Dags, runs, états ; SQLite en local, PostgreSQL en production |
| **XCom** | Petits messages échangés entre tâches (chemins, métriques, **pas** les gros datasets) |

### Architecture de l'atelier

```mermaid
flowchart LR
    subgraph WIN["Windows"]
        BR["Navigateur<br/>localhost:8080"]
        VS["VS Code<br/>extension WSL"]
    end
    subgraph WSL["WSL2 - Ubuntu"]
        subgraph AF["airflow standalone"]
            API["API server + UI"]
            SCH["Scheduler"]
            DP["Dag processor"]
            TRG["Triggerer"]
            DB[("SQLite<br/>metadata")]
        end
        DAGS["dags/<br/>movielens_training_pipeline.py"]
        DATA[("data/ et models/")]
    end
    GL[("GroupLens<br/>ml-latest-small.zip")]

    VS -- "edite" --> DAGS
    BR --> API
    DP -- "lit" --> DAGS
    DP --> DB
    SCH --> DB
    SCH -- "lance les tâches" --> DATA
    DATA -- "download_data" --> GL
```

Vous écrivez des fichiers dans `dags/` avec VS Code. Le *Dag processor* les lit, le *scheduler* déclenche les tâches selon le calendrier, et vous pilotez tout depuis le navigateur sur `http://localhost:8080`.

### Le pipeline que vous allez construire

```mermaid
flowchart LR
    A["download_data"] --> B["validate_data"]
    B --> C["prepare_data"]
    C --> D["train_model"]
    D --> E["evaluate_model"]
    E --> F{"decide<br/>RMSE acceptable ?"}
    F -- "oui" --> G["promote_model"]
    F -- "non" --> H["skip_promotion"]
    G --> I["notify"]
    H --> I
```

Le modèle est volontairement simple et sans dépendance lourde : un **modèle de biais** (note moyenne + biais du film + biais de l'utilisateur), évalué par RMSE sur les notes **les plus récentes**. L'objectif de l'atelier est l'**orchestration**, pas la performance du modèle.

### Le dataset MovieLens

*ml-latest-small* est distribué par GroupLens : **100 836 notes** et 3 683 applications de tags sur **9 742 films** par **610 utilisateurs**, entre 1996 et 2018. Fichiers : `ratings.csv` (`userId, movieId, rating, timestamp`, notes de 0,5 à 5 par pas de 0,5), `movies.csv` (`movieId, title, genres`), `links.csv` et `tags.csv`. Il est librement téléchargeable pour la recherche et l'enseignement (voir le README de GroupLens pour les conditions d'usage) ; ne le redistribuez pas sans respecter ses conditions. Taille : environ 1 Mo.

### Objectifs pédagogiques

1. Installer Airflow de façon reproductible (fichier de contraintes) sous WSL2/Ubuntu.
2. Décrire le rôle de chaque composant (scheduler, dag processor, API server, triggerer, base de métadonnées).
3. Écrire un Dag avec l'API **TaskFlow** (`@dag`, `@task`) et des opérateurs classiques.
4. Séparer la logique métier (testable) du fichier Dag.
5. Construire un pipeline ML complet avec validation, branchement conditionnel et paramètres.
6. Planifier : `schedule`, intervalle de données, `catchup`, backfill, `max_active_runs`.
7. Gérer l'échec : retries, callbacks, relance de tâches, lecture des logs.
8. Tester, versionner et préparer le passage en production.

### Base technique

| Composant | Version / remarque |
|---|---|
| Apache Airflow | **3.4.0** (version stable de la documentation officielle à la date de rédaction ; le lab vise la ligne 3.x, `airflow.sdk`) |
| Python | **3.11 à 3.14** pour Airflow 3.4.0 (Ubuntu 24.04 fournit Python 3.12) |
| Installation | `pip` ou `uv` **avec fichier de contraintes** (Poetry et pip-tools ne sont pas supportés officiellement) |
| Windows | Airflow ne tourne pas nativement sous Windows : il faut **WSL2** ou des conteneurs Linux |
| Mode de lancement | `airflow standalone` (**développement uniquement**, SQLite) |
| Autres paquets | `pandas` et `numpy` (déjà installés avec Airflow ou ajoutés), `pytest` |

> ⚠️ Syntaxe Airflow 3 : imports depuis `airflow.sdk` (`dag`, `task`, `Param`), opérateurs standard depuis `airflow.providers.standard...`. Les tutoriels Airflow 1.x/2.x (`from airflow import DAG`, `airflow.operators.bash`, `airflow webserver`) **ne s'appliquent pas** tels quels.

### Livrables

- Airflow installé et accessible sur `http://localhost:8080`.
- Dags `hello_airflow` et `movielens_training_pipeline` visibles, le second exécuté avec succès.
- Modèle promu dans `models/production/` avec son `metadata.json`.
- Tests `pytest` verts, dépôt Git avec un commit final.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Arborescence finale

```text
~/mlops-lab03/
├── env.sh                         # variables d'environnement + activation du venv
├── .venv/                         # environnement virtuel (non versionné)
├── airflow_home/                  # AIRFLOW_HOME : config, base SQLite, logs
│   ├── airflow.cfg
│   └── dags/
│       ├── hello_airflow.py
│       ├── movielens_training_pipeline.py
│       └── ml_lab/{__init__.py, movielens.py}
├── tests/test_movielens.py
├── data/{raw, processed}/         # produits par le pipeline
├── models/{runs, production}/     # produits par le pipeline
└── alerts.log                     # produit en cas d'échec (Tâche 8)
```

> ℹ️ **ZIP compagnon :** `env.sh`, les Dags, le module `ml_lab` et les tests sont fournis dans le ZIP livré avec ce document ; le code est aussi imprimé dans les tâches.

---

## Tâche 1. Préparer l'environnement WSL2 et Python

### Objectif

Disposer d'un shell Ubuntu avec Python ≥ 3.11, d'un dossier projet et d'un environnement virtuel, et connecter VS Code à WSL.

### Explication du concept

Airflow s'appuie sur des fonctionnalités POSIX (Linux/macOS) : sous Windows on utilise **WSL2**, un vrai noyau Linux intégré à Windows. Travaillez dans le système de fichiers Linux (`~/...`), **pas** dans `/mnt/c/...`, nettement plus lent pour les nombreux petits fichiers d'Airflow. Un **environnement virtuel** isole les paquets d'Airflow (des centaines de dépendances) du reste du système.

### Instructions pas à pas

1. **Installer WSL2** (PowerShell **en administrateur**, une seule fois), puis redémarrer Windows. Au premier lancement d'Ubuntu, créez un nom d'utilisateur et un mot de passe Linux.
2. Ouvrir le terminal **Ubuntu** (menu Démarrer → *Ubuntu*).
3. Mettre à jour le système et installer les outils Python.
4. Vérifier la version de Python (≥ 3.11).
5. Créer le dossier projet et l'environnement virtuel.
6. Créer `env.sh`, le charger, vérifier.
7. Installer l'extension **WSL** dans VS Code et ouvrir le dossier depuis Ubuntu.

### Commandes

PowerShell (administrateur), Windows :

```powershell
wsl --install
wsl --list --verbose
```

Terminal Ubuntu :

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip git curl
python3 --version

mkdir -p ~/mlops-lab03/airflow_home/dags/ml_lab ~/mlops-lab03/tests
cd ~/mlops-lab03
python3 -m venv .venv
```

Créez `~/mlops-lab03/env.sh` (par exemple avec `nano env.sh`) :

```bash
# Source this file in EVERY terminal:  source ~/mlops-lab03/env.sh
export MLOPS_LAB_HOME="$HOME/mlops-lab03"
export AIRFLOW_HOME="$MLOPS_LAB_HOME/airflow_home"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export PYTHONPATH="$AIRFLOW_HOME/dags:$PYTHONPATH"
source "$MLOPS_LAB_HOME/.venv/bin/activate"
```

Chargez-le, puis ouvrez VS Code connecté à WSL :

```bash
source ~/mlops-lab03/env.sh
which python
echo "$AIRFLOW_HOME"
code ~/mlops-lab03
```

> Dans VS Code (Windows), installez l'extension **WSL** (Microsoft). `code ~/mlops-lab03` lancé depuis Ubuntu ouvre le projet avec le terminal intégré en Ubuntu (barre d'état verte « WSL: Ubuntu »).

### Résultats attendus

- `wsl --list --verbose` montre une distribution Ubuntu avec `VERSION 2`.
- `python3 --version` affiche **3.11 ou plus** (Ubuntu 24.04 : 3.12.x).
- Après `source env.sh`, l'invite commence par `(.venv)`, `which python` renvoie `/home/<vous>/mlops-lab03/.venv/bin/python` et `$AIRFLOW_HOME` vaut `/home/<vous>/mlops-lab03/airflow_home`.

### Pourquoi est-ce important ?

Un environnement isolé et des variables fixées par un script (`env.sh`) évitent le piège classique d'Airflow : deux terminaux avec des `AIRFLOW_HOME` différents utilisent **deux bases et deux mots de passe différents**.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `wsl --install` ne fait rien / virtualisation | Virtualisation désactivée | Activez-la dans le BIOS/UEFI ; vérifiez *Plateforme de machine virtuelle* dans les fonctionnalités Windows |
| `python3 --version` donne 3.10 (Ubuntu 22.04) | Version trop ancienne pour Airflow 3.4.0 | Utilisez Ubuntu 24.04, ou installez `uv` et créez le venv avec `uv venv --python 3.12` |
| `ensurepip is not available` | `python3-venv` manquant | `sudo apt install python3-venv` puis recréez `.venv` |
| `code: command not found` | VS Code non installé côté Windows / extension WSL absente | Installez VS Code et l'extension WSL, rouvrez Ubuntu |
| Lenteurs extrêmes | Projet sous `/mnt/c/...` | Travaillez dans `~/mlops-lab03` |

---

## Tâche 2. Installer Apache Airflow

### Objectif

Installer Airflow 3.4.0 de façon **reproductible** avec le fichier de contraintes officiel, puis vérifier l'installation.

### Explication du concept

Airflow dépend de centaines de bibliothèques. Un simple `pip install apache-airflow` peut récupérer des versions plus récentes que celles testées et casser l'installation. Pour chaque version d'Airflow **et** chaque version de Python, le projet publie un **fichier de contraintes** qui fixe toutes les dépendances aux versions testées. Vous passez son URL à `pip --constraint`.

### Instructions pas à pas

1. Charger l'environnement (`source env.sh`).
2. Mettre `pip` à jour.
3. Définir `AIRFLOW_VERSION`, déduire `PYTHON_VERSION` et l'URL des contraintes.
4. Installer Airflow, puis `pytest`.
5. Vérifier la version et l'emplacement du dossier des Dags.

### Commandes

```bash
source ~/mlops-lab03/env.sh
python -m pip install --upgrade pip

AIRFLOW_VERSION=3.4.0
PYTHON_VERSION="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
CONSTRAINT_URL="https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"
echo "$CONSTRAINT_URL"

pip install "apache-airflow==${AIRFLOW_VERSION}" --constraint "${CONSTRAINT_URL}"
pip install pytest --constraint "${CONSTRAINT_URL}"

airflow version
airflow config get-value core dags_folder
python -c "import pandas, numpy; print(pandas.__version__, numpy.__version__)"
```

> Gardez ces trois variables pour la suite : si vous ouvrez un nouveau terminal, vous n'avez plus à les redéfinir tant que vous n'installez rien de nouveau.

### Résultats attendus

- L'URL affichée finit par `constraints-3.4.0/constraints-3.12.txt` (ou votre version de Python).
- L'installation dure quelques minutes.
- `airflow version` affiche `3.4.0`.
- `airflow config get-value core dags_folder` affiche `/home/<vous>/mlops-lab03/airflow_home/dags`. Le fichier `airflow_home/airflow.cfg` est créé à la première commande `airflow`.
- `pandas` et `numpy` s'importent (ils sont installés avec Airflow).

### Pourquoi est-ce important ?

Le fichier de contraintes est la **traçabilité de l'environnement** : même logique que `dvc.lock` dans le Lab 2, mais pour les paquets. Il évite l'échec d'installation le plus fréquent.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `404 Client Error: Not Found for url: …constraints-3.xx.txt` | Python non supporté par cette version d'Airflow (ex. 3.10 ou 3.15 pour la 3.4.0) | Recréez le venv avec un Python 3.11–3.14 |
| Conflits de dépendances | `--constraint` oublié | Réinstallez avec le fichier de contraintes |
| `externally-managed-environment` | `pip` hors du venv | Vérifiez `(.venv)` dans l'invite ; `source env.sh` |
| Installation très longue / échec réseau | Connexion instable | Relancez la même commande (pip reprend le cache) |
| `airflow: command not found` | venv non actif | `source ~/mlops-lab03/env.sh` |
| Autre version stable disponible | Documentation mise à jour | Adaptez `AIRFLOW_VERSION` (même ligne 3.x) ; consultez la page « Quick Start » officielle |

---

## Tâche 3. Démarrer Airflow et explorer l'interface

### Objectif

Lancer Airflow avec `airflow standalone`, se connecter à l'interface, identifier les composants et utiliser la CLI.

### Explication du concept

`airflow standalone` initialise la base de métadonnées, crée l'utilisateur `admin` et démarre en un seul processus **API server, scheduler, Dag processor et triggerer** sur SQLite. C'est pratique pour apprendre et développer, **jamais pour la production**.

```mermaid
sequenceDiagram
    participant U as Vous
    participant DP as Dag processor
    participant DB as Base de métadonnées
    participant S as Scheduler
    participant W as Exécution de la tâche
    U->>DP: dépose un fichier .py dans dags/
    DP->>DB: enregistre le Dag (version sérialisée)
    S->>DB: lit le calendrier, crée un Dag run
    S->>W: lance la tâche quand ses dépendances sont satisfaites
    W->>DB: écrit l'état, les logs, les XComs
    U->>DB: consulte l'état via l'API server (UI)
```

### Instructions pas à pas

1. **Terminal 1** : charger l'environnement et lancer `airflow standalone` ; **laissez-le tourner**.
2. Repérer le mot de passe de l'utilisateur `admin` dans la sortie.
3. Ouvrir `http://localhost:8080` dans le navigateur Windows et se connecter.
4. Visiter la page des Dags (vide : les exemples sont désactivés).
5. **Terminal 2** (nouveau terminal Ubuntu) : charger l'environnement et tester la CLI.

### Commandes

Terminal 1 :

```bash
source ~/mlops-lab03/env.sh
airflow standalone
```

Si le mot de passe n'apparaît plus (démarrages suivants) :

```bash
cat "$AIRFLOW_HOME/simple_auth_manager_passwords.json.generated"
```

Terminal 2 :

```bash
source ~/mlops-lab03/env.sh
airflow dags list
airflow dags list-import-errors
airflow config list --defaults | head -n 20
```

### Résultats attendus

- La sortie du terminal 1 contient une ligne du type `Simple auth manager | Password for user 'admin': <mot-de-passe>` puis `standalone | Airflow is ready`. Un avertissement sur `SimpleAuthManager` et le mode « production » est attendu en local.
- L'interface web demande un identifiant (`admin`) et le mot de passe, puis affiche la liste des Dags **vide** (« No Dags found » ou équivalent).
- `airflow dags list` n'affiche aucun Dag ; `list-import-errors` indique `No data found`.
- `Ctrl+C` dans le terminal 1 arrête tous les composants (ne le faites pas maintenant).

### Pourquoi est-ce important ?

Savoir quel composant fait quoi permet de diagnostiquer : un Dag absent de l'UI est un souci du **Dag processor**, une tâche qui ne démarre pas relève du **scheduler**, une page qui ne répond pas de l'**API server**.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `localhost:8080` inaccessible depuis Windows | Redirection WSL non active ou port occupé | `wsl --shutdown` puis rouvrez Ubuntu ; ou accédez via l'IP donnée par `hostname -I` |
| Mot de passe introuvable / refusé | `AIRFLOW_HOME` différent entre terminaux | `source env.sh` partout ; lisez le fichier `…passwords.json.generated` |
| `Address already in use` | Autre instance Airflow active | `pkill -f airflow` puis relancez |
| Le terminal 1 est bloqué | Comportement normal (processus au premier plan) | Utilisez un second terminal |
| Les commandes `airflow` du terminal 2 ne voient rien | Mauvais `AIRFLOW_HOME` | `echo $AIRFLOW_HOME` doit être identique dans les deux terminaux |

---

## Tâche 4. Écrire et exécuter son premier Dag

### Objectif

Créer un Dag minimal avec un opérateur Bash et deux tâches Python, l'exécuter et lire ses logs et son XCom.

### Explication du concept

Un fichier Python placé dans `dags/` et contenant un Dag est détecté par le Dag processor. L'API **TaskFlow** transforme une fonction décorée `@task` en tâche ; la valeur renvoyée est transmise automatiquement à la tâche suivante via **XCom**. L'opérateur `>>` définit l'ordre. `schedule=None` signifie « exécution manuelle uniquement ».

### Instructions pas à pas

1. Créer `airflow_home/dags/hello_airflow.py`.
2. Vérifier qu'il n'y a pas d'erreur d'import.
3. Le tester en ligne de commande (`airflow dags test`), sans scheduler.
4. L'activer et le déclencher depuis l'UI.
5. Ouvrir les logs et l'onglet XCom.

### Commandes

Créez `~/mlops-lab03/airflow_home/dags/hello_airflow.py` :

```python
"""Dag 'hello_airflow': first Dag of Atelier 03."""
import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task


@dag(
    dag_id="hello_airflow",
    schedule=None,                      # manual runs only
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["atelier03"],
)
def hello_airflow():
    say_hello = BashOperator(task_id="say_hello", bash_command="echo 'Bonjour depuis Airflow' && date")

    @task
    def produce() -> int:
        import sys
        print(f"Python {sys.version}")
        return 42

    @task
    def consume(value: int) -> None:
        print(f"Valeur recue via XCom : {value}")

    say_hello >> consume(produce())


hello_airflow()
```

```bash
cd ~/mlops-lab03
airflow dags list-import-errors
airflow dags reserialize
airflow dags list
airflow dags test hello_airflow
```

Puis dans l'UI : *Dags* → `hello_airflow` → interrupteur d'activation → **Trigger** → suivre le run.

### Résultats attendus

- `airflow dags list` affiche `hello_airflow` (le Dag processor peut mettre jusqu'à quelques minutes à détecter un nouveau fichier ; `airflow dags reserialize` force la prise en compte).
- `airflow dags test hello_airflow` exécute les trois tâches localement : on lit `Bonjour depuis Airflow`, la date, `Python 3.x…` puis `Valeur recue via XCom : 42`, et le run se termine en état `success`.
- Dans l'UI, le run est vert ; la vue **Graph** montre `say_hello → consume`, `produce → consume` (le Dag est un graphe, pas une simple liste) ; l'onglet **XCom** de `produce` affiche `42`.

### Pourquoi est-ce important ?

C'est la boucle de développement quotidienne : *écrire → `list-import-errors` → `dags test` → UI*. `dags test` donne un retour rapide sans attendre le scheduler.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Le Dag n'apparaît pas | Fichier mal placé ou délai de détection | Chemin = `$AIRFLOW_HOME/dags`; `airflow dags reserialize` ; patientez |
| `ModuleNotFoundError: airflow.sdk` | Mauvais environnement / version | `source env.sh` ; `airflow version` doit afficher 3.x |
| `ModuleNotFoundError: airflow.operators.bash` | Import de style Airflow 2 | Utilisez `airflow.providers.standard.operators.bash` |
| Dag en erreur d'import dans l'UI | Erreur de syntaxe | `airflow dags list-import-errors` montre la trace |
| Le run reste `queued` | Dag désactivé ou scheduler arrêté | Activez le Dag ; vérifiez le terminal 1 |

---

## Tâche 5. Découvrir MovieLens et écrire la logique ML testable

### Objectif

Télécharger MovieLens, l'inspecter, puis écrire la logique du pipeline dans un module Python **indépendant d'Airflow** et la valider avec `pytest`.

### Explication du concept

**Bonne pratique :** le fichier Dag décrit l'**orchestration** (quoi, dans quel ordre, quand) ; la logique métier vit dans un module importable, testé sans lancer Airflow. Le fichier Dag est ré-analysé très souvent par le Dag processor : il doit rester léger (pas de téléchargement ni de calcul à l'import).

Le module contient les étapes : téléchargement idempotent, **validation** (schéma, valeurs, volume), préparation avec **découpage temporel** (les notes les plus récentes forment le test, comme en production où l'on prédit le futur), entraînement du modèle de biais, évaluation (RMSE du modèle vs RMSE d'un modèle naïf « moyenne globale »), règle de promotion et « registre » minimal.

### Instructions pas à pas

1. Télécharger le dataset à la main et inspecter les fichiers.
2. Créer `ml_lab/__init__.py` (fichier vide) et `ml_lab/movielens.py`.
3. Créer `tests/test_movielens.py`.
4. Lancer `pytest`.

### Commandes

```bash
source ~/mlops-lab03/env.sh
cd ~/mlops-lab03
mkdir -p data/raw && cd data/raw
curl -O https://files.grouplens.org/datasets/movielens/ml-latest-small.zip
python -c "import zipfile; zipfile.ZipFile('ml-latest-small.zip').extractall('.')"
ls ml-latest-small
head -n 4 ml-latest-small/ratings.csv
head -n 3 ml-latest-small/movies.csv
wc -l ml-latest-small/ratings.csv
cd ~/mlops-lab03
touch airflow_home/dags/ml_lab/__init__.py
```

Créez `airflow_home/dags/ml_lab/movielens.py` :

```python
"""Business logic of the MovieLens training pipeline (plain Python, no Airflow import).

Keeping the logic outside the Dag file makes it testable with pytest and reusable.
"""
import json
import os
import shutil
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

MOVIELENS_URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"
REQUIRED_FILES = {
    "ratings.csv": ["userId", "movieId", "rating", "timestamp"],
    "movies.csv": ["movieId", "title", "genres"],
}


def lab_home() -> Path:
    """Root folder of the lab (data, models, alerts). Override with MLOPS_LAB_HOME."""
    return Path(os.environ.get("MLOPS_LAB_HOME", Path.home() / "mlops-lab03"))


def download_movielens(raw_dir: Path, url: str = MOVIELENS_URL, force: bool = False) -> str:
    """Download and unzip ml-latest-small. Idempotent: skips if already present."""
    raw_dir = Path(raw_dir)
    target = raw_dir / "ml-latest-small"
    if (target / "ratings.csv").exists() and not force:
        print(f"[download] already present: {target}")
        return str(target)
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / "ml-latest-small.zip"
    print(f"[download] {url}")
    urllib.request.urlretrieve(url, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
        if bad:
            raise ValueError(f"Corrupted zip, first bad member: {bad}")
        zf.extractall(raw_dir)
    print(f"[download] extracted to {target}")
    return str(target)


def validate_movielens(data_dir: str, min_rows: int = 1000) -> dict:
    """Data-quality gate. Raises ValueError so that the Airflow task fails (and retries)."""
    data_dir = Path(data_dir)
    stats = {}
    for fname, cols in REQUIRED_FILES.items():
        path = data_dir / fname
        if not path.exists():
            raise ValueError(f"Missing file: {path}")
        df = pd.read_csv(path)
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise ValueError(f"{fname}: missing columns {missing}")
        stats[fname.replace(".csv", "_rows")] = int(len(df))
    ratings = pd.read_csv(data_dir / "ratings.csv")
    if len(ratings) < min_rows:
        raise ValueError(f"Too few ratings: {len(ratings)} < {min_rows}")
    if ratings["rating"].isna().any():
        raise ValueError("Null ratings found")
    if not ratings["rating"].between(0.5, 5.0).all():
        raise ValueError("Ratings outside the range [0.5, 5.0]")
    stats["n_users"] = int(ratings["userId"].nunique())
    stats["n_movies"] = int(ratings["movieId"].nunique())
    print(f"[validate] OK {stats}")
    return stats


def prepare_dataset(data_dir: str, out_dir: Path, min_user_ratings: int = 20,
                    test_ratio: float = 0.2) -> dict:
    """Filter users, then split by time: the most recent ratings become the test set."""
    ratings = pd.read_csv(Path(data_dir) / "ratings.csv")
    n_before = len(ratings)
    counts = ratings.groupby("userId")["rating"].transform("size")
    ratings = ratings[counts >= min_user_ratings].sort_values("timestamp").reset_index(drop=True)
    cut = int(len(ratings) * (1 - test_ratio))
    train, test = ratings.iloc[:cut], ratings.iloc[cut:]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    train_path, test_path = out_dir / "train.csv", out_dir / "test.csv"
    train.to_csv(train_path, index=False, lineterminator="\n")
    test.to_csv(test_path, index=False, lineterminator="\n")
    info = {"train_path": str(train_path), "test_path": str(test_path),
            "n_train": int(len(train)), "n_test": int(len(test)),
            "n_removed": int(n_before - len(ratings))}
    print(f"[prepare] {info}")
    return info


def train_bias_model(train_path: str, model_path: Path, reg_item: float = 10.0,
                     reg_user: float = 15.0) -> dict:
    """Baseline recommender: rating = global mean + item bias + user bias (regularised)."""
    train = pd.read_csv(train_path)
    mu = float(train["rating"].mean())
    g = train.groupby("movieId")["rating"]
    item_bias = ((g.sum() - g.size() * mu) / (g.size() + reg_item))
    train = train.assign(item_b=train["movieId"].map(item_bias))
    resid = train["rating"] - mu - train["item_b"]
    gu = resid.groupby(train["userId"])
    user_bias = gu.sum() / (gu.size() + reg_user)
    model = {
        "global_mean": mu,
        "item_bias": {str(k): float(v) for k, v in item_bias.items()},
        "user_bias": {str(k): float(v) for k, v in user_bias.items()},
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "n_train": int(len(train)),
    }
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(json.dumps(model), encoding="utf-8")
    print(f"[train] mu={mu:.3f}, {len(item_bias)} items, {len(user_bias)} users -> {model_path}")
    return {"model_path": str(model_path), "global_mean": mu}


def predict(model: dict, user_id: int, movie_id: int) -> float:
    p = (model["global_mean"]
         + model["item_bias"].get(str(movie_id), 0.0)
         + model["user_bias"].get(str(user_id), 0.0))
    return float(np.clip(p, 0.5, 5.0))


def evaluate_model(model_path: str, test_path: str) -> dict:
    """RMSE of the model and of the 'always predict the global mean' baseline."""
    model = json.loads(Path(model_path).read_text(encoding="utf-8"))
    test = pd.read_csv(test_path)
    preds = np.array([predict(model, u, m) for u, m in zip(test["userId"], test["movieId"])])
    rmse = float(np.sqrt(np.mean((test["rating"].to_numpy() - preds) ** 2)))
    base = float(np.sqrt(np.mean((test["rating"].to_numpy() - model["global_mean"]) ** 2)))
    metrics = {"rmse": round(rmse, 4), "baseline_rmse": round(base, 4), "n_test": int(len(test))}
    print(f"[evaluate] {metrics}")
    return metrics


def should_promote(metrics: dict, max_rmse: float) -> bool:
    """Promotion rule: better than the naive baseline AND under the quality threshold."""
    return metrics["rmse"] < metrics["baseline_rmse"] and metrics["rmse"] <= max_rmse


def promote_model(model_path: str, metrics: dict, prod_dir: Path) -> str:
    """Copy the model to the 'production' folder with a metadata file (a mini registry)."""
    prod_dir = Path(prod_dir)
    prod_dir.mkdir(parents=True, exist_ok=True)
    dst = prod_dir / "bias_model.json"
    shutil.copy(model_path, dst)
    meta = {**metrics, "promoted_at": datetime.now(timezone.utc).isoformat()}
    (prod_dir / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"[promote] {dst}")
    return str(dst)
```

Créez `tests/test_movielens.py` :

```python
"""Unit tests of the pipeline logic (no Airflow needed).  Run: pytest -q tests/"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "airflow_home" / "dags"))
from ml_lab import movielens as ml  # noqa: E402


@pytest.fixture()
def fake_movielens(tmp_path):
    rng = np.random.default_rng(0)
    n = 3000
    ratings = pd.DataFrame({
        "userId": rng.integers(1, 61, n),
        "movieId": rng.integers(1, 101, n),
        "rating": rng.choice([0.5, 1, 2, 3, 3.5, 4, 4.5, 5], n),
        "timestamp": np.sort(rng.integers(900_000_000, 1_500_000_000, n)),
    })
    movies = pd.DataFrame({"movieId": range(1, 101), "title": [f"M{i}" for i in range(1, 101)],
                           "genres": "Drama"})
    ratings.to_csv(tmp_path / "ratings.csv", index=False)
    movies.to_csv(tmp_path / "movies.csv", index=False)
    return tmp_path


def test_validate_ok(fake_movielens):
    assert ml.validate_movielens(str(fake_movielens))["n_users"] > 0


def test_validate_rejects_bad_rating(fake_movielens):
    df = pd.read_csv(fake_movielens / "ratings.csv")
    df.loc[0, "rating"] = 9
    df.to_csv(fake_movielens / "ratings.csv", index=False)
    with pytest.raises(ValueError):
        ml.validate_movielens(str(fake_movielens))


def test_full_cycle(fake_movielens, tmp_path):
    prep = ml.prepare_dataset(str(fake_movielens), tmp_path / "proc", min_user_ratings=5)
    assert prep["n_train"] > prep["n_test"] > 0
    train_ts = pd.read_csv(prep["train_path"])["timestamp"].max()
    test_ts = pd.read_csv(prep["test_path"])["timestamp"].min()
    assert train_ts <= test_ts
    model = ml.train_bias_model(prep["train_path"], tmp_path / "m.json")
    metrics = ml.evaluate_model(model["model_path"], prep["test_path"])
    assert metrics["rmse"] > 0
    dst = ml.promote_model(model["model_path"], metrics, tmp_path / "prod")
    assert Path(dst).exists()


def test_should_promote():
    assert ml.should_promote({"rmse": 0.9, "baseline_rmse": 1.0}, 1.1)
    assert not ml.should_promote({"rmse": 1.2, "baseline_rmse": 1.3}, 1.1)
    assert not ml.should_promote({"rmse": 1.0, "baseline_rmse": 0.9}, 1.1)
```

```bash
cd ~/mlops-lab03
pytest -q tests/
```

### Résultats attendus

- `ls` liste `README.txt links.csv movies.csv ratings.csv tags.csv`.
- `head` de `ratings.csv` : en-tête `userId,movieId,rating,timestamp` suivi de lignes comme `1,1,4.0,964982703`.
- `wc -l` donne **100837** (100 836 notes + l'en-tête).
- `pytest` : `4 passed` (les tests utilisent des données synthétiques ; le vrai dataset n'est pas nécessaire).

### Pourquoi est-ce important ?

Un pipeline planifié s'exécute **sans vous** : chaque bug découvert la nuit coûte cher. Tester la logique en local, rapidement, avant de l'orchestrer est la pratique MLOps de base. Le **découpage temporel** évite la fuite de données (entraîner sur le futur pour prédire le passé).

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `curl: (6) Could not resolve host` | Pas d'accès Internet depuis WSL | Vérifiez le réseau/proxy ; téléchargez le zip sous Windows et copiez-le dans `data/raw` |
| `ModuleNotFoundError: ml_lab` (pytest) | `PYTHONPATH` non défini | `source env.sh` ; le test ajoute aussi le chemin lui-même |
| `FAILED … test_full_cycle` | Fichier copié partiellement | Recopiez le module intégralement |
| `ParserError` à la lecture du CSV | Zip mal extrait | Supprimez `data/raw` et recommencez |

---

## Tâche 6. Construire le Dag du pipeline d'entraînement

### Objectif

Orchestrer les étapes de la Tâche 5 dans un Dag avec dépendances, paramètres, branchement conditionnel et opérateur Bash final, puis l'exécuter de bout en bout.

### Explication du concept

- **TaskFlow et XCom :** chaque `@task` renvoie un petit objet (chemins, métriques). Les **données volumineuses restent sur disque** ; on ne passe que leurs chemins.
- **`params` :** valeurs par défaut modifiables au déclenchement manuel (formulaire dans l'UI) ; accessibles dans la tâche via l'argument `params`.
- **Branchement :** `@task.branch` renvoie le `task_id` à exécuter ; l'autre branche est *skipped*.
- **`trigger_rule`:** `notify` est en aval des deux branches ; avec la règle par défaut (`all_success`) il serait sauté. `none_failed_min_one_success` signifie « aucune tâche amont en échec et au moins une réussie ».
- **`retries` / `retry_delay` / `on_failure_callback`** sont définis une fois dans `default_args`.
- **Idempotence :** relancer le Dag ne doit pas produire d'effets de bord incorrects (le téléchargement saute si les données existent ; chaque entraînement écrit un fichier distinct par `run_id`).

### Instructions pas à pas

1. Créer `airflow_home/dags/movielens_training_pipeline.py`.
2. Vérifier les erreurs d'import et visualiser le graphe en CLI.
3. Tester le Dag complet avec `airflow dags test`.
4. Le déclencher depuis l'UI avec le formulaire de paramètres.
5. Examiner : vue Graph, logs de chaque tâche, XComs, fichiers produits.

### Commandes

Créez `airflow_home/dags/movielens_training_pipeline.py` :

```python
"""Dag 'movielens_training_pipeline': scheduled ML training pipeline on MovieLens."""
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import Param, dag, task

from ml_lab import movielens as ml


def alert_on_failure(context):
    """Failure callback: append a line to an alerts file (replace by e-mail/Slack in real life)."""
    ti = context["task_instance"]
    alerts = ml.lab_home() / "alerts.log"
    alerts.parent.mkdir(parents=True, exist_ok=True)
    with alerts.open("a", encoding="utf-8") as f:
        f.write(f"FAILED dag={ti.dag_id} task={ti.task_id} run={context['run_id']}\n")


@dag(
    dag_id="movielens_training_pipeline",
    description="Download, validate, prepare, train, evaluate and promote a MovieLens model",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "mlops-student",
        "retries": 2,
        "retry_delay": timedelta(seconds=20),
        "on_failure_callback": alert_on_failure,
    },
    params={
        "min_user_ratings": Param(20, type="integer", minimum=1, description="Minimum ratings per user"),
        "max_rmse": Param(1.10, type="number", description="Promotion threshold on test RMSE"),
        "simulate_failure": Param(False, type="boolean", description="Force a failure in validate_data"),
    },
    tags=["mlops", "movielens", "atelier03"],
)
def movielens_training_pipeline():
    home = ml.lab_home()

    @task
    def download_data() -> str:
        return ml.download_movielens(home / "data" / "raw")

    @task
    def validate_data(data_dir: str, params=None) -> dict:
        if params and params.get("simulate_failure"):
            raise RuntimeError("Simulated failure requested through the simulate_failure param")
        return ml.validate_movielens(data_dir)

    @task
    def prepare_data(data_dir: str, stats: dict, params=None) -> dict:
        print(f"Validated input: {stats}")
        return ml.prepare_dataset(data_dir, home / "data" / "processed",
                                  min_user_ratings=params["min_user_ratings"])

    @task
    def train_model(prep: dict, run_id=None) -> str:
        model_path = home / "models" / "runs" / f"{run_id}.json"
        return ml.train_bias_model(prep["train_path"], model_path)["model_path"]

    @task
    def evaluate_model(model_path: str, prep: dict) -> dict:
        return ml.evaluate_model(model_path, prep["test_path"])

    @task.branch
    def decide(metrics: dict, params=None) -> str:
        ok = ml.should_promote(metrics, params["max_rmse"])
        print(f"Metrics={metrics} -> promote={ok}")
        return "promote_model" if ok else "skip_promotion"

    @task
    def promote_model(model_path: str, metrics: dict) -> str:
        return ml.promote_model(model_path, metrics, home / "models" / "production")

    skip_promotion = EmptyOperator(task_id="skip_promotion")

    notify = BashOperator(
        task_id="notify",
        bash_command="echo 'Pipeline finished for logical date {{ ds }}'",
        trigger_rule="none_failed_min_one_success",
    )

    data_dir = download_data()
    stats = validate_data(data_dir)
    prep = prepare_data(data_dir, stats)
    model = train_model(prep)
    metrics = evaluate_model(model, prep)
    branch = decide(metrics)
    promoted = promote_model(model, metrics)
    branch >> [promoted, skip_promotion]
    [promoted, skip_promotion] >> notify


movielens_training_pipeline()
```

```bash
cd ~/mlops-lab03
airflow dags list-import-errors
airflow dags reserialize
airflow dags list
airflow dags test movielens_training_pipeline

ls -R data/processed models | head -n 30
cat models/production/metadata.json
```

Dans l'UI : *Dags* → `movielens_training_pipeline` → **Trigger** (le formulaire propose `min_user_ratings`, `max_rmse`, `simulate_failure`) → **Trigger** → ouvrir la vue **Graph**, cliquer sur chaque tâche → *Logs* et *XCom*.

### Résultats attendus

- `list-import-errors` : `No data found`. `dags list` contient `movielens_training_pipeline` avec le tag `atelier03`.
- Dans les logs de `dags test` (lignes `[download]`, `[validate]`, `[prepare]`, `[train]`, `[evaluate]`, `[promote]`) :
  - `[validate] OK {'ratings_rows': 100836, 'movies_rows': 9742, 'n_users': 610, 'n_movies': 9724}` (le nombre de films **notés** peut différer du nombre de films du catalogue : 9 724 films ont au moins une note, 9 742 existent dans `movies.csv`) ;
  - `[prepare]` : `n_train` ≈ 80 % et `n_test` ≈ 20 % des notes restantes après filtrage ; `n_removed` = 0 avec le seuil de 20 notes (chaque utilisateur MovieLens en a au moins 20) ;
  - `[evaluate]` : un dictionnaire `{'rmse': …, 'baseline_rmse': …, 'n_test': …}`. **Valeurs indicatives :** le RMSE du modèle de biais est généralement plus bas que celui de la moyenne globale (l'ordre de grandeur est autour de 1). Notez **vos** valeurs : elles servent de référence pour la suite.
- `models/production/bias_model.json` et `metadata.json` existent si le RMSE est inférieur à la baseline et à `max_rmse` ; sinon la branche `skip_promotion` est exécutée et le log de `decide` l'indique (`promote=False`).
- Dans l'UI : toutes les tâches vertes, sauf `skip_promotion` ou `promote_model` (rose/*skipped*) selon la décision ; `notify` affiche `Pipeline finished for logical date <YYYY-MM-DD>`.
- Dans l'onglet XCom de `evaluate_model` : le dictionnaire de métriques.

### Pourquoi est-ce important ?

C'est le cœur de l'automatisation ML : une **porte qualité** (validation des données, seuil de métrique) décide seule de la mise en production. Chaque exécution est historisée (logs, paramètres, métriques) : on peut auditer ce qui a été promu et pourquoi.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: ml_lab` à l'import du Dag | `__init__.py` manquant ou dossier incorrect | Vérifiez `dags/ml_lab/__init__.py` ; `PYTHONPATH` via `env.sh` ; redémarrez `airflow standalone` après avoir changé les variables |
| Dag absent de l'UI | Délai de détection | `airflow dags reserialize` ; regardez les erreurs d'import dans l'UI |
| `notify` en *skipped* | `trigger_rule` par défaut | Gardez `trigger_rule="none_failed_min_one_success"` |
| `TypeError: … unexpected keyword 'params'` | Signature de tâche modifiée | Conservez `params=None` comme dans le code fourni |
| `validate_data` échoue : `Too few ratings` | Téléchargement incomplet | Supprimez `data/raw/ml-latest-small*` et relancez |
| Tâche `download_data` : erreur réseau | Pas d'Internet | Copiez le zip dans `data/raw` et extrayez-le (Tâche 5) : l'étape saute alors le téléchargement |

---

## Tâche 7. Planifier le pipeline

### Objectif

Comprendre `schedule`, l'intervalle de données, `catchup` et le backfill, puis observer des exécutions **automatiques** du pipeline.

### Explication du concept

- **`schedule`** : preset (`@daily`, `@hourly`, `@weekly`), expression **cron** (`0 2 * * *` = tous les jours à 02:00 UTC), ou `None` (manuel).
- **Intervalle de données** : un run planifié « traite » une période. Un run `@daily` pour le 3 décembre couvre `[3 déc 00:00 ; 4 déc 00:00[` et **démarre à la fin de l'intervalle**, donc le 4 décembre à 00:00. `{{ ds }}` donne la date logique (début de l'intervalle).
- **`start_date`** : début du calendrier ; **`catchup=False`** : ne pas rattraper les intervalles passés manquants. Avec `catchup=True`, Airflow créerait un run par intervalle depuis `start_date`.
- **Backfill** : exécuter volontairement le Dag sur des intervalles passés (retraitement historique).
- **`max_active_runs=1`** : un seul run à la fois (évite que deux entraînements écrasent les mêmes fichiers).

| Expression | Signification |
|---|---|
| `@daily` | Tous les jours à minuit UTC |
| `@hourly` | Toutes les heures |
| `0 2 * * 1` | Lundi à 02:00 UTC |
| `*/5 * * * *` | Toutes les 5 minutes (utile pour la démonstration) |
| `None` | Jamais automatiquement |

```mermaid
flowchart LR
    I1["Intervalle<br/>J-2 à J-1"] --> R1["Run déclenché<br/>à J-1"]
    I2["Intervalle<br/>J-1 à J"] --> R2["Run déclenché<br/>à J"]
    I3["Intervalle<br/>J à J+1"] --> R3["Run déclenché<br/>à J+1"]
    R1 --> R2 --> R3
```

Un run n'est lancé qu'une fois son intervalle terminé ; avec `max_active_runs=1` les runs se suivent.

### Instructions pas à pas

1. Dans `movielens_training_pipeline.py`, remplacer `schedule="@daily"` par `schedule="*/5 * * * *"`.
2. Forcer la relecture du fichier et activer le Dag dans l'UI.
3. Attendre deux exécutions automatiques et comparer leurs **dates logiques**.
4. Créer un **backfill** sur quelques jours passés.
5. Revenir à `@daily` (ou à un cron nocturne) et mettre le Dag en pause.

### Commandes

```bash
cd ~/mlops-lab03
sed -i 's|schedule="@daily"|schedule="*/5 * * * *"|' airflow_home/dags/movielens_training_pipeline.py
grep -n "schedule=" airflow_home/dags/movielens_training_pipeline.py
airflow dags reserialize
airflow dags unpause movielens_training_pipeline
```

Attendez 10 minutes environ, regardez les runs dans l'UI (colonne *Run type* = `scheduled`). Puis un backfill (CLI Airflow 3 ; consultez `airflow backfill create --help` si l'option diffère dans votre version) :

```bash
airflow backfill create --dag-id movielens_training_pipeline --from-date 2026-11-01 --to-date 2026-11-03
```

Pour revenir à une planification quotidienne et mettre en pause :

```bash
sed -i 's|schedule="\*/5 \* \* \* \*"|schedule="0 2 * * *"|' airflow_home/dags/movielens_training_pipeline.py
airflow dags reserialize
airflow dags pause movielens_training_pipeline
grep -n "schedule=" airflow_home/dags/movielens_training_pipeline.py
```

### Résultats attendus

- Après activation, un premier run `scheduled` apparaît à la prochaine échéance de 5 minutes, puis un second 5 minutes plus tard ; leurs dates logiques (intervalle de données) sont **consécutives** (décalées de 5 minutes).
- Les runs suivants se terminent plus vite : `download_data` journalise `already present`.
- Le backfill crée des runs de type `backfill` pour la période demandée ; avec `max_active_runs=1` ils s'exécutent l'un après l'autre.
- La dernière commande affiche `schedule="0 2 * * *"` ; le Dag est en pause (aucun nouveau run).

### Pourquoi est-ce important ?

Les erreurs de planification sont subtiles : confondre date logique et date d'exécution, ou laisser `catchup=True` par erreur, peut déclencher des centaines d'entraînements d'un coup. Comprendre l'intervalle de données est indispensable pour des pipelines **reproductibles**.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Aucun run automatique | Dag en pause | `airflow dags unpause …` ou interrupteur dans l'UI |
| Le run démarre « en retard » d'un intervalle | Comportement normal (fin d'intervalle) | Voir l'encadré sur l'intervalle de données |
| Des dizaines de runs apparaissent | `catchup=True` | Mettez `catchup=False` |
| Deux runs écrasent les mêmes fichiers | `max_active_runs` non limité | Gardez `max_active_runs=1` |
| `airflow backfill create` inconnu | Version/CLI différente | `airflow backfill --help` ; ou lancez le backfill depuis l'UI du Dag |
| Le `sed` ne change rien | Chaîne différente dans le fichier | `grep -n schedule` puis éditez à la main dans VS Code |

---

## Tâche 8. Rendre le pipeline robuste

### Objectif

Provoquer des échecs volontaires, observer les **retries**, le **callback d'alerte**, relancer une tâche, et vérifier la **porte qualité** (non-promotion).

### Explication du concept

Un pipeline fiable suppose que les échecs arrivent. Airflow propose : **retries** (échecs transitoires : réseau), **callbacks** (prévenir quelqu'un), états explicites (`failed`, `up_for_retry`, `upstream_failed`), et la possibilité de **relancer seulement** les tâches échouées (*Clear*) sans refaire celles qui ont réussi. Le paramètre `simulate_failure` imite une donnée invalide qui bloque la validation : le modèle en production ne doit alors **pas** être modifié.

### Instructions pas à pas

1. Mettre le Dag en pause s'il tourne encore, puis le déclencher **à la main** avec `simulate_failure = true`.
2. Observer les tentatives de `validate_data` (retries) puis son échec et l'état `upstream_failed` des tâches en aval.
3. Lire le fichier `alerts.log` et vérifier que le modèle en production n'a pas changé.
4. Relancer un run avec `simulate_failure = false`, ou utiliser **Clear task** sur `validate_data`.
5. Tester la porte qualité : déclencher avec `max_rmse = 0.5`.

### Commandes

```bash
cd ~/mlops-lab03
ls -l models/production/
cat models/production/metadata.json

airflow dags trigger movielens_training_pipeline --conf '{"simulate_failure": true}'
```

Attendez environ 1 minute (2 retries espacés de 20 s), puis :

```bash
cat alerts.log
ls -l models/production/

airflow dags trigger movielens_training_pipeline --conf '{"max_rmse": 0.5}'
```

### Résultats attendus

- Dans l'UI, `validate_data` passe par `up_for_retry` (jaune) deux fois, puis `failed` (rouge) ; `prepare_data`, `train_model`… sont en `upstream_failed` (orange). Les logs de la tâche montrent `RuntimeError: Simulated failure requested through the simulate_failure param`.
- `alerts.log` contient une ligne `FAILED dag=movielens_training_pipeline task=validate_data run=<run_id>`.
- `models/production/` est **inchangé** (même date de modification) : l'échec n'a pas altéré le modèle en production.
- Avec `max_rmse = 0.5` (trop strict), le run **réussit** mais `decide` choisit `skip_promotion`: `promote_model` est ignorée et `metadata.json` conserve l'ancienne date de promotion.
- Après *Clear task* sur `validate_data` d'un run échoué (avec `simulate_failure` à `false` pour un nouveau run), les tâches aval s'exécutent à leur tour.

> Note : si le paramètre `--conf` n'est pas pris en compte dans votre version, utilisez le formulaire **Trigger** de l'UI et modifiez les paramètres.

### Pourquoi est-ce important ?

En production ce n'est pas l'absence d'échec qui compte, mais la manière de **l'absorber** : ne jamais promouvoir un modèle issu de données invalides, être alerté, relancer au bon endroit sans tout recalculer.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Pas de retries visibles | Délai de 20 s | Attendez ; consultez l'onglet *Logs* → tentative 1, 2, 3 |
| `alerts.log` absent | Callback non appelé | Vérifiez `default_args["on_failure_callback"]` ; consultez les logs du Dag processor/scheduler |
| `--conf` rejeté (JSON invalide) | Guillemets mal échappés | Utilisez des apostrophes autour du JSON et des guillemets doubles à l'intérieur |
| Le run suivant reste `queued` | `max_active_runs=1` | Attendez la fin du run en cours ou marquez-le comme échoué |
| Modèle promu alors qu'il ne devrait pas | Seuil trop permissif | Ajustez `max_rmse` ; la règle exige aussi `rmse < baseline_rmse` |

---

## Tâche 9. Finaliser, tester et versionner

### Objectif

Valider l'ensemble (tests, import des Dags), versionner le projet avec Git, arrêter proprement Airflow et lister ce qu'il faut changer pour la production.

### Explication du concept

Avant de livrer un Dag : (1) **tests unitaires** de la logique, (2) **absence d'erreur d'import** des Dags (vérifiable en CI avec `airflow dags list-import-errors`), (3) **versionnement** du code. Les fichiers générés (données, modèles, base SQLite, logs, venv) ne vont **pas** dans Git. Pour versionner données et modèles volumineux, on réutilise **DVC** (Lab 2).

### Instructions pas à pas

1. Lancer les tests et la vérification d'import.
2. Créer `.gitignore`, initialiser Git, committer.
3. (Optionnel) pousser sur GitHub (dépôt créé comme au Lab 1).
4. Arrêter Airflow (`Ctrl+C` dans le terminal 1).
5. Relire le tableau « du TP à la production ».

### Commandes

```bash
cd ~/mlops-lab03
pytest -q tests/
airflow dags list-import-errors
airflow dags list

cat > .gitignore <<'EOF'
.venv/
data/
models/
alerts.log
airflow_home/airflow.cfg
airflow_home/*.db
airflow_home/logs/
airflow_home/simple_auth_manager_passwords.json.generated
__pycache__/
.pytest_cache/
EOF

git init -b main
git add .gitignore env.sh airflow_home/dags tests
git status --short
git commit -m "Atelier 03: Airflow pipeline MovieLens (download, validate, train, evaluate, promote)"
git log --oneline -3
```

Push optionnel :

```bash
git remote add origin https://github.com/<votre-utilisateur>/mlops-lab03.git
git push -u origin main
```

### Résultats attendus

- `pytest` : `4 passed`. `list-import-errors` : `No data found`. `dags list` montre vos deux Dags.
- `git status --short` ne liste que `.gitignore`, `env.sh`, `airflow_home/dags/...` et `tests/...` (pas de `.venv`, de données ni de modèles ni de mot de passe).
- `git log` affiche votre commit.

**Du TP à la production :**

| Sujet | Dans ce TP | En production |
|---|---|---|
| Lancement | `airflow standalone` | Composants séparés (API server, scheduler, Dag processor, triggerer) supervisés |
| Base de métadonnées | SQLite | PostgreSQL (ou MySQL) |
| Exécuteur | Local | Celery, Kubernetes… |
| Authentification | Comptes générés (SimpleAuthManager) | Gestionnaire d'authentification d'entreprise |
| Données / modèles | Fichiers locaux | Stockage objet, DVC, registre de modèles (MLflow…) |
| Secrets | Aucun | Connections/Variables, gestionnaire de secrets |
| Déploiement des Dags | Dossier local | Git sync / CI-CD |

### Pourquoi est-ce important ?

Un pipeline sans tests ni historique Git est impossible à maintenir. Vérifier l'import des Dags en CI évite de casser le scheduler pour toute l'équipe.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `git: 'init -b' unknown` | Git ancien | `git init` puis `git branch -M main` |
| Le mot de passe apparaît dans `git status` | `.gitignore` incomplet | Ajoutez le fichier ; `git rm --cached` s'il a déjà été ajouté, et changez le mot de passe |
| `pytest` ne trouve pas `ml_lab` | `PYTHONPATH` | `source env.sh` |
| Processus Airflow qui reste actif | Arrêt incomplet | `pkill -f airflow` |

---

## Bilan de l'atelier

### Compétences acquises

- Installer Airflow avec contraintes sous WSL2/Ubuntu et le lancer en mode standalone.
- Décrire les composants d'Airflow et utiliser l'interface et la CLI.
- Écrire des Dags avec TaskFlow, des opérateurs, des paramètres et un branchement conditionnel.
- Séparer orchestration et logique métier, tester avec pytest.
- Planifier (cron, intervalle de données, `catchup`, backfill, `max_active_runs`).
- Gérer les échecs (retries, callbacks, relances) et poser une porte qualité avant la mise en production.
- Versionner le projet et identifier les écarts avec la production.

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| `airflow version` | Afficher la version installée |
| `airflow standalone` | Initialiser et démarrer tous les composants (dev) |
| `airflow config get-value core dags_folder` | Afficher le dossier des Dags |
| `airflow dags list` | Lister les Dags connus |
| `airflow dags list-import-errors` | Lister les erreurs d'import des fichiers Dag |
| `airflow dags reserialize` | Forcer la relecture/sérialisation des Dags |
| `airflow dags test <dag_id>` | Exécuter un Dag localement, sans scheduler |
| `airflow dags unpause` / `pause <dag_id>` | Activer / suspendre la planification |
| `airflow dags trigger <dag_id> --conf '{...}'` | Déclencher un run manuel avec paramètres |
| `airflow backfill create --dag-id … --from-date … --to-date …` | Retraiter une période passée |
| `pytest -q tests/` | Lancer les tests unitaires |

### QCM (10 questions)

**Q1.** Que représente un Dag dans Airflow ?
- A. Une base de données
- B. Un graphe orienté acyclique de tâches avec leurs dépendances
- C. Un serveur web
- D. Un fichier de configuration réseau

**Q2.** Quel composant lit les fichiers du dossier `dags/` et enregistre les Dags ?
- A. Le triggerer
- B. Le navigateur
- C. Le Dag processor
- D. Le fichier `env.sh`

**Q3.** Pourquoi installer Airflow avec un fichier de contraintes ?
- A. Pour accélérer l'interface
- B. Pour fixer toutes les dépendances aux versions testées
- C. Pour supprimer la base SQLite
- D. Pour activer l'authentification d'entreprise

**Q4.** Comment utiliser Airflow sous Windows ?
- A. Exécution native uniquement avec `pip install apache-airflow`
- B. Via WSL2 ou des conteneurs Linux
- C. Impossible
- D. Uniquement avec PowerShell ISE

**Q5.** Dans TaskFlow, comment la valeur renvoyée par une tâche arrive-t-elle à la suivante ?
- A. Via un fichier à nommer manuellement
- B. Via XCom, automatiquement
- C. Via une variable globale Python
- D. Elle ne peut pas être transmise

**Q6.** Pourquoi ne pas transmettre un gros dataset par XCom ?
- A. XCom n'accepte que les entiers
- B. XCom est destiné à de petites valeurs (chemins, métriques) ; les données volumineuses doivent rester dans un stockage
- C. XCom supprime les fichiers
- D. XCom est réservé aux Bash

**Q7.** Que fait `catchup=False` ?
- A. Il désactive les retries
- B. Il empêche la création de runs pour les intervalles passés manqués depuis `start_date`
- C. Il supprime les logs
- D. Il met le Dag en pause

**Q8.** Quelle règle de déclenchement permet à `notify` de s'exécuter après un branchement où une branche est sautée ?
- A. `all_success`
- B. `all_failed`
- C. `none_failed_min_one_success`
- D. `one_failed`

**Q9.** Un run `@daily` couvrant la journée du 3 décembre démarre :
- A. Le 3 décembre à 00:00, avant la fin de l'intervalle
- B. À la fin de l'intervalle de données, soit le 4 décembre à 00:00
- C. Uniquement manuellement
- D. Toutes les heures

**Q10.** Pourquoi découper les données MovieLens par ordre chronologique pour l'évaluation ?
- A. Pour simuler la prédiction du futur et éviter la fuite de données
- B. Pour réduire la taille du fichier
- C. Parce que `ratings.csv` est trié par film
- D. Pour obtenir un RMSE plus faible à coup sûr

### Questions de réflexion

1. Pourquoi sépare-t-on la logique métier (`ml_lab/movielens.py`) du fichier Dag ? Citez trois bénéfices.
2. Quelle différence faites-vous entre *orchestrer* un pipeline et *exécuter* le calcul ?
3. Expliquez la différence entre la date logique d'un run et le moment où il s'exécute. Donnez un exemple concret avec `@daily`.
4. Dans quels cas `catchup=True` est-il utile, et quels risques présente-t-il pour un entraînement de modèle ?
5. Pourquoi la promotion du modèle dépend-elle de **deux** conditions (meilleur que la baseline et sous le seuil) ?
6. Quels éléments devriez-vous changer pour passer ce pipeline en production (voir le tableau de la Tâche 9) ?

### Exercice final : ajouter un rapport de films populaires

Ajoutez au Dag une tâche `popular_movies_report` qui s'exécute **en parallèle** de `train_model` après `prepare_data` :

1. Dans `ml_lab/movielens.py`, ajoutez une fonction `top_movies(train_path, movies_csv, out_path, n=10, min_ratings=50)` qui calcule, sur le jeu d'entraînement, la note moyenne par film (parmi ceux ayant au moins `min_ratings` notes), joint les titres de `movies.csv` et écrit le top `n` dans un CSV.
2. Ajoutez un test `pytest` avec des données synthétiques.
3. Dans le Dag, déclarez la tâche `@task`, branchez-la après `prepare_data` et faites-la précéder `notify` (pensez à la `trigger_rule`).
4. Vérifiez : `airflow dags list-import-errors`, `airflow dags test movielens_training_pipeline`, vue Graph (deux branches parallèles), présence du CSV dans `data/processed/`.
5. Planifiez le Dag chaque nuit à 02:00 (`0 2 * * *`), laissez-le en pause et committez avec Git.
6. **À rendre :** capture de la vue Graph, contenu du CSV, sortie de `pytest -q` et `git log --oneline`.

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | Un Dag est un graphe orienté acyclique de tâches et de dépendances. |
| 2 | **C** | Le Dag processor analyse les fichiers de `dags/` et enregistre les Dags. |
| 3 | **B** | Le fichier de contraintes fixe les dépendances aux versions testées pour une version d'Airflow et de Python donnée. |
| 4 | **B** | Airflow s'exécute sous Windows via WSL2 ou des conteneurs Linux. |
| 5 | **B** | TaskFlow transmet les valeurs de retour via XCom, automatiquement. |
| 6 | **B** | XCom sert aux petits messages ; les gros jeux de données restent dans un stockage dédié. |
| 7 | **B** | `catchup=False` évite le rattrapage des intervalles passés manquants. |
| 8 | **C** | `none_failed_min_one_success` autorise l'exécution malgré une branche *skipped*. |
| 9 | **B** | Un run planifié démarre à la fin de son intervalle de données. |
| 10 | **A** | Un découpage temporel simule la prédiction du futur et évite la fuite de données. |

---

## Fin de l'atelier

Vous avez terminé l'Atelier 03. Avant de fermer :

- [ ] `pytest -q tests/` est vert et `airflow dags list-import-errors` n'affiche aucune erreur.
- [ ] Le Dag `movielens_training_pipeline` s'est exécuté avec succès au moins une fois.
- [ ] Le Dag est en pause (ou planifié à `0 2 * * *` si vous voulez qu'il tourne la nuit).
- [ ] Aucun secret ni mot de passe n'est commité.
- [ ] Airflow est arrêté (`Ctrl+C` dans le terminal 1, ou `pkill -f airflow`).
