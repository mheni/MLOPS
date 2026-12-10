# Lab 2 – Data Versioning and Reproducibility with DVC and Google Drive

> **Course:** MLOps Fundamentals · **Level:** Beginner · **Estimated completion time:** 3 h 30 – 4 h
> **Prerequisite:** *Lab 1 – Initialize an ML Project with GitHub, Virtual Environments, and Pre-Commit Hooks* (repository `mlops-lab01-project`, virtual environment `venv`, pre-commit hooks installed)
> **Platform:** Windows + VS Code + PowerShell. 🐧 marks Linux/macOS differences.

---

## Table of Contents

- [Lab Overview](#lab-overview)
- [Task 1: Preparing the ML Project](#task-1-preparing-the-ml-project)
- [Task 2: Initializing DVC in the Project](#task-2-initializing-dvc-in-the-project)
- [Task 3: Creating and Tracking the First Dataset (V1)](#task-3-creating-and-tracking-the-first-dataset-v1)
- [Task 4: Understanding Data Versioning – V1, V2 and V3](#task-4-understanding-data-versioning--v1-v2-and-v3)
- [Task 5: Comparing and Restoring Dataset Versions](#task-5-comparing-and-restoring-dataset-versions)
- [Task 6: Configuring Google Drive as a DVC Remote](#task-6-configuring-google-drive-as-a-dvc-remote)
- [Task 7: Simulating Collaboration and Data Recovery](#task-7-simulating-collaboration-and-data-recovery)
- [Task 8: Building a Reproducible Pipeline with dvc.yaml](#task-8-building-a-reproducible-pipeline-with-dvcyaml)
- [Lab Review](#lab-review)
- [Quiz Answer Key](#quiz-answer-key)
- [Stop](#stop)

---

## Lab Overview

### Context and scenario

You are a data scientist in a team building a **sales-analysis model**. Every week the data team delivers a new CSV extract: rows are added, prices corrected, cancelled orders removed, and sometimes a column appears. One day model accuracy drops and your manager asks: *"Which exact data trained last month's model, and can you rebuild it?"* Git alone cannot answer. **Git + DVC (Data Version Control)**, with **Google Drive** as free shared storage, can.

### Git versus DVC

| Question | Git | DVC |
|---|---|---|
| Designed for | Small text files (source code) | Large files, datasets, models |
| Stored in the repository | Full content of every version | Small **pointer files** (`.dvc`) containing an MD5 hash |
| A 2 GB dataset modified 10 times | Repository grows by up to ~20 GB (GitHub blocks files over 100 MB) | Repository stays a few KB; data lives in a cache and a remote |
| Diff / merge | Line by line, excellent for code | Compares hashes; line diffs of big data are not meaningful |
| Data goes to | GitHub | DVC cache (local) and **remote storage** (Google Drive) |

> **Key idea:** *Git versions the pointer, DVC versions the data.* Each Git commit references one exact dataset state through the hash stored in a `.dvc` file.

### Architecture

```mermaid
flowchart LR
    subgraph LOCAL["Your computer"]
        WS["Workspace<br/>data/sales.csv"]
        CACHE[".dvc/cache<br/>(local DVC cache)"]
        META["Git repository<br/>code + sales.csv.dvc + dvc.yaml"]
    end
    GH[("GitHub<br/>code and .dvc pointers")]
    GD[("Google Drive folder<br/>actual data, DVC remote")]

    WS -- "dvc add" --> CACHE
    CACHE -- "dvc checkout" --> WS
    WS -. "creates pointer" .-> META
    META -- "git push / git pull" --> GH
    CACHE -- "dvc push" --> GD
    GD -- "dvc pull" --> CACHE
```

The dataset never goes to GitHub. `dvc add` copies it into the local cache and creates a small pointer that Git tracks. `git push` sends pointers to GitHub; `dvc push` sends data to Google Drive. A teammate needs **both**.

| Tool | Responsibility | Typical commands |
|---|---|---|
| **Git** | History of code, pointers, pipeline definitions | `git add`, `commit`, `checkout`, `push` |
| **DVC** | Data tracking, cache, remote sync, pipelines | `dvc add`, `checkout`, `push`, `pull`, `repro` |
| **GitHub** | Shared Git repository | remote `origin` |
| **Google Drive** | Shared data storage (DVC remote) | remote `gdrive-remote` |

### Learning objectives

1. Explain why Git alone cannot version large datasets and how DVC complements it.
2. Initialize DVC and describe the files it creates.
3. Track a dataset with `dvc add` and interpret the `.dvc` file and MD5 hash.
4. Create and compare three dataset versions (V1, V2, V3) and link each to a Git commit.
5. Restore any version with `git checkout` + `dvc checkout`.
6. Configure Google Drive as a DVC remote, authenticate safely, use `dvc push` / `dvc pull`.
7. Simulate team collaboration with a second clone.
8. Build and run a reproducible pipeline (`dvc.yaml`, `dvc.lock`, `dvc repro`).

### Technical baseline

| Component | Version | Note |
|---|---|---|
| Python | 3.10 – 3.12 recommended | DVC 3.x requires Python ≥ 3.9 |
| DVC | 3.x | Syntax of this lab: `dvc stage add`, cache layout `.dvc/cache/files/md5/`. Do **not** mix with DVC 2 tutorials (`dvc run`, `.dvc/cache/ab/cdef…`) |
| Google Drive plugin | `dvc-gdrive` (via the `dvc[gdrive]` extra); latest release 3.0.1 at the time of writing | Requires **your own Google Cloud OAuth client** (Task 6) |
| Git | 2.30+ | |

### Deliverables

- GitHub repository with `.dvc/config`, `.dvcignore`, `data/sales.csv.dvc`, `dvc.yaml`, `dvc.lock`, `src/*.py`, `scripts/make_dataset.py`, `requirements.txt`.
- Git tags `data-v1` to `data-v4`, and `pipeline-base`.
- All dataset versions stored in your Google Drive folder.
- A second clone where `dvc pull` restored the data.
- Quiz answers, reflection answers and the final exercise.

### Project structure at the end

```text
mlops-lab01-project/
├── .dvc/  .dvcignore  .pre-commit-config.yaml
├── data/
│   ├── sales.csv            # DVC-tracked (git-ignored)
│   ├── sales.csv.dvc        # pointer tracked by Git
│   └── processed/           # pipeline outputs (Task 8)
├── scripts/make_dataset.py
├── src/{prepare,transform,stats}.py
├── metrics/stats.json
├── dvc.yaml  dvc.lock  requirements.txt
└── venv/                    # not committed
```

> ℹ️ **Companion ZIP:** the files `scripts/make_dataset.py`, `src/*.py` and `requirements.txt` are provided ready-to-use in the ZIP delivered with this lab. You may copy them instead of typing them; the code is also printed in the tasks.

---

## Task 1: Preparing the ML Project

### Objective

Re-open the Lab 1 project, activate the virtual environment, check Python and Git, and install DVC with Google Drive support.

### Concept Explanation

DVC is a **Python package** installed in the project's virtual environment, so each project keeps its own DVC version. The `gdrive` *extra* installs the plugin `dvc-gdrive`; without it, `gdrive://` remotes fail. The Lab 1 **pre-commit hooks** (`trailing-whitespace`, `end-of-file-fixer`, `check-yaml`) stay active: they will run on the files you commit in this lab.

### Step-by-Step Instructions

1. Open **VS Code** → *File → Open Folder* → `C:\Users\student\mlops-lab01-project` (adapt to your path).
2. Open *Terminal → New Terminal*.
3. Activate the Lab 1 virtual environment `venv`.
4. Check Python, pip, Git, pre-commit.
5. Check the repository is clean and on `main`.
6. Install DVC with Google Drive support, then verify.
7. Ignore the virtual environment folder in Git, and record the dependencies.

> **No Lab 1 repository?** Create a new one on GitHub (with a README), then:
> ```powershell
> git clone https://github.com/<your-username>/mlops-lab01-project.git
> cd mlops-lab01-project
> pip install virtualenv
> virtualenv venv
> .\venv\Scripts\activate
> pip install pre-commit
> ```
> and recreate `.pre-commit-config.yaml` as in Lab 1, then run `pre-commit install`.

### Commands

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

Now ignore `venv/` (Lab 1 did not) and record the dependencies:

```powershell
Add-Content .gitignore "venv/"
Set-Content -Path requirements.txt -Value @("dvc[gdrive]>=3,<4", "pandas")
git add .gitignore requirements.txt
git commit -m "Add DVC and pandas to requirements"
```

🐧 Linux/macOS: `source venv/bin/activate`; `python3` if `python` is missing; `echo "venv/" >> .gitignore`. Keep the quotes around `"dvc[gdrive]"` (PowerShell, zsh).

### Expected Results

- The prompt starts with `(venv)`.
- `python --version` shows 3.9 or higher (3.10–3.12 recommended).
- `dvc --version` prints `3.x.y`; `pip show dvc-gdrive` prints `Name: dvc-gdrive` and a version.
- `git status` is clean on `main`. The commit runs the Lab 1 hooks (`Passed` / `Skipped`).

### Why Does It Matter?

Pinning DVC to the 3.x line gives every teammate and CI server the same syntax and cache format. Reproducibility starts with the **environment**, not only with the data.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `running scripts is disabled` on activation | PowerShell execution policy | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, reopen terminal |
| `dvc : The term 'dvc' is not recognized` | venv not active or install failed | Activate `venv`; try `python -m dvc --version` |
| `no matches found: dvc[gdrive]` (zsh) | Missing quotes | `pip install "dvc[gdrive]"` |
| `Could not find a version that satisfies…` | Python < 3.9 | Install Python 3.10+, recreate the venv |
| Commit fails after hooks modified files | `trailing-whitespace` / `end-of-file-fixer` fixed them | `git add .`, commit again |

---

## Task 2: Initializing DVC in the Project

### Objective

Initialize DVC inside the Git repository and understand each generated file and who tracks it.

### Concept Explanation

`dvc init` must run **inside a Git repository**. It creates `.dvc/` (configuration and local cache) and `.dvcignore`. DVC works *next to* Git: small configuration files go to Git, heavy objects stay in the DVC cache.

| Item | Tracked by | Role |
|---|---|---|
| `.dvc/config` | **Git** | Project DVC configuration (remote URL, default remote) |
| `.dvc/config.local` | *Nobody (git-ignored)* | **Private** settings: secrets (Task 6) |
| `.dvc/.gitignore` | **Git** | Makes Git ignore `.dvc/cache`, `.dvc/tmp`, `config.local` |
| `.dvc/cache/` | **DVC (local only)** | Content-addressed store of every data version |
| `.dvcignore` | **Git** | Patterns DVC must ignore |
| `*.dvc` files | **Git** | Pointers: hash + size + path |

What Git stores: code, pointers, configuration. What the DVC cache stores: the real content of each dataset version, named by its hash.

### Step-by-Step Instructions

1. Run `dvc init`.
2. Check what Git staged.
3. Read the generated files.
4. Commit.
5. (Optional) disable anonymous analytics.

### Commands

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

### Expected Results

`dvc init` prints `Initialized DVC repository.` and a note about analytics. `git status` shows files **already staged** (DVC runs `git add` itself):

```text
Changes to be committed:
        new file:   .dvc/.gitignore
        new file:   .dvc/config
        new file:   .dvcignore
```

`.dvc/.gitignore` lists `/config.local`, `/tmp`, `/cache`. `.dvc/config` is empty for now. `git log` shows `Initialize DVC`.

### Why Does It Matter?

Knowing which files are public (committed) and which are private or heavy (cache, `config.local`) avoids the two classic mistakes: committing secrets and expecting data inside Git.

### Troubleshooting

| Symptom | Solution |
|---|---|
| `you are not inside of a git repository` | `cd` into the repo (or `git init`), rerun `dvc init` |
| `'.dvc' exists` | DVC is already initialized; skip (`dvc init -f` resets it) |
| Commit blocked by hooks | Let hooks fix files, `git add .`, commit again |

---

## Task 3: Creating and Tracking the First Dataset (V1)

### Objective

Create a small realistic sales dataset, track it with `dvc add`, read the `.dvc` pointer, and commit it.

### Concept Explanation

`dvc add data/sales.csv`:

1. Computes the **MD5 hash** of the content (same content → same hash; one changed byte → a completely different hash).
2. Stores the file in the cache at `.dvc/cache/files/md5/<first 2 chars>/<rest of hash>` and keeps a copy/link in `data/`.
3. Writes `data/sales.csv.dvc`, a tiny YAML pointer.
4. Adds `/sales.csv` to `data/.gitignore`, so **Git ignores the CSV**.

> **Why a `.dvc` file instead of the CSV in Git?** The pointer is a few lines of text: cheap, diff-friendly, and it names *exactly* which data a commit needs. The CSV may be gigabytes.

The dataset (8 columns, typical for sales forecasting or customer-value models). V1 has 10 orders and one **deliberate data-quality problem**: order `1010` has no quantity.

| Column | Meaning |
|---|---|
| `order_id`, `customer_id` | Identifiers |
| `product`, `category` | What was sold |
| `quantity`, `unit_price` | Numeric features |
| `country`, `order_date` | Context |

To guarantee **identical bytes and hashes** for everyone, you generate the files with a script (LF line endings, UTF-8).

### Step-by-Step Instructions

1. Create the folders.
2. Create `scripts/make_dataset.py`.
3. Ignore `snapshots/` (a personal comparison aid) and commit the script.
4. Generate and inspect V1.
5. Track with `dvc add`; read the pointer.
6. Commit and tag.

### Commands

```powershell
New-Item -ItemType Directory -Force data, scripts, snapshots | Out-Null
```
🐧 `mkdir -p data scripts snapshots`

Create `scripts/make_dataset.py`:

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

### Expected Results

Representative CSV:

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

11 lines (header + 10 rows); `Get-FileHash` shows `B6E70A538BF00C3107C71F700913283A` (upper-case in PowerShell, lower-case in DVC). Before `dvc add`, `git status --short` shows `?? data/sales.csv`; after it, the CSV disappears and only `?? data/.gitignore` and `?? data/sales.csv.dvc` remain. DVC prints `To track the changes with git, run: git add …`.

`data/sales.csv.dvc`:

```yaml
outs:
- md5: b6e70a538bf00c3107c71f700913283a
  size: 629
  hash: md5
  path: sales.csv
```

`data/.gitignore` contains `/sales.csv`. The cache holds one object: `.dvc\cache\files\md5\b6\e70a538bf00c3107c71f700913283a`. `dvc status` → `Data and pipelines are up to date.`

> If your hash differs: check you copied the script exactly and that the file is 629 bytes with `LF` line endings (shown in the VS Code status bar).

### Why Does It Matter?

The `.dvc` file is the **bridge** between Git and your data. Anyone with this commit knows *precisely* which bytes (`b6e70a53…`) an experiment used, without Git storing the CSV.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `output 'data/sales.csv' is already tracked by SCM (Git)` | CSV was committed before | `git rm -r --cached data/sales.csv`, commit, rerun `dvc add` |
| Hash differs from the lab | CRLF line endings or a typo | Regenerate with the script; never edit in Excel |
| Hook modifies a file during commit | Lab 1 hooks | `git add` the fixed file and commit again |
| Cache seems to duplicate the file | NTFS has no reflink | Normal: DVC copies; fine for small files |

---

## Task 4: Understanding Data Versioning – V1, V2 and V3

### Objective

Create three successive dataset versions, observe how the pointer and hash change, and connect each Git commit to one exact dataset state.

### Concept Explanation

DVC is **content-addressed**. When the file changes, the hash changes, the *new* content is stored under the new hash, and the old object **stays in the cache**. Nothing is overwritten.

```mermaid
flowchart TB
    C1["Commit A, tag data-v1<br/>sales.csv.dvc md5 b6e70a53"]
    C2["Commit B, tag data-v2<br/>sales.csv.dvc md5 f99814f7"]
    C3["Commit C, tag data-v3<br/>sales.csv.dvc md5 cad5c379"]
    C1 --> C2 --> C3

    O1[("cache object b6e70a53<br/>V1 - 10 rows - 8 cols")]
    O2[("cache object f99814f7<br/>V2 - 14 rows - 8 cols")]
    O3[("cache object cad5c379<br/>V3 - 17 rows - 9 cols")]

    C1 -. points to .-> O1
    C2 -. points to .-> O2
    C3 -. points to .-> O3
```

The top row is the Git history. Each commit contains a different pointer; each pointer references a different cache object. All three objects coexist locally, so any version can be restored without downloading anything.

| Version | Changes | Rows × Cols | Bytes | MD5 | Commit / tag |
|---|---|---|---|---|---|
| **V1** | Initial dataset, 1 missing quantity | 10 × 8 | 629 | `b6e70a538bf00c3107c71f700913283a` | "Add sales dataset V1…" / `data-v1` |
| **V2** | +5 rows (1011–1015); 2 values modified (1003 price 45→49; 1010 quantity empty→1); 1 row deleted (1008) | 14 × 8 | 854 | `f99814f75ea9eed24d16a85dfdd28af1` | "Update sales dataset to V2…" / `data-v2` |
| **V3** | +3 rows (1016–1018); new column `total_amount` | 17 × 9 | 1146 | `cad5c379c5c9ecde8978fb0c1daa07e6` | "Update sales dataset to V3…" / `data-v3` |

Commit IDs differ on your machine; hashes and sizes must match.

### Step-by-Step Instructions

**Part A – V2:** generate, snapshot, check `dvc status`, `dvc add`, diff the pointer, commit, tag, compare CSVs.
**Part B – V3:** same, with a schema change.
**Part C:** verify that three objects coexist in the cache.

### Commands

```powershell
# Part A - V2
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
# Part B - V3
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
# Part C - the three objects
Get-ChildItem -Recurse .dvc\cache\files\md5 | Where-Object { -not $_.PSIsContainer } | Select-Object FullName, Length
```
🐧 `find .dvc/cache/files/md5 -type f -exec ls -l {} \;`

### Expected Results

**V2.** `dvc status` detects the change before `dvc add`:

```text
data\sales.csv.dvc:
        changed outs:
                modified:           data\sales.csv
```

After `dvc add`, `git status --short` shows only ` M data/sales.csv.dvc`. The pointer diff has just two changed lines:

```diff
 outs:
-- md5: b6e70a538bf00c3107c71f700913283a
-  size: 629
+- md5: f99814f75ea9eed24d16a85dfdd28af1
+  size: 854
   hash: md5
   path: sales.csv
```

CSV diff (exit code 1 means "files differ", which is normal):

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

15 lines. **Why did the hash change?** MD5 depends on every byte: rows were added, removed and edited, so the fingerprint is completely unrelated to V1's. The cache now holds two objects (`b6/…`, `f9/…`).

**V3.** New header and first lines:

```csv
order_id,customer_id,product,category,quantity,unit_price,country,order_date,total_amount
1001,C01,Laptop,Electronics,1,850.00,Tunisia,2026-01-05,850.00
1002,C02,Mouse,Accessories,2,15.50,France,2026-01-06,31.00
1003,C03,Keyboard,Accessories,1,49.00,Tunisia,2026-01-07,49.00
```

The pointer now has `md5: cad5c379c5c9ecde8978fb0c1daa07e6` and `size: 1146`. Because a column was added, **every line** of the file differs, so `--stat` reports about 17–18 changed lines: a line diff cannot say "just one column was added", which is why DVC compares hashes. `git log --oneline --decorate` (IDs differ):

```text
d4e5f6a (HEAD -> main, tag: data-v3) Update sales dataset to V3 (+3 rows, new column total_amount)
c3d4e5f (tag: data-v2) Update sales dataset to V2 (+5 rows, 2 values fixed, 1 row removed)
b2c3d4e (tag: data-v1) Add sales dataset V1 (10 rows) tracked with DVC
...
```

**Part C** lists **three** objects with lengths **629**, **854** and **1146**.

### Why Does It Matter?

A model trained in March must be reproducible in September. A Git tag (`data-v2`) plus a DVC pointer gives an **immutable, named snapshot of the training data** while the repository stays tiny.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `dvc status` says "up to date" after regenerating | Script run from the wrong folder | Run from the project root |
| You committed without `dvc add` | Pointer still has the old hash | `dvc add data/sales.csv`, `git add data/sales.csv.dvc`, `git commit --amend --no-edit` (only if not pushed) |
| `tag 'data-v2' already exists` | Tag created twice | `git tag -d data-v2`, retag on the right commit |
| `git diff --no-index` prints nothing | Identical files | Copy the snapshot *after* generating the version |
| Hashes differ from the table | CRLF or manual edit | Use the script, never Excel |

---

## Task 5: Comparing and Restoring Dataset Versions

### Objective

Travel back in time from V3 to V1 and return, and watch the content of `data/sales.csv` change.

### Concept Explanation

Restoring data is a **two-step operation done by two tools**:

```mermaid
sequenceDiagram
    participant U as You
    participant G as Git
    participant D as DVC
    participant C as Local cache
    participant R as Remote Google Drive
    U->>G: git checkout data-v1
    G-->>U: sales.csv.dvc now points to hash b6e70a53
    U->>D: dvc checkout
    D->>C: look for object b6e70a53
    C-->>D: found in local cache
    D-->>U: data/sales.csv replaced by V1
    Note over D,R: If the object is NOT in the cache,<br/>dvc pull downloads it from the remote
```

`git checkout` only changes the small pointer. `dvc checkout` then makes the real CSV match the pointer **using the local cache**. Only when the object is missing from the cache do you need `dvc pull`.

| Command | Scope | What it does | Network |
|---|---|---|---|
| `git checkout <tag/commit>` | Git | Moves code **and pointers** to that commit | No |
| `dvc checkout` | Cache → workspace | Makes data files match the current pointers | No |
| `dvc push` | Cache → **remote** | Uploads cached objects to Google Drive | Yes |
| `dvc pull` | **Remote** → cache → workspace | Downloads missing objects, then checks out | Yes |

> **Restoring locally ≠ retrieving remotely.** `dvc checkout` never contacts Google Drive. `dvc pull` = `dvc fetch` (remote → cache) + `dvc checkout` (cache → workspace).

### Step-by-Step Instructions

1. Show history and tags.
2. Compare versions (`git diff` on pointers, `dvc diff`).
3. Go to V1, restore, check.
4. Go to V2, restore, check.
5. Return to the latest version.
6. Final check.

### Commands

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
> 🐧 `wc -l`, `grep -E "1008|1011"`, `md5sum`. If your branch is `master`, use `git checkout master`.

### Expected Results

| Step | Git message | CSV lines | Check |
|---|---|---|---|
| `git checkout data-v1`, before `dvc checkout` | `HEAD is now at … (detached HEAD)` | still 18 (V3 content!) | `dvc status` reports `modified: data\sales.csv`: data and pointer are out of sync |
| After `dvc checkout` on V1 | – | **11** | Order `1008` **exists**, `1011` does not; 8 columns; MD5 `B6E70A53…` |
| V2 | – | **15** | `1008` gone, `1011` exists; MD5 `F99814F7…` |
| Back on `main` + `dvc checkout` | `Switched to branch 'main'` | **18** | Header ends with `total_amount`; MD5 `CAD5C379…` |

`dvc diff data-v1 data-v3` is similar to:

```text
Modified:
    data/sales.csv
files summary: 1 modified
```

Final `git status`: working tree clean; `dvc status`: `Data and pipelines are up to date.` (exact wording of messages varies slightly across 3.x versions).

> **Detached HEAD:** checking out a tag is fine for *reading*. Do not commit there; `git checkout main` takes you back.

### Why Does It Matter?

This is how you **reproduce an old experiment**: check out the model's commit, run `dvc checkout`, and you hold the same code and data as then. It is also your **rollback** when a new dataset breaks a model.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| CSV still shows V3 after `git checkout data-v1` | Missing `dvc checkout` | Run it: Git does not touch DVC-tracked files |
| `Some of the cache files do not exist locally` | Object not in cache | `dvc pull` (after Task 6) |
| `Your local changes would be overwritten` | Uncommitted changes | Commit or `git stash` |
| `invalid reference: main` | Branch named `master` | `git branch` |
| You committed in detached HEAD | | `git switch -c rescue-branch` to keep it |

---

## Task 6: Configuring Google Drive as a DVC Remote

### Objective

Create a Google Drive folder, declare it as the DVC remote `gdrive-remote`, authenticate **without exposing secrets**, and push all dataset versions.

### Concept Explanation

The local cache lives on your machine. If it dies, or a colleague needs your data, you need a **remote storage**: GitHub for *data objects*. DVC supports S3, Azure, SSH… and **Google Drive** (free).

```mermaid
flowchart LR
    A["Developer laptop<br/>.dvc/cache"] -- "dvc push (OAuth)" --> B[("Google Drive folder<br/>files/md5/...")]
    B -- "dvc pull (OAuth)" --> C["Teammate laptop<br/>.dvc/cache"]
    A -- "git push" --> G[("GitHub")]
    G -- "git clone / pull" --> C
```

| | GitHub repository | DVC remote on Google Drive |
|---|---|---|
| Stores | Code, `.dvc` pointers, `dvc.yaml`, `.dvc/config` | The data objects (V1, V2, V3…) |
| Layout | Readable files | Hash-organized: `files/md5/b6/e70a…` |
| Sync with | `git push` / `git pull` | `dvc push` / `dvc pull` |
| Authentication | GitHub account / token | Google OAuth |

### How Google Drive authentication works

DVC uses the **Google Drive API**. Per the DVC documentation, this requires a **Google Cloud project with the Drive API enabled and its own OAuth credentials (client ID and client secret)**. The flow:

1. You create an *OAuth client* of type **Desktop app**; it gives a **client ID** and **client secret**.
2. You store them in `.dvc/config.local`, **ignored by Git**.
3. On the first `dvc push`/`dvc pull`, DVC opens your browser (or prints a URL). You sign in and approve access.
4. DVC saves a **token** locally (by default under `.dvc/tmp/`, git-ignored) and reuses it silently.

> ⚠️ **Security rules**
> - **Never** commit or paste in GitHub, chats or screenshots: the client secret, tokens, `config.local`, or any `*.json` credentials file.
> - Always use `--local` for `gdrive_client_secret`: it writes to `.dvc/config.local`, not `.dvc/config`.
> - If a secret leaks, delete the OAuth client in Google Cloud and create a new one.

> ℹ️ *Alternative, not used here:* a **service account** (JSON key) is recommended by DVC for automation/CI (`gdrive_use_service_account true`, key path set with `--local`, Drive folder shared with the service account's e-mail).

### Step-by-Step Instructions

**Part A – Drive folder.** Open <https://drive.google.com> → *New → New folder* → `dvc-ml-lab2`. Open it; the URL is `https://drive.google.com/drive/folders/<FOLDER_ID>`. Copy `<FOLDER_ID>`.

**Part B – OAuth credentials (free).** Console labels change over time (e.g., "Google Auth Platform"); the logic stays the same. If your trainer supplies a shared client ID/secret, skip to Part C and get them **outside GitHub**.

1. <https://console.cloud.google.com> → create a project (e.g., `dvc-lab`).
2. *APIs & Services → Library* → **Google Drive API** → **Enable**.
3. *OAuth consent screen* (or *Google Auth Platform*): **External**, app name, your e-mail. In **Testing** mode, add your Google account under **Test users**.
4. *Credentials → Create credentials → OAuth client ID* → **Desktop app** → Create.
5. Copy the **Client ID** (ends with `.apps.googleusercontent.com`) and the **Client secret**.

**Part C – Configure the remote** (replace placeholders):

```powershell
dvc remote add -d gdrive-remote gdrive://<FOLDER_ID>
dvc remote modify --local gdrive-remote gdrive_client_id "<CLIENT_ID>.apps.googleusercontent.com"
dvc remote modify --local gdrive-remote gdrive_client_secret "<CLIENT_SECRET>"

dvc remote list
Get-Content .dvc\config
Get-Content .dvc\config.local
git status --short
```

**Part D – Commit the non-secret configuration:**

```powershell
git add .dvc/config
git commit -m "Configure Google Drive as default DVC remote"
```

**Part E – First push (authentication):**

```powershell
dvc push --all-tags
```

A browser tab opens (or DVC prints a URL):

1. Choose your Google account (a **test user**).
2. *"Google hasn't verified this app"* appears. This is expected because **you** created the app: **Advanced → Go to <app name> (unsafe)**.
3. Review the permission: DVC needs access to Drive files to create and read its objects (consent text typically reads "See, edit, create and delete…" Drive files). Click **Continue/Allow**.
4. The browser confirms the flow is complete; return to the terminal.

```powershell
dvc status -c
dvc remote list
```

Finally open the Drive folder in your browser.

> **Why `--all-tags`?** A plain `dvc push` uploads only data referenced by the **current** commit (V3). V1 and V2 belong to older commits: `--all-tags` pushes the data of every tag; `-A`/`--all-commits` pushes every commit.

### Expected Results

`dvc remote list` → `gdrive-remote   gdrive://<FOLDER_ID>`.

`.dvc/config` (committed, no secret):

```ini
[core]
    remote = gdrive-remote
['remote "gdrive-remote"']
    url = gdrive://<FOLDER_ID>
```

`.dvc/config.local` (**never committed**):

```ini
['remote "gdrive-remote"']
    gdrive_client_id = <CLIENT_ID>.apps.googleusercontent.com
    gdrive_client_secret = <CLIENT_SECRET>
```

`git status --short` must **not** list `config.local`. `dvc push --all-tags` ends with a message like `3 files pushed`; `dvc status -c` → `Cache and remote 'gdrive-remote' are in sync.` The Drive folder contains a `files/md5/` hierarchy of two-character subfolders with hash-named objects, **not** CSV names: Drive is only a storage backend.

### Why Does It Matter?

Without a remote, "versioned data" lives on one laptop. With one, data is shareable, recoverable after a disk failure, and available to CI. Secrets in `config.local` let you publish the repository safely.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `Error 403: access_denied` / "has not completed the verification process" | Account not a **test user** | Add it in OAuth consent screen → Test users |
| "Google hasn't verified this app" | Normal for personal OAuth apps | *Advanced → Go to app (unsafe)*, only for **your own** app |
| `invalid_client` / `redirect_uri_mismatch` | Wrong client type or ID/secret | Recreate the client as **Desktop app**; recopy |
| `Access Not Configured` / Drive API not used | API not enabled | Enable **Google Drive API** in the same project; wait a minute |
| DVC asks for credentials again | `config.local` missing the values | Rerun the two `dvc remote modify --local` commands |
| Worked, then fails after ~a week | Apps in *Testing* status can have expiring refresh tokens | Delete `.dvc/tmp/gdrive-user-credentials.json`, rerun `dvc push` to re-authenticate |
| Browser does not open (SSH/WSL) | No GUI | Open the printed URL on your PC and paste back the code if asked |
| `Unsupported URL type gdrive://` | Plugin missing | `pip install "dvc[gdrive]"` in the active venv |
| Rate-limit / quota errors | Google throttling | Wait, retry; DVC resumes with what is missing |
| Secret committed by mistake | | Rotate it in Google Cloud immediately; rewriting history alone is **not** enough |

---

## Task 7: Simulating Collaboration and Data Recovery

### Objective

Prove that a teammate can rebuild the project from GitHub + Google Drive, and that deleted local data can be recovered.

### Concept Explanation

`git clone` downloads **Git objects only**: code, `.dvc` pointers, `dvc.yaml`. `data/sales.csv` is git-ignored and lives in the DVC cache/remote, so after a clone the data **does not exist** until you run `dvc pull`.

```mermaid
sequenceDiagram
    participant A as Alice - project owner
    participant GH as GitHub
    participant GD as Google Drive
    participant B as Bob - second clone
    A->>GH: git push (code, .dvc pointers, tags)
    A->>GD: dvc push (data objects)
    B->>GH: git clone
    GH-->>B: code and sales.csv.dvc but NO CSV
    B->>B: virtualenv venv, pip install -r requirements.txt
    B->>B: dvc remote modify --local (own credentials)
    B->>GD: dvc pull (browser authentication)
    GD-->>B: data objects
    B->>B: data/sales.csv restored (V3)
```

Alice publishes twice (Git + DVC); Bob retrieves twice (clone + pull) and configures **his own** credentials, since secrets are never in the repository.

### Step-by-Step Instructions

**Part A – Publish (Alice):**

```powershell
git push origin main
git push origin --tags
dvc status -c
```

**Part B – Bob's environment** (a second folder next to your project). If Bob is another person, share the Drive folder with his account (Editor) and add him as a test user; if Bob is you, nothing is needed.

```powershell
cd ..
git clone https://github.com/<your-username>/mlops-lab01-project.git mlops-lab01-project-bob
cd mlops-lab01-project-bob
Get-ChildItem data
```

Expected: only `sales.csv.dvc` and `.gitignore`, **no `sales.csv`**.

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

**Part C – Verify Bob's data:**

```powershell
Get-ChildItem data
(Get-Content data\sales.csv).Count
Get-FileHash data\sales.csv -Algorithm MD5
Get-Content data\sales.csv.dvc
dvc status
```

**Part D – Bob restores an old version from Drive:**

```powershell
git checkout data-v1
dvc pull
(Get-Content data\sales.csv).Count
git checkout main
dvc checkout
```

**Part E – Disaster recovery (back in Alice's project):** delete the workspace file **and** the cache.

```powershell
cd ..\mlops-lab01-project
Remove-Item -Recurse -Force data\sales.csv, .dvc\cache
dvc checkout
dvc status
dvc pull
(Get-Content data\sales.csv).Count
```
🐧 `rm -rf data/sales.csv .dvc/cache`

### Expected Results

- After clone: `data/` has only `.gitignore` and `sales.csv.dvc`. `dvc remote list` already shows `gdrive-remote gdrive://<FOLDER_ID>` (the URL travels with Git), and `dvc status` reports the data as deleted/missing.
- `dvc pull` triggers Google sign-in for this new environment, then reports the file as added/fetched.
- Bob's CSV has **18** lines and MD5 `CAD5C379C5C9ECDE8978FB0C1DAA07E6`, identical to Alice's V3; the `.dvc` file shows `md5: cad5c379c5c9ecde8978fb0c1daa07e6`.
- Part D: V1 has 11 lines (fetched from Drive); back on `main`, `dvc checkout` restores 18 lines with no download (V3 is already in Bob's cache).
- Part E: `dvc checkout` fails or warns (`Some of the cache files do not exist locally`) because the cache is gone; `dvc pull` downloads and restores everything: 18 lines.

### Why Does It Matter?

This is the daily team workflow: *clone → pull → work → commit → push*. It is also the safety net: GitHub + Google Drive together hold everything needed to rebuild the project on any machine.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `data/sales.csv` missing after clone | Expected | `dvc pull` |
| Authentication/credential prompt on `dvc pull` | `config.local` not set in the clone | Repeat the two `dvc remote modify --local` commands |
| `failed to pull data from the cloud` | Data never pushed | In the original project: `dvc push --all-tags` |
| `404` / file not found on Drive | Folder not shared with Bob | Share it (Editor) |
| Tag `data-v1` unknown in the clone | Tags not pushed | `git push origin --tags` |
| `Unsupported URL type gdrive://` | Plugin missing in Bob's venv | `pip install -r requirements.txt` in the activated venv |

---

## Task 8: Building a Reproducible Pipeline with dvc.yaml

### Objective

Describe a data-processing workflow as a DVC pipeline, run it with `dvc repro`, and observe that DVC re-executes **only what is outdated**.

### Concept Explanation

Tracking data is not enough; you must also be able to **recompute** derived data. A pipeline declares *stages*, each with a command, **dependencies** (inputs) and **outputs**. DVC hashes dependencies; if nothing changed, it skips the stage.

```mermaid
flowchart LR
    RAW["data/sales.csv<br/>DVC-tracked"] --> P["Stage prepare<br/>src/prepare.py"]
    P --> CL["data/processed/sales_clean.csv"]
    CL --> T["Stage transform<br/>src/transform.py"]
    T --> F["data/processed/sales_features.csv"]
    F --> S["Stage stats<br/>src/stats.py"]
    S --> M["metrics/stats.json"]
```

Boxes are stages, files are artifacts. If `sales.csv` changes, all three stages run; if only `stats.py` changes, only the last one runs.

| Concept | Meaning |
|---|---|
| `dvc.yaml` | Pipeline **definition** (stages, commands, deps, outs); tracked by Git |
| `dvc.lock` | Pipeline **state**: hashes of all deps/outs at the last run; generated by DVC; tracked by Git |
| `stages` | Named processing steps |
| `cmd` | Command to run |
| `deps` | Inputs; a changed hash invalidates the stage |
| `outs` | Outputs stored in the DVC cache (git-ignored) |
| `metrics` | Small JSON result file, kept in Git (`cache: false`) |
| Change detection | DVC compares current hashes with those in `dvc.lock` |
| Reproducibility | Same code + same data + same `dvc.lock` ⇒ same outputs |

### Step-by-Step Instructions

1. Create the three Python scripts in `src/`.
2. Declare the stages with `dvc stage add`.
3. Run `dvc repro`; inspect `dvc.lock` and the graph.
4. Rerun: nothing should execute.
5. Commit with Git.
6. Scenario 1: change the source data (V4).
7. Scenario 2: change only the last stage's code.
8. Publish.

### Commands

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

> The final `f.write("\n")` is needed: the Lab 1 hook `end-of-file-fixer` would otherwise modify `metrics/stats.json` at commit time and invalidate its hash in `dvc.lock`.

**8.4 Declare the stages** (each command on **one line**):

```powershell
dvc stage add -n prepare -d src/prepare.py -d data/sales.csv -o data/processed/sales_clean.csv python src/prepare.py data/sales.csv data/processed/sales_clean.csv

dvc stage add -n transform -d src/transform.py -d data/processed/sales_clean.csv -o data/processed/sales_features.csv python src/transform.py data/processed/sales_clean.csv data/processed/sales_features.csv

dvc stage add -n stats -d src/stats.py -d data/processed/sales_features.csv -M metrics/stats.json python src/stats.py data/processed/sales_features.csv metrics/stats.json

Get-Content dvc.yaml
```

`-n` stage name, `-d` dependency, `-o` cached output, `-M` metrics file **not** cached (kept in Git). The rest is the command.

**8.5 Run, inspect, rerun:**

```powershell
dvc repro
Get-Content dvc.lock
dvc dag
dvc metrics show

dvc repro
dvc status
```

**8.6 Commit the pipeline and tag the baseline:**

```powershell
git status --short
git add dvc.yaml dvc.lock src data metrics
git commit -m "Add reproducible DVC pipeline (prepare, transform, stats)"
git tag pipeline-base
```

**8.7 Scenario 1 – new data arrives (V4):**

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

**8.8 Scenario 2 – only the last stage changes.** In `src/stats.py`, add this line inside the `metrics` dictionary, after `"high_value_orders"`:

```python
        "median_order_value": round(float(df["total_amount"].median()), 2),
```

```powershell
dvc repro
git add src/stats.py dvc.lock metrics
git commit -m "Add median_order_value metric"
```

**8.9 Publish:**

```powershell
dvc push --all-tags
git push origin main
git push origin --tags
```

### Expected Results

`dvc.yaml`:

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

Section by section: `stages` is the root map; `prepare`, `transform`, `stats` are stage names; `cmd` is what DVC executes; `deps` are monitored inputs (a stage's output is the next stage's dependency, which is how DVC builds the graph); `outs` are cached results; `metrics` with `cache: false` keeps `stats.json` readable in Git.

First `dvc repro` (abridged):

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

`dvc dag` draws `prepare → transform → stats`. `dvc metrics show`:

```text
Path                 avg_order_value    high_value_orders    missing_values    n_columns    n_rows    total_revenue
metrics\stats.json   387.79             5                    0                 11           17        6592.5
```

`dvc.lock` records the command plus `md5` and `size` of every dependency and output (excerpt):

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

The second `dvc repro` prints `Stage 'prepare' didn't change, skipping` (same for the others) and `Data and pipelines are up to date.`

**Scenario 1:** `dvc status` lists the stages as changed; `dvc repro` reruns **all three** (raw data changed, outputs change in cascade). The new `sales.csv` MD5 is `6224a0dfc76411fd1bb803fc2ee3cd23` (1268 bytes). `dvc metrics diff pipeline-base`:

| Metric | `pipeline-base` (V3 data) | Workspace (V4 data) |
|---|---|---|
| n_rows | 17 | 19 |
| total_revenue | 6592.5 | 8372.1 |
| avg_order_value | 387.79 | 440.64 |
| high_value_orders | 5 | 6 |

**Scenario 2:** `prepare` and `transform` print `didn't change, skipping`; only `stats` runs and `metrics/stats.json` gains `median_order_value`.

### Why Does It Matter?

A pipeline replaces "run these scripts in the right order, I think" with a **machine-checkable recipe**. DVC re-executes only invalidated stages (hours saved on big data), and `dvc.lock` + a Git commit prove that results come from *this* code and *this* data.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `output … is already specified in another stage` | Stage declared twice | Edit `dvc.yaml` or use `dvc stage add -f …` |
| `failed to reproduce 'prepare'` | Python error / venv not active | Read the traceback; run the command manually; activate `venv` |
| `ModuleNotFoundError: pandas` | Not installed in the active venv | `pip install pandas` |
| `dvc repro` reruns everything each time | A dependency changes at each run | Keep stages deterministic; check `dvc status` |
| Hook rewrites `metrics/stats.json` at commit | Missing final newline | Keep `f.write("\n")`; rerun `dvc repro`, `git add`, commit |
| `dvc repro` after a clone: outputs missing | Outputs are in cache/remote, not Git | `dvc pull`, or `dvc repro` to rebuild |
| Git shows pipeline outputs as untracked | `.gitignore` entries not committed | `git add data` |

---

## Lab Review

### Skills acquired

- Explain why Git cannot manage large data and how pointers + hashes solve it.
- Initialize DVC; tell Git-tracked files from DVC-tracked content.
- Create, compare and tag dataset versions V1 → V4 and link each commit to an exact dataset state.
- Restore any version with `git checkout` + `dvc checkout`; know when `dvc pull` is needed.
- Configure a Google Drive remote securely (credentials in `config.local`).
- Share data with a teammate and recover from local data loss.
- Build, run and version a reproducible pipeline.

### Command summary

| Command | Tool | Purpose |
|---|---|---|
| `git add` / `git commit` | Git | Record code and pointer files |
| `git tag <name>` | Git | Name a dataset version |
| `git checkout <tag/commit>` | Git | Move code **and pointers** to a past state |
| `git push` / `git clone` | Git | Share / retrieve the repository (no data) |
| `dvc init` | DVC | Initialize DVC in a Git repository |
| `dvc add <file>` | DVC | Track a file; create the `.dvc` pointer |
| `dvc status` / `dvc status -c` | DVC | Workspace vs pointers / cache vs remote |
| `dvc diff <rev1> <rev2>` | DVC | Data files changed between two revisions |
| `dvc checkout` | DVC | Cache → workspace to match pointers (offline) |
| `dvc remote add -d <name> <url>` | DVC | Declare the default remote |
| `dvc remote modify --local …` | DVC | Set private options in `config.local` |
| `dvc push` / `dvc push --all-tags` | DVC | Upload data (current / all tagged versions) |
| `dvc pull` | DVC | Download from remote, then checkout |
| `dvc stage add -n … -d … -o … <cmd>` | DVC | Add a pipeline stage |
| `dvc repro` / `dvc dag` | DVC | Re-run outdated stages / show the graph |
| `dvc metrics show` / `diff` | DVC | Display / compare metrics |

### Quiz (10 questions)

**Q1.** What does a `.dvc` file stored in Git contain?
- A. The full dataset compressed
- B. A hash, size and path describing a data file
- C. The Google Drive credentials
- D. The Python environment

**Q2.** Why is Git alone unsuitable for large datasets?
- A. Git cannot store text files
- B. Git keeps every full version, so repositories become huge and slow, with hosting size limits
- C. Git cannot commit CSV files
- D. Git forbids binary files

**Q3.** What happens to the DVC hash when a single character in the CSV changes?
- A. It stays the same
- B. Only its last characters change
- C. It becomes completely different
- D. DVC deletes the dataset

**Q4.** After `git checkout data-v1`, the CSV still shows V3 content. What is missing?
- A. `dvc push`
- B. `dvc init`
- C. `git pull`
- D. `dvc checkout`

**Q5.** Which statement about `dvc checkout` is correct?
- A. It downloads data from Google Drive
- B. It aligns the workspace with the pointers using the local cache
- C. It creates a new Git branch
- D. It uploads the cache to the remote

**Q6.** After `git clone`, why is `data/sales.csv` missing?
- A. The clone failed
- B. Git deletes CSV files
- C. The CSV is git-ignored and stored in the DVC cache/remote, so `dvc pull` is required
- D. DVC is not installed on GitHub

**Q7.** Where should the Google OAuth client secret be stored?
- A. `README.md`
- B. `.dvc/config`, then committed
- C. `data/sales.csv.dvc`
- D. `.dvc/config.local` (set with `--local`)

**Q8.** A plain `dvc push` uploaded only V3. How do you also upload V1 and V2 (tagged)?
- A. `git push --force`
- B. `dvc push --all-tags`
- C. `dvc init -f`
- D. `dvc remove`

**Q9.** In `dvc.yaml`, what is the role of `deps`?
- A. They list Git branches
- B. They store passwords
- C. They list inputs whose changes invalidate the stage
- D. They define the Google Drive folder

**Q10.** `dvc repro` runs twice in a row with no changes. What happens the second time?
- A. All stages rerun
- B. DVC deletes the outputs
- C. DVC asks to re-authenticate
- D. Stages are skipped because hashes match `dvc.lock`

### Reflection questions

1. A colleague wants to commit a 300 MB CSV to Git "just this once". List three problems this creates and how `dvc add` avoids each.
2. Why is a line-based diff of a CSV (e.g., V2 → V3, with a new column) often unhelpful, and what does DVC compare instead?
3. Explain the difference between `dvc checkout` and `dvc pull`. When is `dvc checkout` not enough?
4. Why is the Drive folder ID safe to commit while `gdrive_client_secret` is not?
5. Which two artifacts must a teammate obtain to reproduce a model trained six months ago, and from where?
6. How do `dvc.yaml` and `dvc.lock` differ, and why commit both?

### Final exercise: create, push and restore a new version (V5)

1. Generate V5 by adding a column and removing one row from the current dataset:
   ```powershell
   python -c "import pandas as pd; df=pd.read_csv('data/sales.csv'); df['is_weekend']=pd.to_datetime(df['order_date']).dt.dayofweek>=5; df=df[df['order_id']!=1002]; df.to_csv('data/sales.csv', index=False, lineterminator='\n')"
   ```
2. Check `dvc status`, then track it: `dvc add data/sales.csv`.
3. Run `dvc repro` and note the new `n_rows` / `n_columns` in `dvc metrics show`.
4. Commit (`git add data/sales.csv.dvc dvc.lock metrics`, `git commit -m "Dataset V5"`) and tag `data-v5`.
5. Publish: `dvc push --all-tags`, `git push origin main`, `git push origin --tags`; confirm with `dvc status -c`.
6. Simulate loss: `Remove-Item -Recurse -Force data\sales.csv, .dvc\cache`.
7. Restore with `dvc pull`; verify the `is_weekend` column exists and order `1002` is absent.
8. Go back to V3: `git checkout data-v3` + `dvc pull`, count lines (18), then `git checkout main` + `dvc checkout`.
9. **Deliver:** `git log --oneline --decorate`, the content of `data/sales.csv.dvc`, and a screenshot of the Drive folder (hide your e-mail; never show credentials).

---

## Quiz Answer Key

| Q | Answer | Explanation |
|---|---|---|
| 1 | **B** | A `.dvc` file is a pointer: MD5 hash, size, path. |
| 2 | **B** | Git stores every full version, so history grows fast; hosts also limit file sizes. |
| 3 | **C** | MD5 fingerprints the whole content; any change gives an unrelated hash. |
| 4 | **D** | `git checkout` changes only the pointer; `dvc checkout` aligns the data file. |
| 5 | **B** | It uses the local cache and never contacts the remote. |
| 6 | **C** | Git clones only what it tracks; the CSV is DVC-managed, so `dvc pull` is needed. |
| 7 | **D** | `--local` writes to `.dvc/config.local`, which is git-ignored. |
| 8 | **B** | `dvc push --all-tags` pushes data referenced by all Git tags. |
| 9 | **C** | `deps` are monitored inputs; changed hashes versus `dvc.lock` rerun the stage. |
| 10 | **D** | DVC compares hashes with `dvc.lock` and skips unchanged stages. |

---

## Stop

You have successfully completed this lab. Before closing:

- [ ] `git status` is clean and `dvc status` reports no changes.
- [ ] `dvc status -c` reports cache and remote in sync.
- [ ] No secret is committed: `git ls-files | Select-String "config.local|secret|credentials"` prints nothing (🐧 `git ls-files | grep -Ei "config.local|secret|credentials"`).
- [ ] Close the project folder in VS Code: *File > Close Folder*.
