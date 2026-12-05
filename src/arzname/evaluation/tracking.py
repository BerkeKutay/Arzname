"""Write one evaluation run to MLflow (CLAUDE.md section 8: results go to MLflow).

MLflow runs locally here: a SQLite file for the numbers, `mlruns/` for the files. Nothing
leaves the machine and nothing costs money. The `set` tag separates the development set
(`dev`, prompts were tuned on it) from the held-out set (`heldout`).
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import mlflow

DEFAULT_URI = "sqlite:///data/mlflow.db"
EXPERIMENT = "arzname-eval"


def log_run(
    *,
    tracking_uri: str,
    tag: str,
    params: Mapping[str, str],
    rows: Sequence[Mapping[str, Any]],
    advice_violations: int,
    artifacts: Sequence[Path],
) -> str:
    """Log the rows of one run/eval and return the MLflow run id."""
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(EXPERIMENT)
    total = sum(int(r["total"]) for r in rows)
    correct = sum(int(r["correct"]) for r in rows)
    tokens = [str(r["tokens"]).split("/") for r in rows]
    with mlflow.start_run() as run:
        mlflow.set_tag("set", tag)
        mlflow.log_params(dict(params))
        mlflow.log_metrics(
            {
                "accuracy_overall": correct / total if total else 0.0,
                "correct": correct,
                "total": total,
                "wrong": sum(int(r["wrong"]) for r in rows),
                "missing": sum(int(r["missing"]) for r in rows),
                "advice_violations": advice_violations,
                "seconds_total": sum(float(r["seconds"]) for r in rows),
                "tokens_in": sum(int(t[0]) for t in tokens),
                "tokens_out": sum(int(t[1]) for t in tokens),
            }
        )
        mlflow.log_metrics({f"acc_{r['name']}": float(r["accuracy"]) for r in rows})
        for path in artifacts:
            mlflow.log_artifact(str(path))
        return run.info.run_id
