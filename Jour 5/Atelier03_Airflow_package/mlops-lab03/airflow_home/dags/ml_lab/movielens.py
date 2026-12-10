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
