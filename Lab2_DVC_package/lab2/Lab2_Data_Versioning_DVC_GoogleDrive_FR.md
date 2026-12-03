# Lab 2 – Versioning des données et reproductibilité avec DVC et Google Drive

> **Cours :** MLOps Fundamentals · **Niveau :** Débutant · **Durée estimée :** 3 h 30 – 4 h
> **Prérequis :** *Lab 1 – Initialiser un projet ML avec GitHub, environnements virtuels et hooks pre-commit* (dépôt `mlops-lab01-project`, environnement virtuel `venv`, hooks pre-commit installés)
> **Plateforme :** Windows + VS Code + PowerShell. 🐧 signale les différences Linux/macOS (Ubuntu inclus).

---

## Table des matières

- [Présentation du lab](#présentation-du-lab)
- [Tâche 1. Préparer le projet ML](#tâche-1-préparer-le-projet-ml)
- [Tâche 2. Initialiser DVC dans le projet](#tâche-2-initialiser-dvc-dans-le-projet)
- [Tâche 3. Créer et suivre le premier dataset (V1)](#tâche-3-créer-et-suivre-le-premier-dataset-v1)
- [Tâche 4. Comprendre le versioning des données (V1, V2, V3)](#tâche-4-comprendre-le-versioning-des-données-v1-v2-v3)
- [Tâche 5. Comparer et restaurer des versions du dataset](#tâche-5-comparer-et-restaurer-des-versions-du-dataset)
- [Tâche 6. Configurer Google Drive comme remote DVC](#tâche-6-configurer-google-drive-comme-remote-dvc)
- [Tâche 7. Simuler la collaboration et la récupération des données](#tâche-7-simuler-la-collaboration-et-la-récupération-des-données)
- [Tâche 8. Construire un pipeline reproductible avec dvc.yaml](#tâche-8-construire-un-pipeline-reproductible-avec-dvcyaml)
- [Bilan du lab](#bilan-du-lab)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin du lab](#fin-du-lab)

---

## Présentation du lab

### Contexte et scénario

Vous êtes data scientist dans une équipe qui construit un **modèle d'analyse des ventes**. Chaque semaine, l'équipe data livre un nouvel extrait CSV : des lignes sont ajoutées, des prix corrigés, des commandes annulées supprimées, et parfois une colonne apparaît. Un jour, la précision du modèle chute et votre responsable demande : *« Quelles données exactes ont entraîné le modèle du mois dernier, et peut-on les reconstituer ? »* Git seul ne sait pas répondre. **Git + DVC (Data Version Control)**, avec **Google Drive** comme stockage partagé gratuit, le peuvent.

### Git et DVC

| Question | Git | DVC |
|---|---|---|
| Conçu pour | Petits fichiers texte (code source) | Gros fichiers, datasets, modèles |
| Stocké dans le dépôt | Contenu complet de chaque version | Petits **fichiers pointeurs** (`.dvc`) contenant un hash MD5 |
| Dataset de 2 Go modifié 10 fois | Le dépôt peut grossir d'environ 20 Go (GitHub bloque les fichiers de plus de 100 Mo) | Le dépôt reste de quelques Ko ; les données vivent dans un cache et un remote |
| Diff / fusion | Ligne par ligne, excellent pour le code | Compare des hash ; un diff ligne à ligne de gros fichiers de données n'a pas de sens |
| Où vont les données | GitHub | Cache DVC (local) et **stockage distant** (Google Drive) |

> **Idée clé :** *Git versionne le pointeur, DVC versionne les données.* Chaque commit Git référence un état précis du dataset grâce au hash stocké dans un fichier `.dvc`.

### Architecture de la solution

```mermaid
flowchart LR
    subgraph LOCAL["Votre ordinateur"]
        WS["Espace de travail<br/>data/sales.csv"]
        CACHE[".dvc/cache<br/>(cache DVC local)"]
        META["Dépôt Git<br/>code + sales.csv.dvc + dvc.yaml"]
    end
    GH[("GitHub<br/>code et pointeurs .dvc")]
    GD[("Dossier Google Drive<br/>données réelles, remote DVC")]

    WS -- "dvc add" --> CACHE
    CACHE -- "dvc checkout" --> WS
    WS -. "crée le pointeur" .-> META
    META -- "git push / git pull" --> GH
    CACHE -- "dvc push" --> GD
    GD -- "dvc pull" --> CACHE
```

Le dataset ne va jamais sur GitHub. `dvc add` le copie dans le cache local et crée un petit pointeur suivi par Git. `git push` envoie les pointeurs vers GitHub ; `dvc push` envoie les données vers Google Drive. Un collègue a besoin des **deux**.

| Outil | Responsabilité | Commandes typiques |
|---|---|---|
| **Git** | Historique du code, des pointeurs, des définitions de pipeline | `git add`, `commit`, `checkout`, `push` |
| **DVC** | Suivi des données, cache, synchronisation du remote, pipelines | `dvc add`, `checkout`, `push`, `pull`, `repro` |
| **GitHub** | Dépôt Git partagé | remote `origin` |
| **Google Drive** | Stockage partagé des données (remote DVC) | remote `gdrive-remote` |

### Objectifs pédagogiques

1. Expliquer pourquoi Git seul ne peut pas versionner de gros datasets et comment DVC le complète.
2. Initialiser DVC et décrire les fichiers qu'il crée.
3. Suivre un dataset avec `dvc add` et interpréter le fichier `.dvc` et le hash MD5.
4. Créer et comparer trois versions du dataset (V1, V2, V3) et relier chacune à un commit Git.
5. Restaurer n'importe quelle version avec `git checkout` + `dvc checkout`.
6. Configurer Google Drive comme remote DVC, s'authentifier en sécurité, utiliser `dvc push` / `dvc pull`.
7. Simuler une collaboration d'équipe avec un second clone.
8. Construire et exécuter un pipeline reproductible (`dvc.yaml`, `dvc.lock`, `dvc repro`).

### Base technique

| Composant | Version | Remarque |
|---|---|---|
| Python | 3.10 – 3.12 recommandé | DVC 3.x exige Python ≥ 3.9 |
| DVC | 3.x | Syntaxe du lab : `dvc stage add`, structure du cache `.dvc/cache/files/md5/`. Ne **pas** mélanger avec les tutoriels DVC 2 (`dvc run`, `.dvc/cache/ab/cdef…`) |
| Plugin Google Drive | `dvc-gdrive` (via l'extra `dvc[gdrive]`) ; dernière version publiée : 3.0.1 à la date de rédaction | Nécessite **votre propre client OAuth Google Cloud** (Tâche 6) |
| Git | 2.30+ | |

### Livrables attendus

- Dépôt GitHub contenant `.dvc/config`, `.dvcignore`, `data/sales.csv.dvc`, `dvc.yaml`, `dvc.lock`, `src/*.py`, `scripts/make_dataset.py`, `requirements.txt`.
- Tags Git `data-v1` à `data-v4`, et `pipeline-base`.
- Toutes les versions du dataset stockées dans votre dossier Google Drive.
- Un second clone où `dvc pull` a restauré les données.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Structure du projet en fin de lab

```text
mlops-lab01-project/
├── .dvc/  .dvcignore  .pre-commit-config.yaml
├── data/
│   ├── sales.csv            # suivi par DVC (ignoré par Git)
│   ├── sales.csv.dvc        # pointeur suivi par Git
│   └── processed/           # sorties du pipeline (Tâche 8)
├── scripts/make_dataset.py
├── src/{prepare,transform,stats}.py
├── metrics/stats.json
├── dvc.yaml  dvc.lock  requirements.txt
└── venv/                    # non commité
```

> ℹ️ **ZIP compagnon :** les fichiers `scripts/make_dataset.py`, `src/*.py` et `requirements.txt` peuvent aussi être fournis prêts à l'emploi. Le code est de toute façon imprimé dans les tâches.

---

## Tâche 1. Préparer le projet ML

### Objectif

Rouvrir le projet du Lab 1, activer l'environnement virtuel, vérifier Python et Git, puis installer DVC avec le support Google Drive.

### Explication du concept

DVC est un **paquet Python** installé dans l'environnement virtuel du projet : chaque projet garde sa propre version de DVC. L'extra `gdrive` installe le plugin `dvc-gdrive` ; sans lui, les remotes `gdrive://` échouent. Les **hooks pre-commit** du Lab 1 (`trailing-whitespace`, `end-of-file-fixer`, `check-yaml`) restent actifs : ils s'exécuteront sur les fichiers que vous commitez dans ce lab.

### Instructions pas à pas

1. Ouvrez **VS Code** → *File → Open Folder* → `C:\Users\student\mlops-lab01-project` (adaptez le chemin).
2. Ouvrez *Terminal → New Terminal*.
3. Activez l'environnement virtuel `venv` du Lab 1.
4. Vérifiez Python, pip, Git et pre-commit.
5. Vérifiez que le dépôt est propre et sur `main`.
6. Installez DVC avec le support Google Drive, puis vérifiez.
7. Ignorez le dossier de l'environnement virtuel dans Git et enregistrez les dépendances.

> **Pas de dépôt du Lab 1 ?** Créez un dépôt GitHub (avec un README), puis :
> ```powershell
> git clone https://github.com/<votre-utilisateur>/mlops-lab01-project.git
> cd mlops-lab01-project
> pip install virtualenv
> virtualenv venv
> .\venv\Scripts\activate
> pip install pre-commit
> ```
> recréez ensuite `.pre-commit-config.yaml` comme dans le Lab 1 et lancez `pre-commit install`.

### Commandes

```powershell
cd C:\Users\student\mlops-lab01-project
.\venv\Scripts\activate

python --version
pip --version
git --version
pre-commit --version
git status
git branch --show-current

python -m pip install --upgrade pip
pip install "dvc[gdrive]" pandas

dvc --version
pip show dvc-gdrive
```

Ignorez `venv/` (le Lab 1 ne l'a pas fait) et enregistrez les dépendances :

```powershell
Add-Content .gitignore "venv/"
Set-Content -Path requirements.txt -Value @("dvc[gdrive]>=3,<4", "pandas")
git add .gitignore requirements.txt
git commit -m "Add DVC and pandas to requirements"
```

🐧 Linux/macOS (Ubuntu) : `source venv/bin/activate` ; `python3` si `python` est introuvable ; `echo "venv/" >> .gitignore`. Gardez les guillemets autour de `"dvc[gdrive]"` (PowerShell, zsh). Si `virtualenv` manque : `pip install virtualenv`.

### Résultats attendus

- L'invite commence par `(venv)`.
- `python --version` affiche 3.9 ou plus (3.10–3.12 recommandé).
- `dvc --version` affiche `3.x.y` ; `pip show dvc-gdrive` affiche `Name: dvc-gdrive` et une version.
- `git status` est propre sur `main`. Le commit exécute les hooks du Lab 1 (`Passed` / `Skipped`).

### Pourquoi est-ce important ?

Fixer DVC à la ligne 3.x garantit à tous les collègues et au serveur CI la même syntaxe et le même format de cache. La reproductibilité commence par l'**environnement**, pas seulement par les données.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `running scripts is disabled` à l'activation | Politique d'exécution PowerShell | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, rouvrez le terminal |
| `dvc : The term 'dvc' is not recognized` | venv non activé ou installation échouée | Activez `venv` ; essayez `python -m dvc --version` |
| `no matches found: dvc[gdrive]` (zsh) | Guillemets manquants | `pip install "dvc[gdrive]"` |
| `Could not find a version that satisfies…` | Python < 3.9 | Installez Python 3.10+, recréez le venv |
| Commit refusé après modification par les hooks | `trailing-whitespace` / `end-of-file-fixer` ont corrigé les fichiers | `git add .`, puis recommitez |

---

## Tâche 2. Initialiser DVC dans le projet

### Objectif

Initialiser DVC dans le dépôt Git et comprendre chaque fichier généré et qui le suit.

### Explication du concept

`dvc init` doit s'exécuter **dans un dépôt Git**. Il crée `.dvc/` (configuration et cache local) et `.dvcignore`. DVC fonctionne *à côté de* Git : les petits fichiers de configuration vont dans Git, les objets volumineux restent dans le cache DVC.

| Élément | Suivi par | Rôle |
|---|---|---|
| `.dvc/config` | **Git** | Configuration DVC du projet (URL du remote, remote par défaut) |
| `.dvc/config.local` | *Personne (ignoré par Git)* | Paramètres **privés** : secrets (Tâche 6) |
| `.dvc/.gitignore` | **Git** | Fait ignorer à Git `.dvc/cache`, `.dvc/tmp`, `config.local` |
| `.dvc/cache/` | **DVC (local uniquement)** | Stockage adressé par contenu de chaque version de données |
| `.dvcignore` | **Git** | Motifs que DVC doit ignorer |
| fichiers `*.dvc` | **Git** | Pointeurs : hash + taille + chemin |

Ce que stocke Git : code, pointeurs, configuration. Ce que stocke le cache DVC : le contenu réel de chaque version du dataset, nommé par son hash.

### Instructions pas à pas

1. Exécutez `dvc init`.
2. Vérifiez ce que Git a indexé.
3. Lisez les fichiers générés.
4. Commitez.
5. (Optionnel) désactivez les statistiques anonymes.

### Commandes

```powershell
dvc init
git status
Get-ChildItem -Force .dvc
Get-Content .dvc\.gitignore
Get-Content .dvc\config
Get-Content .dvcignore
git commit -m "Initialize DVC"
git log --oneline -3

dvc config core.analytics false
```

🐧 `ls -a .dvc`, `cat .dvc/.gitignore`.

### Résultats attendus

`dvc init` affiche `Initialized DVC repository.` et une note sur les statistiques. `git status` montre des fichiers **déjà indexés** (DVC exécute `git add` lui-même) :

```text
Changes to be committed:
        new file:   .dvc/.gitignore
        new file:   .dvc/config
        new file:   .dvcignore
```

`.dvc/.gitignore` liste `/config.local`, `/tmp`, `/cache`. `.dvc/config` est vide pour l'instant. `git log` montre `Initialize DVC`.

### Pourquoi est-ce important ?

Savoir quels fichiers sont publics (commités) et lesquels sont privés ou lourds (cache, `config.local`) évite les deux erreurs classiques : commiter des secrets et croire que les données sont dans Git.

### Dépannage

| Symptôme | Solution |
|---|---|
| `you are not inside of a git repository` | Placez-vous dans le dépôt (ou `git init`), relancez `dvc init` |
| `'.dvc' exists` | DVC est déjà initialisé ; passez (`dvc init -f` réinitialise) |
| Commit bloqué par les hooks | Laissez les hooks corriger, `git add .`, recommitez |

---

## Tâche 3. Créer et suivre le premier dataset (V1)

### Objectif

Créer un petit dataset de ventes réaliste, le suivre avec `dvc add`, lire le pointeur `.dvc` et le commiter.

### Explication du concept

`dvc add data/sales.csv` :

1. Calcule le **hash MD5** du contenu (même contenu → même hash ; un octet modifié → un hash totalement différent).
2. Stocke le fichier dans le cache à `.dvc/cache/files/md5/<2 premiers caractères>/<reste du hash>` et conserve une copie/un lien dans `data/`.
3. Écrit `data/sales.csv.dvc`, un petit pointeur YAML.
4. Ajoute `/sales.csv` à `data/.gitignore`, pour que **Git ignore le CSV**.

> **Pourquoi un fichier `.dvc` plutôt que le CSV dans Git ?** Le pointeur fait quelques lignes : léger, lisible dans un diff, et il indique *exactement* quelles données un commit requiert. Le CSV peut peser des gigaoctets.

Le dataset (8 colonnes, typique d'une prévision des ventes ou d'un modèle de valeur client). La V1 contient 10 commandes et un **problème de qualité volontaire** : la commande `1010` n'a pas de quantité.

| Colonne | Signification |
|---|---|
| `order_id`, `customer_id` | Identifiants |
| `product`, `category` | Ce qui a été vendu |
| `quantity`, `unit_price` | Variables numériques |
| `country`, `order_date` | Contexte |

Pour garantir des **octets et des hash identiques** pour tous, vous générez les fichiers avec un script (fins de ligne LF, UTF-8).

### Instructions pas à pas

1. Créez les dossiers.
2. Créez `scripts/make_dataset.py`.
3. Ignorez `snapshots/` (aide personnelle de comparaison) et commitez le script.
4. Générez et inspectez la V1.
5. Suivez-la avec `dvc add` ; lisez le pointeur.
6. Commitez et taguez.

### Commandes

```powershell
New-Item -ItemType Directory -Force data, scripts, snapshots | Out-Null
```
🐧 `mkdir -p data scripts snapshots`

Créez `scripts/make_dataset.py` :

```python
"""Generate the Lab 2 sales dataset in several versions (v1, v2, v3, v4).

Usage:  python scripts/make_dataset.py v1
Output: data/sales.csv  (UTF-8, LF line endings so hashes are identical on Windows and Linux)
"""
import csv
import sys
from pathlib import Path

HEADER = ["order_id", "customer_id", "product", "category",
          "quantity", "unit_price", "country", "order_date"]

# V1: 10 rows. Order 1010 has a missing quantity (on purpose).
V1 = [
    ["1001", "C01", "Laptop",    "Electronics", "1", "850.00", "Tunisia", "2026-01-05"],
    ["1002", "C02", "Mouse",     "Accessories", "2", "15.50",  "France",  "2026-01-06"],
    ["1003", "C03", "Keyboard",  "Accessories", "1", "45.00",  "Tunisia", "2026-01-07"],
    ["1004", "C04", "Monitor",   "Electronics", "2", "210.00", "Germany", "2026-01-08"],
    ["1005", "C05", "Headset",   "Accessories", "1", "60.00",  "France",  "2026-01-09"],
    ["1006", "C01", "USB Cable", "Accessories", "3", "8.00",   "Tunisia", "2026-01-10"],
    ["1007", "C06", "Tablet",    "Electronics", "1", "320.00", "Italy",   "2026-01-11"],
    ["1008", "C07", "Webcam",    "Accessories", "1", "55.00",  "Germany", "2026-01-12"],
    ["1009", "C02", "Laptop",    "Electronics", "1", "870.00", "France",  "2026-01-13"],
    ["1010", "C08", "Mouse",     "Accessories", "",  "15.50",  "Tunisia", "2026-01-14"],
]

# V2 = V1 + 5 new rows, 2 modified values (1003, 1010), 1 deleted row (1008)
V2_NEW = [
    ["1011", "C09", "Laptop",   "Electronics", "2", "840.00", "Tunisia", "2026-01-15"],
    ["1012", "C03", "Monitor",  "Electronics", "1", "205.00", "Tunisia", "2026-01-16"],
    ["1013", "C10", "Keyboard", "Accessories", "2", "47.50",  "Italy",   "2026-01-17"],
    ["1014", "C05", "Tablet",   "Electronics", "1", "330.00", "France",  "2026-01-18"],
    ["1015", "C11", "Headset",  "Accessories", "1", "62.00",  "Germany", "2026-01-19"],
]

# V3 = V2 + 3 new rows + a new column (total_amount)
V3_NEW = [
    ["1016", "C12", "Laptop",  "Electronics", "1", "880.00", "Italy",   "2026-01-20"],
    ["1017", "C04", "Webcam",  "Accessories", "2", "52.00",  "Germany", "2026-01-21"],
    ["1018", "C13", "Monitor", "Electronics", "3", "199.00", "Tunisia", "2026-01-22"],
]

# V4 = V3 + 2 new rows (used in Task 8 to simulate "new data arrives")
V4_NEW = [
    ["1019", "C14", "Laptop", "Electronics", "2", "860.00", "France", "2026-01-23"],
    ["1020", "C02", "Mouse",  "Accessories", "4", "14.90",  "France", "2026-01-24"],
]


def build(version):
    header = list(HEADER)
    rows = [r[:] for r in V1]
    if version in ("v2", "v3", "v4"):
        for r in rows:
            if r[0] == "1003":
                r[5] = "49.00"      # price correction
            if r[0] == "1010":
                r[4] = "1"          # missing quantity filled in
        rows = [r for r in rows if r[0] != "1008"]   # cancelled order removed
        rows += [r[:] for r in V2_NEW]
    if version in ("v3", "v4"):
        rows += [r[:] for r in V3_NEW]
    if version == "v4":
        rows += [r[:] for r in V4_NEW]
    if version in ("v3", "v4"):
        header.append("total_amount")
        for r in rows:
            r.append(f"{int(r[4]) * float(r[5]):.2f}")
    return header, rows


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("v1", "v2", "v3", "v4"):
        sys.exit("Usage: python scripts/make_dataset.py [v1|v2|v3|v4]")
    header, rows = build(sys.argv[1])
    out = Path("data/sales.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"Wrote {out} ({len(rows)} rows, {len(header)} columns) - version {sys.argv[1]}")


if __name__ == "__main__":
    main()
```

```powershell
Add-Content .gitignore "snapshots/"
git add scripts/make_dataset.py .gitignore
git commit -m "Add dataset generator script"

python scripts/make_dataset.py v1
Get-Content data\sales.csv
(Get-Content data\sales.csv).Count
Get-FileHash data\sales.csv -Algorithm MD5
Copy-Item data\sales.csv snapshots\sales_v1.csv

git status --short
dvc add data/sales.csv
git status --short
Get-Content data\sales.csv.dvc
Get-Content data\.gitignore
Get-ChildItem -Recurse .dvc\cache | Where-Object { -not $_.PSIsContainer }
dvc status

git add data/sales.csv.dvc data/.gitignore
git commit -m "Add sales dataset V1 (10 rows) tracked with DVC"
git tag data-v1
git log --oneline
```
🐧 `cat`, `wc -l`, `md5sum`, `cp`, `find .dvc/cache -type f`.

### Résultats attendus

Contenu représentatif du CSV :

```csv
order_id,customer_id,product,category,quantity,unit_price,country,order_date
1001,C01,Laptop,Electronics,1,850.00,Tunisia,2026-01-05
1002,C02,Mouse,Accessories,2,15.50,France,2026-01-06
1003,C03,Keyboard,Accessories,1,45.00,Tunisia,2026-01-07
...
1008,C07,Webcam,Accessories,1,55.00,Germany,2026-01-12
1009,C02,Laptop,Electronics,1,870.00,France,2026-01-13
1010,C08,Mouse,Accessories,,15.50,Tunisia,2026-01-14
```

11 lignes (en-tête + 10 lignes) ; `Get-FileHash` affiche `B6E70A538BF00C3107C71F700913283A` (majuscules dans PowerShell, minuscules dans DVC). Avant `dvc add`, `git status --short` montre `?? data/sales.csv` ; après, le CSV disparaît et il ne reste que `?? data/.gitignore` et `?? data/sales.csv.dvc`. DVC affiche `To track the changes with git, run: git add …`.

`data/sales.csv.dvc` :

```yaml
outs:
- md5: b6e70a538bf00c3107c71f700913283a
  size: 629
  hash: md5
  path: sales.csv
```

`data/.gitignore` contient `/sales.csv`. Le cache contient un objet : `.dvc\cache\files\md5\b6\e70a538bf00c3107c71f700913283a`. `dvc status` → `Data and pipelines are up to date.`

> Si votre hash diffère : vérifiez que vous avez copié le script exactement et que le fichier fait 629 octets avec des fins de ligne `LF` (affichées dans la barre d'état de VS Code).

### Pourquoi est-ce important ?

Le fichier `.dvc` est le **pont** entre Git et vos données. Quiconque possède ce commit sait *précisément* quels octets (`b6e70a53…`) une expérience a utilisés, sans que Git stocke le CSV.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `output 'data/sales.csv' is already tracked by SCM (Git)` | Le CSV avait été commité avant | `git rm -r --cached data/sales.csv`, commit, relancez `dvc add` |
| Hash différent de celui du lab | Fins de ligne CRLF ou faute de frappe | Régénérez avec le script ; n'éditez jamais dans Excel |
| Un hook modifie un fichier au commit | Hooks du Lab 1 | `git add` du fichier corrigé puis recommit |
| Le cache semble dupliquer le fichier | NTFS n'a pas de reflink | Normal : DVC copie ; sans conséquence pour de petits fichiers |

---

## Tâche 4. Comprendre le versioning des données (V1, V2, V3)

### Objectif

Créer trois versions successives du dataset, observer comment le pointeur et le hash changent, et relier chaque commit Git à un état précis du dataset.

### Explication du concept

DVC est **adressé par contenu**. Quand le fichier change, le hash change, le *nouveau* contenu est stocké sous le nouveau hash, et l'ancien objet **reste dans le cache**. Rien n'est écrasé.

```mermaid
flowchart TB
    C1["Commit A, tag data-v1<br/>sales.csv.dvc md5 b6e70a53"]
    C2["Commit B, tag data-v2<br/>sales.csv.dvc md5 f99814f7"]
    C3["Commit C, tag data-v3<br/>sales.csv.dvc md5 cad5c379"]
    C1 --> C2 --> C3

    O1[("objet cache b6e70a53<br/>V1 - 10 lignes - 8 col.")]
    O2[("objet cache f99814f7<br/>V2 - 14 lignes - 8 col.")]
    O3[("objet cache cad5c379<br/>V3 - 17 lignes - 9 col.")]

    C1 -. pointe vers .-> O1
    C2 -. pointe vers .-> O2
    C3 -. pointe vers .-> O3
```

La rangée du haut est l'historique Git. Chaque commit contient un pointeur différent ; chaque pointeur référence un objet différent du cache. Les trois objets coexistent localement : n'importe quelle version se restaure sans rien télécharger.

| Version | Modifications | Lignes × Col. | Octets | MD5 | Commit / tag |
|---|---|---|---|---|---|
| **V1** | Dataset initial, 1 quantité manquante | 10 × 8 | 629 | `b6e70a538bf00c3107c71f700913283a` | « Add sales dataset V1… » / `data-v1` |
| **V2** | +5 lignes (1011–1015) ; 2 valeurs modifiées (1003 prix 45→49 ; 1010 quantité vide→1) ; 1 ligne supprimée (1008) | 14 × 8 | 854 | `f99814f75ea9eed24d16a85dfdd28af1` | « Update sales dataset to V2… » / `data-v2` |
| **V3** | +3 lignes (1016–1018) ; nouvelle colonne `total_amount` | 17 × 9 | 1146 | `cad5c379c5c9ecde8978fb0c1daa07e6` | « Update sales dataset to V3… » / `data-v3` |

Les identifiants de commit diffèrent sur votre machine ; les hash et les tailles doivent correspondre.

### Instructions pas à pas

**Partie A – V2 :** générer, faire un snapshot, vérifier `dvc status`, `dvc add`, comparer le pointeur, commiter, taguer, comparer les CSV.
**Partie B – V3 :** idem, avec un changement de schéma.
**Partie C :** vérifier que trois objets coexistent dans le cache.

### Commandes

```powershell
# Partie A - V2
python scripts/make_dataset.py v2
Copy-Item data\sales.csv snapshots\sales_v2.csv
(Get-Content data\sales.csv).Count

dvc status
dvc add data/sales.csv
git diff data/sales.csv.dvc

git add data/sales.csv.dvc
git commit -m "Update sales dataset to V2 (+5 rows, 2 values fixed, 1 row removed)"
git tag data-v2

git diff --no-index snapshots/sales_v1.csv snapshots/sales_v2.csv
```

```powershell
# Partie B - V3
python scripts/make_dataset.py v3
Copy-Item data\sales.csv snapshots\sales_v3.csv
Get-Content data\sales.csv | Select-Object -First 4

dvc add data/sales.csv
git diff data/sales.csv.dvc

git add data/sales.csv.dvc
git commit -m "Update sales dataset to V3 (+3 rows, new column total_amount)"
git tag data-v3

git diff --no-index --stat snapshots/sales_v2.csv snapshots/sales_v3.csv
git log --oneline --decorate
```

```powershell
# Partie C - les trois objets
Get-ChildItem -Recurse .dvc\cache\files\md5 | Where-Object { -not $_.PSIsContainer } | Select-Object FullName, Length
```
🐧 `find .dvc/cache/files/md5 -type f -exec ls -l {} \;`

### Résultats attendus

**V2.** `dvc status` détecte la modification avant `dvc add` :

```text
data\sales.csv.dvc:
        changed outs:
                modified:           data\sales.csv
```

Après `dvc add`, `git status --short` ne montre que ` M data/sales.csv.dvc`. Le diff du pointeur ne contient que deux lignes modifiées :

```diff
 outs:
-- md5: b6e70a538bf00c3107c71f700913283a
-  size: 629
+- md5: f99814f75ea9eed24d16a85dfdd28af1
+  size: 854
   hash: md5
   path: sales.csv
```

Diff des CSV (le code de sortie 1 signifie « fichiers différents », c'est normal) :

```diff
@@ -1,11 +1,15 @@
 order_id,customer_id,product,category,quantity,unit_price,country,order_date
 1001,C01,Laptop,Electronics,1,850.00,Tunisia,2026-01-05
 1002,C02,Mouse,Accessories,2,15.50,France,2026-01-06
-1003,C03,Keyboard,Accessories,1,45.00,Tunisia,2026-01-07
+1003,C03,Keyboard,Accessories,1,49.00,Tunisia,2026-01-07
 1004,C04,Monitor,Electronics,2,210.00,Germany,2026-01-08
 ...
-1008,C07,Webcam,Accessories,1,55.00,Germany,2026-01-12
 1009,C02,Laptop,Electronics,1,870.00,France,2026-01-13
-1010,C08,Mouse,Accessories,,15.50,Tunisia,2026-01-14
+1010,C08,Mouse,Accessories,1,15.50,Tunisia,2026-01-14
+1011,C09,Laptop,Electronics,2,840.00,Tunisia,2026-01-15
+1012,C03,Monitor,Electronics,1,205.00,Tunisia,2026-01-16
+1013,C10,Keyboard,Accessories,2,47.50,Italy,2026-01-17
+1014,C05,Tablet,Electronics,1,330.00,France,2026-01-18
+1015,C11,Headset,Accessories,1,62.00,Germany,2026-01-19
```

15 lignes. **Pourquoi le hash a-t-il changé ?** Le MD5 dépend de chaque octet : des lignes ont été ajoutées, supprimées et modifiées, donc l'empreinte n'a aucun rapport avec celle de la V1. Le cache contient maintenant deux objets (`b6/…`, `f9/…`).

**V3.** Nouvel en-tête et premières lignes :

```csv
order_id,customer_id,product,category,quantity,unit_price,country,order_date,total_amount
1001,C01,Laptop,Electronics,1,850.00,Tunisia,2026-01-05,850.00
1002,C02,Mouse,Accessories,2,15.50,France,2026-01-06,31.00
1003,C03,Keyboard,Accessories,1,49.00,Tunisia,2026-01-07,49.00
```

Le pointeur contient maintenant `md5: cad5c379c5c9ecde8978fb0c1daa07e6` et `size: 1146`. Comme une colonne a été ajoutée, **toutes les lignes** du fichier diffèrent : `--stat` indique environ 17–18 lignes modifiées. Un diff ligne à ligne ne peut pas dire « une seule colonne a été ajoutée », d'où l'intérêt de comparer des hash. `git log --oneline --decorate` (identifiants différents chez vous) :

```text
d4e5f6a (HEAD -> main, tag: data-v3) Update sales dataset to V3 (+3 rows, new column total_amount)
c3d4e5f (tag: data-v2) Update sales dataset to V2 (+5 rows, 2 values fixed, 1 row removed)
b2c3d4e (tag: data-v1) Add sales dataset V1 (10 rows) tracked with DVC
...
```

**Partie C** liste **trois** objets de longueurs **629**, **854** et **1146**.

### Pourquoi est-ce important ?

Un modèle entraîné en mars doit pouvoir être reproduit en septembre. Un tag Git (`data-v2`) plus un pointeur DVC donnent un **instantané immuable et nommé des données d'entraînement**, tout en gardant le dépôt minuscule.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `dvc status` indique « up to date » après régénération | Script lancé depuis le mauvais dossier | Lancez depuis la racine du projet |
| Commit sans `dvc add` | Le pointeur a toujours l'ancien hash | `dvc add data/sales.csv`, `git add data/sales.csv.dvc`, `git commit --amend --no-edit` (seulement si non poussé) |
| `tag 'data-v2' already exists` | Tag créé deux fois | `git tag -d data-v2`, puis retaguez le bon commit |
| `git diff --no-index` n'affiche rien | Fichiers identiques | Copiez le snapshot *après* avoir généré la version |
| Hash différents du tableau | CRLF ou édition manuelle | Utilisez le script, jamais Excel |

---

## Tâche 5. Comparer et restaurer des versions du dataset

### Objectif

Voyager dans le temps de la V3 à la V1 puis revenir, et constater que le contenu de `data/sales.csv` change réellement.

### Explication du concept

Restaurer des données est une **opération en deux étapes réalisée par deux outils** :

```mermaid
sequenceDiagram
    participant U as Vous
    participant G as Git
    participant D as DVC
    participant C as Cache local
    participant R as Remote Google Drive
    U->>G: git checkout data-v1
    G-->>U: sales.csv.dvc pointe maintenant vers le hash b6e70a53
    U->>D: dvc checkout
    D->>C: chercher l'objet b6e70a53
    C-->>D: trouvé dans le cache local
    D-->>U: data/sales.csv remplacé par la V1
    Note over D,R: Si l'objet n'est PAS dans le cache,<br/>dvc pull le télécharge depuis le remote
```

`git checkout` ne modifie que le petit pointeur. `dvc checkout` aligne ensuite le vrai CSV sur le pointeur **grâce au cache local**. Ce n'est que si l'objet manque dans le cache qu'il faut `dvc pull`.

| Commande | Portée | Action | Réseau |
|---|---|---|---|
| `git checkout <tag/commit>` | Git | Déplace le code **et les pointeurs** vers ce commit | Non |
| `dvc checkout` | Cache → espace de travail | Aligne les fichiers de données sur les pointeurs courants | Non |
| `dvc push` | Cache → **remote** | Envoie les objets du cache vers Google Drive | Oui |
| `dvc pull` | **Remote** → cache → espace de travail | Télécharge les objets manquants, puis fait un checkout | Oui |

> **Restaurer localement ≠ récupérer à distance.** `dvc checkout` ne contacte jamais Google Drive. `dvc pull` = `dvc fetch` (remote → cache) + `dvc checkout` (cache → espace de travail).

### Instructions pas à pas

1. Afficher l'historique et les tags.
2. Comparer les versions (`git diff` sur les pointeurs, `dvc diff`).
3. Passer à la V1, restaurer, vérifier.
4. Passer à la V2, restaurer, vérifier.
5. Revenir à la dernière version.
6. Vérification finale.

### Commandes

```powershell
git log --oneline --decorate
git tag --list "data-*"

git diff data-v1 data-v2 -- data/sales.csv.dvc
dvc diff data-v1 data-v3

git checkout data-v1
dvc status
dvc checkout
(Get-Content data\sales.csv).Count
Get-Content data\sales.csv | Select-Object -First 3
Select-String -Path data\sales.csv -Pattern "1008","1011"
Get-FileHash data\sales.csv -Algorithm MD5

git checkout data-v2
dvc checkout
(Get-Content data\sales.csv).Count

git checkout main
dvc checkout
(Get-Content data\sales.csv).Count
Get-Content data\sales.csv | Select-Object -First 2
Get-FileHash data\sales.csv -Algorithm MD5

git status
dvc status
```
> 🐧 `wc -l`, `grep -E "1008|1011"`, `md5sum`. Si votre branche s'appelle `master`, utilisez `git checkout master`.

### Résultats attendus

| Étape | Message Git | Lignes du CSV | Vérification |
|---|---|---|---|
| `git checkout data-v1`, avant `dvc checkout` | `HEAD is now at … (detached HEAD)` | toujours 18 (contenu V3 !) | `dvc status` signale `modified: data\sales.csv` : données et pointeur sont désynchronisés |
| Après `dvc checkout` sur V1 | – | **11** | La commande `1008` **existe**, `1011` non ; 8 colonnes ; MD5 `B6E70A53…` |
| V2 | – | **15** | `1008` disparue, `1011` présente ; MD5 `F99814F7…` |
| Retour sur `main` + `dvc checkout` | `Switched to branch 'main'` | **18** | L'en-tête finit par `total_amount` ; MD5 `CAD5C379…` |

`dvc diff data-v1 data-v3` ressemble à :

```text
Modified:
    data/sales.csv
files summary: 1 modified
```

`git status` final : arbre de travail propre ; `dvc status` : `Data and pipelines are up to date.` (la formulation exacte varie légèrement selon la version 3.x).

> **Detached HEAD :** se placer sur un tag convient pour *lire*. Ne commitez pas dans cet état ; `git checkout main` vous ramène.

### Pourquoi est-ce important ?

C'est ainsi qu'on **reproduit une ancienne expérience** : on récupère le commit du modèle, on lance `dvc checkout`, et on dispose du même code et des mêmes données qu'alors. C'est aussi votre **retour arrière** quand un nouveau dataset casse un modèle.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Le CSV montre encore la V3 après `git checkout data-v1` | `dvc checkout` oublié | Lancez-le : Git ne touche pas aux fichiers suivis par DVC |
| `Some of the cache files do not exist locally` | Objet absent du cache | `dvc pull` (après la Tâche 6) |
| `Your local changes would be overwritten` | Modifications non commitées | Commitez ou `git stash` |
| `invalid reference: main` | Branche nommée `master` | `git branch` |
| Commit fait en detached HEAD | | `git switch -c rescue-branch` pour le conserver |

---

## Tâche 6. Configurer Google Drive comme remote DVC

### Objectif

Créer un dossier Google Drive, le déclarer comme remote DVC `gdrive-remote`, s'authentifier **sans exposer de secrets**, et pousser toutes les versions du dataset.

### Explication du concept

Le cache local vit sur votre machine. S'il disparaît, ou si un collègue a besoin de vos données, il faut un **stockage distant** : un GitHub pour les *objets de données*. DVC supporte S3, Azure, SSH… et **Google Drive** (gratuit).

```mermaid
flowchart LR
    A["Poste du développeur<br/>.dvc/cache"] -- "dvc push (OAuth)" --> B[("Dossier Google Drive<br/>files/md5/...")]
    B -- "dvc pull (OAuth)" --> C["Poste du collègue<br/>.dvc/cache"]
    A -- "git push" --> G[("GitHub")]
    G -- "git clone / pull" --> C
```

| | Dépôt GitHub | Remote DVC sur Google Drive |
|---|---|---|
| Contient | Code, pointeurs `.dvc`, `dvc.yaml`, `.dvc/config` | Les objets de données (V1, V2, V3…) |
| Organisation | Fichiers lisibles | Organisé par hash : `files/md5/b6/e70a…` |
| Synchronisation | `git push` / `git pull` | `dvc push` / `dvc pull` |
| Authentification | Compte / jeton GitHub | OAuth Google |

### Comment fonctionne l'authentification Google Drive

DVC utilise l'**API Google Drive**. Selon la documentation DVC, cela exige un **projet Google Cloud avec l'API Drive activée et ses propres identifiants OAuth (client ID et client secret)**. Le déroulement :

1. Vous créez un *client OAuth* de type **Application de bureau (Desktop app)** ; il fournit un **client ID** et un **client secret**.
2. Vous les stockez dans `.dvc/config.local`, **ignoré par Git**.
3. Au premier `dvc push`/`dvc pull`, DVC ouvre votre navigateur (ou affiche une URL). Vous vous connectez et approuvez l'accès.
4. DVC enregistre un **jeton** localement (par défaut sous `.dvc/tmp/`, ignoré par Git) et le réutilise ensuite silencieusement.

> ⚠️ **Règles de sécurité**
> - **Ne jamais** commiter ni coller sur GitHub, dans un chat ou une capture d'écran : le client secret, les jetons, `config.local`, ou tout fichier `*.json` d'identifiants.
> - Utilisez toujours `--local` pour `gdrive_client_secret` : cela écrit dans `.dvc/config.local`, pas dans `.dvc/config`.
> - En cas de fuite, supprimez le client OAuth dans Google Cloud et créez-en un nouveau.

> ℹ️ *Alternative, non utilisée ici :* un **compte de service** (clé JSON) est recommandé par DVC pour l'automatisation/CI (`gdrive_use_service_account true`, chemin de la clé défini avec `--local`, dossier Drive partagé avec l'e-mail du compte de service).

### Instructions pas à pas

**Partie A – Dossier Drive.** Ouvrez <https://drive.google.com> → *Nouveau → Nouveau dossier* → `dvc-ml-lab2`. Ouvrez-le ; l'URL est `https://drive.google.com/drive/folders/<FOLDER_ID>`. Copiez `<FOLDER_ID>`.

**Partie B – Identifiants OAuth (gratuit).** Les libellés de la console changent avec le temps (ex. « Google Auth Platform ») ; la logique reste la même. Si votre formateur fournit un client ID/secret partagé, passez à la Partie C et récupérez-les **en dehors de GitHub**.

1. <https://console.cloud.google.com> → créez un projet (ex. `dvc-lab`).
2. *APIs & Services → Library* → **Google Drive API** → **Enable**.
3. *OAuth consent screen* (ou *Google Auth Platform*) : **External**, nom d'application, votre e-mail. En mode **Testing**, ajoutez votre compte Google dans **Test users**.
4. *Credentials → Create credentials → OAuth client ID* → **Desktop app** → Create.
5. Copiez le **Client ID** (se termine par `.apps.googleusercontent.com`) et le **Client secret**.

**Partie C – Configurer le remote** (remplacez les valeurs entre chevrons) :

```powershell
dvc remote add -d gdrive-remote gdrive://<FOLDER_ID>
dvc remote modify --local gdrive-remote gdrive_client_id "<CLIENT_ID>.apps.googleusercontent.com"
dvc remote modify --local gdrive-remote gdrive_client_secret "<CLIENT_SECRET>"

dvc remote list
Get-Content .dvc\config
Get-Content .dvc\config.local
git status --short
```

**Partie D – Commiter la configuration non secrète :**

```powershell
git add .dvc/config
git commit -m "Configure Google Drive as default DVC remote"
```

**Partie E – Premier push (authentification) :**

```powershell
dvc push --all-tags
```

Un onglet de navigateur s'ouvre (ou DVC affiche une URL) :

1. Choisissez votre compte Google (un **utilisateur de test**).
2. *« Google hasn't verified this app »* s'affiche. C'est normal car **vous** avez créé l'application : **Advanced → Go to <nom de l'app> (unsafe)**.
3. Lisez la permission : DVC a besoin d'accéder aux fichiers Drive pour créer et lire ses objets (le texte de consentement ressemble à « See, edit, create and delete… » des fichiers Drive). Cliquez sur **Continue/Allow**.
4. Le navigateur confirme la fin du flux ; revenez au terminal.

```powershell
dvc status -c
dvc remote list
```

Ouvrez enfin le dossier Drive dans votre navigateur.

> **Pourquoi `--all-tags` ?** Un simple `dvc push` n'envoie que les données référencées par le commit **courant** (V3). V1 et V2 appartiennent à des commits plus anciens : `--all-tags` envoie les données de chaque tag ; `-A`/`--all-commits` celles de tous les commits.

### Résultats attendus

`dvc remote list` → `gdrive-remote   gdrive://<FOLDER_ID>`.

`.dvc/config` (commité, sans secret) :

```ini
[core]
    remote = gdrive-remote
['remote "gdrive-remote"']
    url = gdrive://<FOLDER_ID>
```

`.dvc/config.local` (**jamais commité**) :

```ini
['remote "gdrive-remote"']
    gdrive_client_id = <CLIENT_ID>.apps.googleusercontent.com
    gdrive_client_secret = <CLIENT_SECRET>
```

`git status --short` ne doit **pas** lister `config.local`. `dvc push --all-tags` se termine par un message du type `3 files pushed` ; `dvc status -c` → `Cache and remote 'gdrive-remote' are in sync.` Le dossier Drive contient une hiérarchie `files/md5/` de sous-dossiers à deux caractères avec des objets nommés par hash, **pas** par nom de CSV : Drive n'est qu'un support de stockage.

### Pourquoi est-ce important ?

Sans remote, des « données versionnées » vivent sur un seul portable. Avec un remote, elles sont partageables, récupérables après une panne de disque et disponibles pour la CI. Les secrets dans `config.local` permettent de publier le dépôt en toute sécurité.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `Error 403: access_denied` / « has not completed the verification process » | Compte non **utilisateur de test** | Ajoutez-le dans l'écran de consentement OAuth → Test users |
| « Google hasn't verified this app » | Normal pour une application OAuth personnelle | *Advanced → Go to app (unsafe)*, uniquement pour **votre** application |
| `invalid_client` / `redirect_uri_mismatch` | Mauvais type de client ou ID/secret erroné | Recréez le client en **Desktop app** ; recopiez |
| `Access Not Configured` / API Drive non utilisée | API non activée | Activez **Google Drive API** dans le même projet ; attendez une minute |
| DVC redemande les identifiants | Valeurs absentes de `config.local` | Relancez les deux `dvc remote modify --local` |
| Fonctionnait, échoue après environ une semaine | Les applications en statut *Testing* peuvent voir leurs jetons de rafraîchissement expirer | Supprimez `.dvc/tmp/gdrive-user-credentials.json`, relancez `dvc push` pour vous réauthentifier |
| Le navigateur ne s'ouvre pas (SSH/WSL) | Pas d'interface graphique | Ouvrez l'URL affichée sur votre PC et collez le code si demandé |
| `Unsupported URL type gdrive://` | Plugin manquant | `pip install "dvc[gdrive]"` dans le venv actif |
| Erreurs de limite/quota | Limitation côté Google | Attendez, réessayez ; DVC reprend avec ce qui manque |
| Secret commité par erreur | | Révoquez-le immédiatement dans Google Cloud ; réécrire l'historique ne suffit **pas** |

---

## Tâche 7. Simuler la collaboration et la récupération des données

### Objectif

Prouver qu'un collègue peut reconstruire le projet à partir de GitHub + Google Drive, et que des données locales supprimées peuvent être récupérées.

### Explication du concept

`git clone` ne télécharge que les **objets Git** : code, pointeurs `.dvc`, `dvc.yaml`. `data/sales.csv` est ignoré par Git et vit dans le cache/remote DVC : après un clone, les données **n'existent pas** tant que vous n'avez pas lancé `dvc pull`.

```mermaid
sequenceDiagram
    participant A as Alice - propriétaire du projet
    participant GH as GitHub
    participant GD as Google Drive
    participant B as Bob - second clone
    A->>GH: git push (code, pointeurs .dvc, tags)
    A->>GD: dvc push (objets de données)
    B->>GH: git clone
    GH-->>B: code et sales.csv.dvc mais PAS de CSV
    B->>B: virtualenv venv, pip install -r requirements.txt
    B->>B: dvc remote modify --local (ses propres identifiants)
    B->>GD: dvc pull (authentification navigateur)
    GD-->>B: objets de données
    B->>B: data/sales.csv restauré (V3)
```

Alice publie deux fois (Git + DVC) ; Bob récupère deux fois (clone + pull) et configure **ses propres** identifiants, car les secrets ne sont jamais dans le dépôt.

### Instructions pas à pas

**Partie A – Publier (Alice) :**

```powershell
git push origin main
git push origin --tags
dvc status -c
```

**Partie B – Environnement de Bob** (un second dossier à côté de votre projet). Si Bob est une autre personne, partagez le dossier Drive avec son compte (Éditeur) et ajoutez-le comme utilisateur de test ; si Bob c'est vous, rien à faire.

```powershell
cd ..
git clone https://github.com/<votre-utilisateur>/mlops-lab01-project.git mlops-lab01-project-bob
cd mlops-lab01-project-bob
Get-ChildItem data
```

Attendu : seulement `sales.csv.dvc` et `.gitignore`, **pas de `sales.csv`**.

```powershell
virtualenv venv
.\venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
dvc --version

dvc remote list
dvc status
dvc remote modify --local gdrive-remote gdrive_client_id "<CLIENT_ID>.apps.googleusercontent.com"
dvc remote modify --local gdrive-remote gdrive_client_secret "<CLIENT_SECRET>"
dvc pull
```

**Partie C – Vérifier les données de Bob :**

```powershell
Get-ChildItem data
(Get-Content data\sales.csv).Count
Get-FileHash data\sales.csv -Algorithm MD5
Get-Content data\sales.csv.dvc
dvc status
```

**Partie D – Bob restaure une ancienne version depuis Drive :**

```powershell
git checkout data-v1
dvc pull
(Get-Content data\sales.csv).Count
git checkout main
dvc checkout
```

**Partie E – Reprise après sinistre (retour dans le projet d'Alice) :** supprimez le fichier de l'espace de travail **et** le cache.

```powershell
cd ..\mlops-lab01-project
Remove-Item -Recurse -Force data\sales.csv, .dvc\cache
dvc checkout
dvc status
dvc pull
(Get-Content data\sales.csv).Count
```
🐧 `rm -rf data/sales.csv .dvc/cache`

### Résultats attendus

- Après le clone : `data/` ne contient que `.gitignore` et `sales.csv.dvc`. `dvc remote list` affiche déjà `gdrive-remote gdrive://<FOLDER_ID>` (l'URL voyage avec Git), et `dvc status` signale les données comme supprimées/manquantes.
- `dvc pull` déclenche la connexion Google pour ce nouvel environnement, puis indique le fichier comme ajouté/récupéré.
- Le CSV de Bob compte **18** lignes et son MD5 est `CAD5C379C5C9ECDE8978FB0C1DAA07E6`, identique à la V3 d'Alice ; le fichier `.dvc` montre `md5: cad5c379c5c9ecde8978fb0c1daa07e6`.
- Partie D : la V1 compte 11 lignes (récupérée depuis Drive) ; de retour sur `main`, `dvc checkout` restaure 18 lignes sans téléchargement (la V3 est déjà dans le cache de Bob).
- Partie E : `dvc checkout` échoue ou avertit (`Some of the cache files do not exist locally`) car le cache a disparu ; `dvc pull` télécharge et restaure tout : 18 lignes.

### Pourquoi est-ce important ?

C'est le flux quotidien d'une équipe : *clone → pull → travail → commit → push*. C'est aussi le filet de sécurité : GitHub + Google Drive contiennent ensemble tout ce qu'il faut pour reconstruire le projet sur n'importe quelle machine.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `data/sales.csv` absent après le clone | Comportement attendu | `dvc pull` |
| Demande d'authentification/identifiants au `dvc pull` | `config.local` non défini dans le clone | Refaites les deux `dvc remote modify --local` |
| `failed to pull data from the cloud` | Données jamais poussées | Dans le projet d'origine : `dvc push --all-tags` |
| `404` / fichier introuvable sur Drive | Dossier non partagé avec Bob | Partagez-le (Éditeur) |
| Tag `data-v1` inconnu dans le clone | Tags non poussés | `git push origin --tags` |
| `Unsupported URL type gdrive://` | Plugin absent du venv de Bob | `pip install -r requirements.txt` dans le venv activé |

---

## Tâche 8. Construire un pipeline reproductible avec dvc.yaml

### Objectif

Décrire un traitement de données sous forme de pipeline DVC, l'exécuter avec `dvc repro`, et constater que DVC ne ré-exécute **que ce qui est périmé**.

### Explication du concept

Suivre les données ne suffit pas : il faut aussi pouvoir **recalculer** les données dérivées. Un pipeline déclare des *stages*, chacun avec une commande, des **dépendances** (entrées) et des **sorties**. DVC calcule le hash des dépendances ; si rien n'a changé, il saute le stage.

```mermaid
flowchart LR
    RAW["data/sales.csv<br/>suivi par DVC"] --> P["Stage prepare<br/>src/prepare.py"]
    P --> CL["data/processed/sales_clean.csv"]
    CL --> T["Stage transform<br/>src/transform.py"]
    T --> F["data/processed/sales_features.csv"]
    F --> S["Stage stats<br/>src/stats.py"]
    S --> M["metrics/stats.json"]
```

Les boîtes sont des stages, les fichiers des artefacts. Si `sales.csv` change, les trois stages s'exécutent ; si seul `stats.py` change, seul le dernier s'exécute.

| Concept | Signification |
|---|---|
| `dvc.yaml` | **Définition** du pipeline (stages, commandes, deps, outs) ; suivi par Git |
| `dvc.lock` | **État** du pipeline : hash de toutes les deps/outs à la dernière exécution ; généré par DVC ; suivi par Git |
| `stages` | Étapes de traitement nommées |
| `cmd` | Commande à exécuter |
| `deps` | Entrées ; un hash modifié invalide le stage |
| `outs` | Sorties stockées dans le cache DVC (ignorées par Git) |
| `metrics` | Petit fichier JSON de résultats, conservé dans Git (`cache: false`) |
| Détection des changements | DVC compare les hash actuels avec ceux de `dvc.lock` |
| Reproductibilité | Même code + mêmes données + même `dvc.lock` ⇒ mêmes sorties |

### Instructions pas à pas

1. Créer les trois scripts Python dans `src/`.
2. Déclarer les stages avec `dvc stage add`.
3. Lancer `dvc repro` ; inspecter `dvc.lock` et le graphe.
4. Relancer : rien ne doit s'exécuter.
5. Commiter avec Git.
6. Scénario 1 : modifier les données sources (V4).
7. Scénario 2 : modifier uniquement le code du dernier stage.
8. Publier.

### Commandes

**8.1 `src/prepare.py`**

```python
"""Stage 1 - prepare: clean the raw sales data.

Usage: python src/prepare.py <input.csv> <output.csv>
"""
import sys
from pathlib import Path

import pandas as pd


def main(src, dst):
    df = pd.read_csv(src)
    n_raw = len(df)

    # Remove exact duplicate rows
    df = df.drop_duplicates()

    # Strip spaces in text columns
    for col in ["customer_id", "product", "category", "country"]:
        df[col] = df[col].astype(str).str.strip()

    # Drop rows where quantity or price is missing
    df = df.dropna(subset=["quantity", "unit_price"])
    df["quantity"] = df["quantity"].astype(int)

    # Parse dates and drop invalid ones
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"])

    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False, lineterminator="\n")
    print(f"[prepare] {n_raw} rows in -> {len(df)} rows out ({n_raw - len(df)} removed)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

**8.2 `src/transform.py`**

```python
"""Stage 2 - transform: build the features used by an ML model.

Usage: python src/transform.py <clean.csv> <features.csv>
"""
import sys
from pathlib import Path

import pandas as pd

HIGH_VALUE_THRESHOLD = 500.0   # an order is "high value" above this amount


def main(src, dst):
    df = pd.read_csv(src, parse_dates=["order_date"])

    # (Re)compute the order amount: works for V1-V4, whether or not the column exists
    df["total_amount"] = (df["quantity"] * df["unit_price"]).round(2)
    df["order_month"] = df["order_date"].dt.strftime("%Y-%m")
    df["is_high_value"] = (df["total_amount"] >= HIGH_VALUE_THRESHOLD).astype(int)

    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False, lineterminator="\n")
    print(f"[transform] {len(df)} rows, {df.shape[1]} columns written")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

**8.3 `src/stats.py`**

```python
"""Stage 3 - stats: compute simple metrics to check the result.

Usage: python src/stats.py <features.csv> <metrics.json>
"""
import json
import sys
from pathlib import Path

import pandas as pd


def main(src, dst):
    df = pd.read_csv(src)
    metrics = {
        "n_rows": int(len(df)),
        "n_columns": int(df.shape[1]),
        "missing_values": int(df.isna().sum().sum()),
        "total_revenue": round(float(df["total_amount"].sum()), 2),
        "avg_order_value": round(float(df["total_amount"].mean()), 2),
        "high_value_orders": int(df["is_high_value"].sum()),
    }
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        json.dump(metrics, f, indent=2)
        f.write("\n")   # final newline: required by the end-of-file-fixer hook from Lab 1
    print(f"[stats] {metrics}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

> Le `f.write("\n")` final est nécessaire : sinon le hook `end-of-file-fixer` du Lab 1 modifierait `metrics/stats.json` au commit et invaliderait son hash dans `dvc.lock`.

**8.4 Déclarer les stages** (chaque commande sur **une seule ligne**) :

```powershell
dvc stage add -n prepare -d src/prepare.py -d data/sales.csv -o data/processed/sales_clean.csv python src/prepare.py data/sales.csv data/processed/sales_clean.csv

dvc stage add -n transform -d src/transform.py -d data/processed/sales_clean.csv -o data/processed/sales_features.csv python src/transform.py data/processed/sales_clean.csv data/processed/sales_features.csv

dvc stage add -n stats -d src/stats.py -d data/processed/sales_features.csv -M metrics/stats.json python src/stats.py data/processed/sales_features.csv metrics/stats.json

Get-Content dvc.yaml
```

`-n` nom du stage, `-d` dépendance, `-o` sortie mise en cache, `-M` fichier de métriques **non** mis en cache (conservé dans Git). Le reste est la commande.

**8.5 Exécuter, inspecter, relancer :**

```powershell
dvc repro
Get-Content dvc.lock
dvc dag
dvc metrics show

dvc repro
dvc status
```

**8.6 Commiter le pipeline et taguer la base :**

```powershell
git status --short
git add dvc.yaml dvc.lock src data metrics
git commit -m "Add reproducible DVC pipeline (prepare, transform, stats)"
git tag pipeline-base
```

**8.7 Scénario 1 – de nouvelles données arrivent (V4) :**

```powershell
python scripts/make_dataset.py v4
dvc status
dvc add data/sales.csv
dvc repro
dvc metrics diff pipeline-base
git add data/sales.csv.dvc dvc.lock metrics
git commit -m "Update dataset to V4 and rerun pipeline"
git tag data-v4
```

**8.8 Scénario 2 – seul le dernier stage change.** Dans `src/stats.py`, ajoutez cette ligne dans le dictionnaire `metrics`, après `"high_value_orders"` :

```python
        "median_order_value": round(float(df["total_amount"].median()), 2),
```

```powershell
dvc repro
git add src/stats.py dvc.lock metrics
git commit -m "Add median_order_value metric"
```

**8.9 Publier :**

```powershell
dvc push --all-tags
git push origin main
git push origin --tags
```

### Résultats attendus

`dvc.yaml` :

```yaml
stages:
  prepare:
    cmd: python src/prepare.py data/sales.csv data/processed/sales_clean.csv
    deps:
    - data/sales.csv
    - src/prepare.py
    outs:
    - data/processed/sales_clean.csv
  transform:
    cmd: python src/transform.py data/processed/sales_clean.csv data/processed/sales_features.csv
    deps:
    - data/processed/sales_clean.csv
    - src/transform.py
    outs:
    - data/processed/sales_features.csv
  stats:
    cmd: python src/stats.py data/processed/sales_features.csv metrics/stats.json
    deps:
    - data/processed/sales_features.csv
    - src/stats.py
    metrics:
    - metrics/stats.json:
        cache: false
```

Section par section : `stages` est la table racine ; `prepare`, `transform`, `stats` sont les noms des stages ; `cmd` est ce que DVC exécute ; `deps` sont les entrées surveillées (la sortie d'un stage est la dépendance du suivant, c'est ainsi que DVC construit le graphe) ; `outs` sont les résultats mis en cache ; `metrics` avec `cache: false` garde `stats.json` lisible dans Git.

Premier `dvc repro` (abrégé) :

```text
Running stage 'prepare':
> python src/prepare.py data/sales.csv data/processed/sales_clean.csv
[prepare] 17 rows in -> 17 rows out (0 removed)
Running stage 'transform':
[transform] 17 rows, 11 columns written
Running stage 'stats':
[stats] {'n_rows': 17, 'n_columns': 11, 'missing_values': 0, 'total_revenue': 6592.5, 'avg_order_value': 387.79, 'high_value_orders': 5}
Updating lock file 'dvc.lock'
```

`dvc dag` dessine `prepare → transform → stats`. `dvc metrics show` :

```text
Path                 avg_order_value    high_value_orders    missing_values    n_columns    n_rows    total_revenue
metrics\stats.json   387.79             5                    0                 11           17        6592.5
```

`dvc.lock` enregistre la commande ainsi que le `md5` et la `size` de chaque dépendance et sortie (extrait) :

```yaml
schema: '2.0'
stages:
  prepare:
    cmd: python src/prepare.py data/sales.csv data/processed/sales_clean.csv
    deps:
    - path: data/sales.csv
      hash: md5
      md5: cad5c379c5c9ecde8978fb0c1daa07e6
      size: 1146
    ...
```

Le second `dvc repro` affiche `Stage 'prepare' didn't change, skipping` (idem pour les autres) puis `Data and pipelines are up to date.`

**Scénario 1 :** `dvc status` liste les stages comme modifiés ; `dvc repro` ré-exécute **les trois** (les données brutes ont changé, les sorties changent en cascade). Le nouveau MD5 de `sales.csv` est `6224a0dfc76411fd1bb803fc2ee3cd23` (1268 octets). `dvc metrics diff pipeline-base` :

| Métrique | `pipeline-base` (données V3) | Espace de travail (données V4) |
|---|---|---|
| n_rows | 17 | 19 |
| total_revenue | 6592.5 | 8372.1 |
| avg_order_value | 387.79 | 440.64 |
| high_value_orders | 5 | 6 |

**Scénario 2 :** `prepare` et `transform` affichent `didn't change, skipping` ; seul `stats` s'exécute et `metrics/stats.json` gagne `median_order_value`.

### Pourquoi est-ce important ?

Un pipeline remplace « lancez ces scripts dans le bon ordre, je crois » par une **recette vérifiable par la machine**. DVC ne ré-exécute que les stages invalidés (des heures gagnées sur de gros volumes), et `dvc.lock` + un commit Git prouvent que les résultats viennent de *ce* code et de *ces* données.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `output … is already specified in another stage` | Stage déclaré deux fois | Éditez `dvc.yaml` ou utilisez `dvc stage add -f …` |
| `failed to reproduce 'prepare'` | Erreur Python / venv non activé | Lisez la trace ; lancez la commande à la main ; activez `venv` |
| `ModuleNotFoundError: pandas` | Non installé dans le venv actif | `pip install pandas` |
| `dvc repro` ré-exécute tout à chaque fois | Une dépendance change à chaque exécution | Gardez les stages déterministes ; vérifiez `dvc status` |
| Un hook réécrit `metrics/stats.json` au commit | Saut de ligne final manquant | Gardez `f.write("\n")` ; relancez `dvc repro`, `git add`, commit |
| `dvc repro` après un clone : sorties manquantes | Les sorties sont dans le cache/remote, pas dans Git | `dvc pull`, ou `dvc repro` pour les reconstruire |
| Git affiche les sorties du pipeline comme non suivies | Entrées `.gitignore` non commitées | `git add data` |

---

## Bilan du lab

### Compétences acquises

- Expliquer pourquoi Git ne gère pas les gros volumes de données et comment pointeurs + hash résolvent le problème.
- Initialiser DVC ; distinguer les fichiers suivis par Git du contenu suivi par DVC.
- Créer, comparer et taguer des versions V1 → V4 du dataset et relier chaque commit à un état précis du dataset.
- Restaurer n'importe quelle version avec `git checkout` + `dvc checkout` ; savoir quand `dvc pull` est nécessaire.
- Configurer un remote Google Drive de façon sécurisée (identifiants dans `config.local`).
- Partager des données avec un collègue et récupérer après une perte de données locale.
- Construire, exécuter et versionner un pipeline reproductible.

### Récapitulatif des commandes

| Commande | Outil | Rôle |
|---|---|---|
| `git add` / `git commit` | Git | Enregistrer le code et les pointeurs |
| `git tag <nom>` | Git | Nommer une version du dataset |
| `git checkout <tag/commit>` | Git | Déplacer code **et pointeurs** vers un état passé |
| `git push` / `git clone` | Git | Partager / récupérer le dépôt (sans les données) |
| `dvc init` | DVC | Initialiser DVC dans un dépôt Git |
| `dvc add <fichier>` | DVC | Suivre un fichier ; créer le pointeur `.dvc` |
| `dvc status` / `dvc status -c` | DVC | Espace de travail vs pointeurs / cache vs remote |
| `dvc diff <rev1> <rev2>` | DVC | Fichiers de données modifiés entre deux révisions |
| `dvc checkout` | DVC | Cache → espace de travail pour correspondre aux pointeurs (hors ligne) |
| `dvc remote add -d <nom> <url>` | DVC | Déclarer le remote par défaut |
| `dvc remote modify --local …` | DVC | Définir des options privées dans `config.local` |
| `dvc push` / `dvc push --all-tags` | DVC | Envoyer les données (courantes / tous les tags) |
| `dvc pull` | DVC | Télécharger depuis le remote, puis checkout |
| `dvc stage add -n … -d … -o … <cmd>` | DVC | Ajouter un stage de pipeline |
| `dvc repro` / `dvc dag` | DVC | Ré-exécuter les stages périmés / afficher le graphe |
| `dvc metrics show` / `diff` | DVC | Afficher / comparer les métriques |

### QCM (10 questions)

**Q1.** Que contient un fichier `.dvc` stocké dans Git ?
- A. Le dataset complet compressé
- B. Un hash, une taille et un chemin décrivant un fichier de données
- C. Les identifiants Google Drive
- D. L'environnement Python

**Q2.** Pourquoi Git seul est-il inadapté aux gros datasets ?
- A. Git ne peut pas stocker de fichiers texte
- B. Git conserve chaque version complète, ce qui rend les dépôts énormes et lents, avec des limites de taille chez les hébergeurs
- C. Git ne peut pas commiter de fichiers CSV
- D. Git interdit les fichiers binaires

**Q3.** Que devient le hash DVC quand un seul caractère du CSV change ?
- A. Il reste identique
- B. Seuls ses derniers caractères changent
- C. Il devient complètement différent
- D. DVC supprime le dataset

**Q4.** Après `git checkout data-v1`, le CSV montre toujours le contenu V3. Que manque-t-il ?
- A. `dvc push`
- B. `dvc init`
- C. `git pull`
- D. `dvc checkout`

**Q5.** Quelle affirmation sur `dvc checkout` est correcte ?
- A. Il télécharge les données depuis Google Drive
- B. Il aligne l'espace de travail sur les pointeurs en utilisant le cache local
- C. Il crée une nouvelle branche Git
- D. Il envoie le cache vers le remote

**Q6.** Après un `git clone`, pourquoi `data/sales.csv` est-il absent ?
- A. Le clone a échoué
- B. Git supprime les fichiers CSV
- C. Le CSV est ignoré par Git et stocké dans le cache/remote DVC : `dvc pull` est nécessaire
- D. DVC n'est pas installé sur GitHub

**Q7.** Où faut-il stocker le client secret OAuth Google ?
- A. `README.md`
- B. `.dvc/config`, puis le commiter
- C. `data/sales.csv.dvc`
- D. `.dvc/config.local` (défini avec `--local`)

**Q8.** Un simple `dvc push` n'a envoyé que la V3. Comment envoyer aussi V1 et V2 (taguées) ?
- A. `git push --force`
- B. `dvc push --all-tags`
- C. `dvc init -f`
- D. `dvc remove`

**Q9.** Dans `dvc.yaml`, quel est le rôle de `deps` ?
- A. Lister les branches Git
- B. Stocker des mots de passe
- C. Lister les entrées dont la modification invalide le stage
- D. Définir le dossier Google Drive

**Q10.** `dvc repro` est lancé deux fois de suite sans changement. Que se passe-t-il la seconde fois ?
- A. Tous les stages sont ré-exécutés
- B. DVC supprime les sorties
- C. DVC demande de se réauthentifier
- D. Les stages sont sautés car les hash correspondent à `dvc.lock`

### Questions de réflexion

1. Un collègue veut commiter un CSV de 300 Mo dans Git « juste cette fois ». Citez trois problèmes que cela crée et comment `dvc add` les évite.
2. Pourquoi un diff ligne à ligne d'un CSV (ex. V2 → V3, avec une nouvelle colonne) est-il souvent peu utile, et que compare DVC à la place ?
3. Expliquez la différence entre `dvc checkout` et `dvc pull`. Quand `dvc checkout` ne suffit-il pas ?
4. Pourquoi l'identifiant du dossier Drive peut-il être commité alors que `gdrive_client_secret` ne le peut pas ?
5. Quels deux artefacts un collègue doit-il obtenir pour reproduire un modèle entraîné il y a six mois, et d'où ?
6. En quoi `dvc.yaml` et `dvc.lock` diffèrent-ils, et pourquoi commiter les deux ?

### Exercice final : créer, pousser et restaurer une nouvelle version (V5)

1. Générez une V5 en ajoutant une colonne et en supprimant une ligne du dataset courant :
   ```powershell
   python -c "import pandas as pd; df=pd.read_csv('data/sales.csv'); df['is_weekend']=pd.to_datetime(df['order_date']).dt.dayofweek>=5; df=df[df['order_id']!=1002]; df.to_csv('data/sales.csv', index=False, lineterminator='\n')"
   ```
2. Vérifiez `dvc status`, puis suivez-la : `dvc add data/sales.csv`.
3. Lancez `dvc repro` et notez les nouveaux `n_rows` / `n_columns` dans `dvc metrics show`.
4. Commitez (`git add data/sales.csv.dvc dvc.lock metrics`, `git commit -m "Dataset V5"`) et taguez `data-v5`.
5. Publiez : `dvc push --all-tags`, `git push origin main`, `git push origin --tags` ; confirmez avec `dvc status -c`.
6. Simulez la perte : `Remove-Item -Recurse -Force data\sales.csv, .dvc\cache`.
7. Restaurez avec `dvc pull` ; vérifiez que la colonne `is_weekend` existe et que la commande `1002` est absente.
8. Revenez à la V3 : `git checkout data-v3` + `dvc pull`, comptez les lignes (18), puis `git checkout main` + `dvc checkout`.
9. **À rendre :** `git log --oneline --decorate`, le contenu de `data/sales.csv.dvc`, et une capture d'écran du dossier Drive (masquez votre e-mail ; ne montrez jamais d'identifiants).

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | Un fichier `.dvc` est un pointeur : hash MD5, taille, chemin. |
| 2 | **B** | Git stocke chaque version complète, l'historique grossit vite ; les hébergeurs limitent aussi la taille des fichiers. |
| 3 | **C** | Le MD5 est l'empreinte de tout le contenu ; la moindre modification donne un hash sans rapport. |
| 4 | **D** | `git checkout` ne change que le pointeur ; `dvc checkout` aligne le fichier de données. |
| 5 | **B** | Il utilise le cache local et ne contacte jamais le remote. |
| 6 | **C** | Git ne clone que ce qu'il suit ; le CSV est géré par DVC, d'où le `dvc pull`. |
| 7 | **D** | `--local` écrit dans `.dvc/config.local`, ignoré par Git. |
| 8 | **B** | `dvc push --all-tags` envoie les données référencées par tous les tags Git. |
| 9 | **C** | `deps` sont des entrées surveillées ; un hash modifié par rapport à `dvc.lock` relance le stage. |
| 10 | **D** | DVC compare les hash à `dvc.lock` et saute les stages inchangés. |

---

## Fin du lab

Vous avez terminé ce lab avec succès. Avant de fermer :

- [ ] `git status` est propre et `dvc status` ne signale aucun changement.
- [ ] `dvc status -c` indique que le cache et le remote sont synchronisés.
- [ ] Aucun secret n'est commité : `git ls-files | Select-String "config.local|secret|credentials"` n'affiche rien (🐧 `git ls-files | grep -Ei "config.local|secret|credentials"`).
- [ ] Fermez le dossier du projet dans VS Code : *File > Close Folder*.
