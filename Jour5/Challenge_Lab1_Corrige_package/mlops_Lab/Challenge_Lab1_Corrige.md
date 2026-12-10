# Challenge Lab 1 (Corrected) – Create an End-to-End MLOps Pipeline: From Preprocessing to GitHub Automation with the Iris Dataset

> **Course:** MLOps Fundamentals · **Level:** Beginner · **Estimated completion time:** 75 – 90 minutes
> **Platform:** Windows + VS Code + PowerShell (🐧 = Linux/macOS differences) · **GitHub account required**
> This version keeps the four tasks of the original Challenge Lab 1 and fixes its technical issues (see [Appendix: Corrections](#appendix-corrections-to-the-original-lab)).

---

## Table of Contents

- [Lab Overview](#lab-overview)
- [Task 1. Initializing the ML project in GitHub](#task-1-initializing-the-ml-project-in-github)
- [Task 2. Loading the Iris dataset and performing EDA](#task-2-loading-the-iris-dataset-and-performing-eda)
- [Task 3. Feature engineering and avoiding data leakage](#task-3-feature-engineering-and-avoiding-data-leakage)
- [Task 4. Building the ML pipeline and automating it with GitHub Actions](#task-4-building-the-ml-pipeline-and-automating-it-with-github-actions)

---

## Lab Overview

In this lab, you will:

- Set up an ML project with GitHub, a virtual environment, a `.gitignore` and pre-commit hooks.
- Explore the Iris dataset and engineer new features in a notebook.
- Build a scikit-learn **Pipeline** (scaling + model) that is free of data leakage.
- Turn the notebook logic into a tested script that saves a model, metrics and a report.
- Automate everything with **GitHub Actions**, with a quality gate and downloadable artifacts.

### Learning objectives

1. Initialize a clean ML repository (no virtual environment or cache files committed).
2. Perform exploratory data analysis (EDA) with pandas, matplotlib and seaborn.
3. Create engineered features and explain why scaling must happen **after** the train/test split.
4. Build and evaluate a scikit-learn `Pipeline` and save the trained model.
5. Write a GitHub Actions workflow with tests, a quality gate and artifacts, and check its result.

### Prerequisites

- Python 3.10 – 3.12, Git and VS Code (with the Python and Jupyter extensions).
- A GitHub account.
- Lab 1 completed (virtual environment and pre-commit hooks).

### Architecture

```mermaid
flowchart LR
    NB["Notebook<br/>EDA and features"] --> SC["ml_pipeline.py<br/>train, evaluate, save"]
    SC --> ART[("artifacts/<br/>model.pkl, metrics.json, report")]
    DEV["git push"] --> GH["GitHub repository"]
    GH --> CI["GitHub Actions<br/>install, test, run pipeline"]
    CI --> GATE{"accuracy >= 0.85 ?"}
    GATE -- "yes" --> OK["green run +<br/>uploaded artifacts"]
    GATE -- "no" --> KO["red run"]
```

### Final repository structure

```text
mlops_Lab/
├── .github/workflows/main.yml
├── tests/test_pipeline.py
├── .gitignore
├── .pre-commit-config.yaml
├── ml_pipeline.py
├── mlops_Lab.ipynb
├── requirements.txt
└── requirements-dev.txt
```

---

## Task 1. Initializing the ML project in GitHub

### Objective

Create the repository, a virtual environment, dependency files, a `.gitignore` and pre-commit hooks, then push a clean first commit.

### Concept Explanation

- A **virtual environment** isolates the project's packages. It must **never** be committed: it contains thousands of files and is rebuilt from `requirements.txt`.
- `.gitignore` tells Git which files to ignore. Create it **before** the first `git add .`.
- `requirements.txt` lists the packages the project (and the CI server) need. Do not generate it with `pip freeze` on Windows: it would include Windows-only packages (for example `pywin32`) that fail to install on the Linux CI runner. Write the minimal list by hand instead.
- **Pre-commit hooks** check files automatically before each commit.

### Step-by-Step Instructions

1. Go to <https://github.com/> and sign in.
2. Click **New**. Name the repository `mlops_Lab`. Description: *This repository demonstrates the setup of an ML project, including GitHub repository initialization, Python virtual environment creation, pre-commit hooks configuration, and automated ML pipeline with GitHub Actions.* Choose **Public**, tick **Add a README file**, then **Create repository**.
3. Open VS Code, then *Terminal → New Terminal*.
4. Clone the repository and open it.
5. Create and activate the virtual environment.
6. Create `.gitignore`, `requirements.txt`, `requirements-dev.txt` and `.pre-commit-config.yaml`.
7. Install the packages and the hooks.
8. Configure your Git identity, commit and push.

### Commands

```powershell
git clone https://github.com/<your-username>/mlops_Lab.git
cd mlops_Lab
code .

pip install virtualenv
virtualenv venv
.\venv\Scripts\activate
python --version
```

🐧 `source venv/bin/activate`.

Create `.gitignore`:

```text
venv/
.venv/
__pycache__/
.ipynb_checkpoints/
.pytest_cache/
artifacts/
```

Create `requirements.txt` (used by the CI server):

```text
pandas>=2.0
scikit-learn>=1.3
matplotlib>=3.7
seaborn>=0.13
joblib>=1.3
```

Create `requirements-dev.txt` (for your computer):

```text
-r requirements.txt
pytest
ipykernel
pre-commit
```

Create `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
```

Install and activate everything:

```powershell
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pre-commit install
pip list | Select-String "pandas|scikit-learn|matplotlib|seaborn|ipykernel|pytest"
```

🐧 `pip list | grep -Ei "pandas|scikit-learn|matplotlib|seaborn|ipykernel|pytest"`.

Commit and push:

```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
git add .
git status --short
git commit -m "Initial setup: virtual environment, dependencies, gitignore and pre-commit hooks"
git push origin main
```

### Expected Results

- The prompt starts with `(venv)` and `python --version` shows 3.10 – 3.12.
- `pip list` shows pandas, scikit-learn, matplotlib, seaborn, ipykernel and pytest.
- `pre-commit install` prints `pre-commit installed at .git\hooks\pre-commit`.
- `git status --short` lists only `.gitignore`, `.pre-commit-config.yaml`, `requirements.txt` and `requirements-dev.txt`; **no** `venv/` entry.
- If a hook fixes a file, the first `git commit` stops with `Failed`/`files were modified by this hook`. Run `git add .` and the same `git commit` again: it must now pass.
- The files appear on GitHub after `git push`.

### Why Does It Matter?

A repository that contains a virtual environment is slow, huge and non-portable. A minimal `requirements.txt` is what makes the project (and its CI) **reproducible** on any machine.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `Activate.ps1 cannot be loaded… scripts disabled` | PowerShell policy | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| `venv/` appears in `git status` | `.gitignore` created after `git add .` or misspelled | Fix `.gitignore`, then `git rm -r --cached venv` |
| `git push` rejected / authentication failed | No credentials | Sign in via the browser prompt or use a personal access token |
| `Please tell me who you are` | Missing Git identity | Run both `git config` commands above |
| `pre-commit: command not found` | venv not active | Activate `venv` |
| `Author identity unknown` | Same as above | Same as above |

---

## Task 2. Loading the Iris dataset and performing EDA

### Objective

Load the Iris data, check its structure and quality, and visualize distributions and relationships.

### Concept Explanation

**Exploratory data analysis (EDA)** comes before modeling: you check types, missing values, ranges and class balance, and you look for outliers and informative features. Iris has 150 flowers, 4 measurements (cm) and 3 balanced species (`setosa`, `versicolor`, `virginica`, 50 each).

### Step-by-Step Instructions

1. In VS Code, create `mlops_Lab.ipynb`. Click **Select Kernel** (top right) and choose the `venv` environment.
2. Add a code cell for each block below and run it (`Shift+Enter`).

### Commands

Cell 1, load the data:

```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

data = pd.read_csv("https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv")
print(data.head())
```

Cell 2, structure and quality:

```python
data.info()
print(data.describe())
print("Missing values in the dataset:\n", data.isnull().sum())
print(data["species"].value_counts())
```

Cell 3, distributions:

```python
data.hist(figsize=(8, 6))
plt.tight_layout()
plt.show()
```

Cell 4, pair plot:

```python
sns.pairplot(data, hue="species", markers=["o", "s", "D"])
plt.show()
```

Cell 5, box plot (outliers):

```python
sns.boxplot(x="species", y="sepal_length", data=data)
plt.title("Sepal Length Distribution by Species")
plt.show()
```

Cell 6, violin plot:

```python
sns.violinplot(x="species", y="petal_length", data=data)
plt.title("Petal Length Distribution by Species")
plt.show()
```

### Expected Results

- Cell 1 shows five rows starting with `5.1, 3.5, 1.4, 0.2, setosa`.
- Cell 2: `150 entries`, 5 columns, no null value (`Non-Null Count` = 150 everywhere), all missing-value counts are 0, and 50 flowers per species. `describe()` shows means near 5.84 (sepal length), 3.06 (sepal width), 3.76 (petal length) and 1.20 (petal width).
- Cell 3: four histograms. Cell 4: a 4 × 4 grid in which **setosa** is clearly separated from the other two species, especially on the petal features. Cell 5 and Cell 6: *setosa* has the smallest petals; *versicolor* and *virginica* overlap partially.

### Why Does It Matter?

EDA tells you whether the problem is feasible and which features matter. Here the petal measurements separate the classes best, so we can expect a high accuracy and we know where the model may confuse *versicolor* and *virginica*.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `URLError` / `HTTPError` when reading the CSV | No Internet or proxy | Use the fallback: `from sklearn.datasets import load_iris`, see `load_data()` in Task 4 |
| `ModuleNotFoundError: seaborn` in the notebook | Wrong kernel | Select the `venv` kernel; `pip install -r requirements-dev.txt` |
| Plots not displayed | Missing `plt.show()` or kernel issue | Restart the kernel and rerun all cells |
| `ipykernel` missing | Not installed | `pip install ipykernel` |

---

## Task 3. Feature engineering and avoiding data leakage

### Objective

Create new features from existing ones, and understand why scaling is **not** done on the whole dataset.

### Concept Explanation

- **Feature engineering** builds new variables from existing ones. Row-by-row calculations such as an area (`length × width`) use only the row itself, so they can be done **before** splitting the data.
- **Scaling** (`StandardScaler`) learns a mean and a standard deviation from the data. If you fit it on the **whole** dataset before `train_test_split`, information from the test set leaks into the training process (**data leakage**), and the measured accuracy is too optimistic. The correct method: split first, fit the scaler on the **training** data only, then apply it to the test data. The easiest way to guarantee this is to put the scaler **inside the scikit-learn Pipeline** (Task 4).
- Random forests do not need scaling, but the scaler is kept here to teach the correct pattern, which matters for other models (SVM, logistic regression, k-NN, neural networks).
- The label (`species`) does not need to be encoded: scikit-learn classifiers accept string labels.

### Step-by-Step Instructions

1. Add a notebook cell that creates the engineered features.
2. Check that the new columns exist and that nothing was scaled yet.

### Commands

```python
data["sepal_area"] = data["sepal_length"] * data["sepal_width"]
data["petal_area"] = data["petal_length"] * data["petal_width"]

print(data[["sepal_area", "petal_area"]].head())
print(data.describe().loc[["mean", "std"]])
```

> ❌ Do **not** run `scaler.fit_transform(data[...])` on the full dataset here. The scaling is done in the pipeline in Task 4.

### Expected Results

```text
   sepal_area  petal_area
0       17.85        0.28
1       14.70        0.28
2       15.04        0.26
3       14.26        0.30
4       18.00        0.28
```

The `mean` and `std` rows show values in the **original** units (for example a mean of about 5.84 for `sepal_length`), which proves that the data has not been scaled.

### Why Does It Matter?

Data leakage is one of the most common causes of models that look excellent in the lab and fail in production. Building the habit "split first, then fit any transformation on the training set only" protects every future project.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `KeyError: 'sepal_length'` | Column names differ | Print `data.columns` and use the exact names |
| Mean ≈ 0 and std ≈ 1 in `describe()` | Data scaled by mistake | Reload the data (rerun Cell 1) and redo the cell above |
| `SettingWithCopyWarning` | Modifying a slice | Work on `data` directly as above |

---

## Task 4. Building the ML pipeline and automating it with GitHub Actions

### Objective

Create a tested script that trains and evaluates a scikit-learn `Pipeline`, saves its outputs, enforces a quality gate, and runs automatically in GitHub Actions.

### Concept Explanation

- A scikit-learn **Pipeline** chains steps (here `StandardScaler` → `RandomForestClassifier`). It is fitted on the training data only and applied identically to new data, and it can be saved as a **single file**.
- **Artifacts** are the files the pipeline produces: the model (`model.pkl`), the metrics (`metrics.json`) and the report.
- A **quality gate** makes the script exit with an error when accuracy is below a threshold: the CI run turns **red**, so a poor model is never silently accepted.
- **GitHub Actions** runs a workflow on GitHub-hosted machines when an event occurs (`push`, `pull_request`). The workflow below checks out the code, installs the dependencies, runs the tests, runs the pipeline and uploads the artifacts.

```mermaid
sequenceDiagram
    participant D as Developer
    participant G as GitHub
    participant R as Actions runner
    D->>G: git push
    G->>R: start the workflow
    R->>R: checkout, setup Python 3.12, pip install
    R->>R: pytest
    R->>R: python ml_pipeline.py (quality gate)
    R-->>G: upload artifact iris-model
    G-->>D: green or red status
```

### Step-by-Step Instructions

1. Create `ml_pipeline.py`.
2. Create `tests/test_pipeline.py`.
3. Run the tests and the pipeline locally.
4. Create `.github/workflows/main.yml`.
5. Commit and push.
6. Check the run in the **Actions** tab and download the artifact.
7. (Challenge) Make the quality gate fail on purpose, then restore it.

### Commands

**4.1** Create `ml_pipeline.py` at the root of the project:

```python
"""End-to-end ML pipeline on the Iris dataset.

Steps: load data -> feature engineering -> split -> train (scaler + random forest)
       -> evaluate -> quality gate -> save model, metrics and report in artifacts/.

Usage: python ml_pipeline.py
"""
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_URL = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv"
ARTIFACTS_DIR = Path("artifacts")
MIN_ACCURACY = 0.85          # quality gate: the pipeline fails below this value
RANDOM_STATE = 42


def load_data() -> pd.DataFrame:
    """Load Iris from the seaborn-data CSV; fall back to scikit-learn if offline."""
    try:
        return pd.read_csv(DATA_URL)
    except Exception as exc:  # network error, proxy, GitHub outage...
        print(f"[load_data] URL unavailable ({exc.__class__.__name__}); using sklearn's copy")
        iris = load_iris(as_frame=True)
        df = iris.frame.drop(columns="target")
        df.columns = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
        df["species"] = iris.target_names[iris.target]
        return df


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Row-wise feature engineering: safe to apply BEFORE the train/test split."""
    df = df.copy()
    df["sepal_area"] = df["sepal_length"] * df["sepal_width"]
    df["petal_area"] = df["petal_length"] * df["petal_width"]
    return df


def build_pipeline() -> Pipeline:
    """Scaling lives INSIDE the pipeline: it is fitted on the training data only."""
    return Pipeline(steps=[
        ("scaler", StandardScaler()),
        ("classifier", RandomForestClassifier(n_estimators=100, random_state=RANDOM_STATE)),
    ])


def main() -> int:
    data = add_features(load_data())
    X = data.drop(columns="species")
    y = data["species"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred)
    print(f"Model accuracy: {accuracy:.3f}")
    print(report)

    ARTIFACTS_DIR.mkdir(exist_ok=True)
    joblib.dump(pipeline, ARTIFACTS_DIR / "model.pkl")
    (ARTIFACTS_DIR / "metrics.json").write_text(
        json.dumps({"accuracy": round(float(accuracy), 4), "n_train": len(X_train),
                    "n_test": len(X_test), "min_accuracy": MIN_ACCURACY}, indent=2) + "\n",
        encoding="utf-8",
    )
    (ARTIFACTS_DIR / "classification_report.txt").write_text(report, encoding="utf-8")

    if accuracy < MIN_ACCURACY:
        print(f"QUALITY GATE FAILED: accuracy {accuracy:.3f} < {MIN_ACCURACY}")
        return 1
    print("Quality gate passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**4.2** Create `tests/test_pipeline.py`:

```python
"""Fast tests that do not need Internet access.  Run: python -m pytest -q"""
import pandas as pd
from sklearn.datasets import load_iris

import ml_pipeline as mp


def make_df() -> pd.DataFrame:
    iris = load_iris(as_frame=True)
    df = iris.frame.drop(columns="target")
    df.columns = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
    df["species"] = iris.target_names[iris.target]
    return df


def test_add_features_creates_areas():
    df = mp.add_features(make_df())
    assert {"sepal_area", "petal_area"} <= set(df.columns)
    assert (df["petal_area"] == df["petal_length"] * df["petal_width"]).all()


def test_pipeline_has_scaler_before_classifier():
    names = [name for name, _ in mp.build_pipeline().steps]
    assert names == ["scaler", "classifier"]


def test_pipeline_reaches_quality_gate():
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split

    df = mp.add_features(make_df())
    X, y = df.drop(columns="species"), df["species"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    model = mp.build_pipeline().fit(X_tr, y_tr)
    assert accuracy_score(y_te, model.predict(X_te)) >= mp.MIN_ACCURACY
```

**4.3** Run locally (venv active):

```powershell
python -m pytest -q
python ml_pipeline.py
Get-ChildItem artifacts
Get-Content artifacts\metrics.json
```

🐧 `ls -l artifacts`, `cat artifacts/metrics.json`.

**4.4** Create `.github/workflows/main.yml` (create the folders first: `mkdir .github\workflows`, 🐧 `mkdir -p .github/workflows`):

```yaml
name: ML Pipeline Automation

on:
  push:
    branches: [main]
  pull_request:

jobs:
  train:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt pytest

      - name: Run tests
        run: python -m pytest -q

      - name: Run ML pipeline
        run: python ml_pipeline.py

      - name: Upload model and metrics
        uses: actions/upload-artifact@v4
        with:
          name: iris-model
          path: artifacts/
```

**4.5** Commit and push:

```powershell
git add .
git status --short
git commit -m "Add tested ML pipeline and GitHub Actions workflow"
git push origin main
```

**4.6** On GitHub: repository → **Actions** tab → latest run `ML Pipeline Automation` → open job `train` → expand each step → at the bottom of the run summary, download the `iris-model` artifact.

**4.7 (Challenge)** In `ml_pipeline.py`, set `MIN_ACCURACY = 0.99`, commit and push. Observe the red run. Restore `0.85`, commit and push again.

### Expected Results

- `pytest`: `3 passed`.
- `python ml_pipeline.py` prints `Model accuracy: 0.9xx`, a classification report with `precision`, `recall`, `f1-score` and `support` for the three species (`setosa` is perfect), and `Quality gate passed.` On the scikit-learn copy of Iris the accuracy is **0.933**; with the seaborn CSV it is close to this value. If the CSV cannot be downloaded, the script prints `[load_data] URL unavailable… using sklearn's copy` and continues.
- `artifacts/` contains `model.pkl` (about 160 Ko), `metrics.json` and `classification_report.txt`. `metrics.json` shows `"n_train": 120` and `"n_test": 30`.
- On GitHub the run shows a green check ✅ with the steps *Checkout code*, *Set up Python*, *Install dependencies*, *Run tests*, *Run ML pipeline*, *Upload model and metrics*, and an **Artifacts** section with `iris-model`.
- Challenge: with `MIN_ACCURACY = 0.99` the step *Run ML pipeline* fails with `QUALITY GATE FAILED` and the run is red ❌; no further code change is needed to fix it other than restoring the threshold.

### Why Does It Matter?

This is the core of MLOps: every change is **automatically** tested, trained and evaluated on a clean machine, a weak model is blocked by the gate, and the outputs are stored as versioned, downloadable artifacts. A single saved `Pipeline` guarantees that serving uses exactly the same preprocessing as training.

### Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: ml_pipeline` during pytest | Run with `pytest` instead of `python -m pytest`, or from another folder | Use `python -m pytest -q` at the project root |
| Workflow does not appear in **Actions** | File path or extension wrong | Must be exactly `.github/workflows/main.yml` on the pushed branch |
| `Error: Process completed with exit code 1` in *Run ML pipeline* | Quality gate failed or a Python error | Read the log of the step; check `MIN_ACCURACY` and the traceback |
| `No matching distribution found` in *Install dependencies* | Windows-only package in `requirements.txt` (typically from `pip freeze`) | Keep the minimal `requirements.txt` provided |
| `Resource not accessible by integration` on upload | Restricted workflow permissions | Repository *Settings → Actions → General → Workflow permissions* |
| `yaml: line…` / workflow invalid | Indentation error | YAML uses spaces only; compare with the file above |
| CI cannot download the CSV | GitHub raw outage | The script falls back to scikit-learn's copy; rerun the job |

---

## Lab Review

1. What is the purpose of the `requirements.txt` file?
   - A. To store project data
   - B. To list and manage project dependencies
   - C. To configure GitHub Actions workflows
   - D. To automate the ML pipeline

2. Why must a `StandardScaler` be fitted on the training set only?
   - A. To make training faster
   - B. To avoid leaking information from the test set into training
   - C. Because scikit-learn forbids scaling the test set
   - D. To reduce the number of features

3. What is the advantage of putting the scaler inside the scikit-learn `Pipeline`?
   - A. The scaler is fitted on the training data only and the same steps are applied to new data
   - B. The model becomes more accurate by definition
   - C. It removes the need for a train/test split
   - D. It encrypts the model

4. What does the quality gate in `ml_pipeline.py` do?
   - A. It deletes the model
   - B. It makes the script (and the CI run) fail when the accuracy is below the threshold
   - C. It changes the random seed
   - D. It uploads the dataset

5. Why is `venv/` listed in `.gitignore`?
   - A. Because Git cannot store folders
   - B. hide the virtual environment, which is heavy and non-portable
   - C. Because the environment is large, machine-specific and can be rebuilt from `requirements.txt`
   - D. Because GitHub Actions requires it

### Answer key

| Q | Answer | Explanation |
|---|---|---|
| 1 | **B** | `requirements.txt` lists the dependencies to install. |
| 2 | **B** | Fitting on all the data leaks test information (data leakage). |
| 3 | **A** | The pipeline fits the scaler on the training data and reuses it for prediction. |
| 4 | **B** | The script exits with an error below the threshold, turning the CI run red. |
| 5 | **C** | The environment is heavy and non-portable; it is rebuilt from the requirements file. |

---

## Stop

You have successfully completed this lab. Before closing:

- [ ] The last **Actions** run is green and the `iris-model` artifact is downloadable.
- [ ] `venv/` is not in the repository.
- [ ] Log out of your GitHub account if you used a shared computer.
