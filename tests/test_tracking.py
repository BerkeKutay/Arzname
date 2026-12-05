from pathlib import Path

import mlflow
import pytest

from arzname.evaluation.tracking import log_run

ROWS = [
    {"name": "ftr_a", "total": 40, "correct": 38, "wrong": 0, "missing": 2, "accuracy": 0.95,
     "seconds": 7.0, "tokens": "1000/2000"},
    {"name": "fund_a", "total": 10, "correct": 10, "wrong": 0, "missing": 0, "accuracy": 1.0,
     "seconds": 3.0, "tokens": "500/100"},
]  # fmt: skip


@pytest.fixture(autouse=True)
def _work_in_a_temp_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # MLflow writes artifacts to ./mlruns; keep the repo clean


@pytest.fixture
def uri(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'mlflow.db'}"


def test_a_run_is_logged_with_tag_params_and_metrics(uri: str, tmp_path: Path) -> None:
    artifact = tmp_path / "table.md"
    artifact.write_text("| table |", encoding="utf-8")
    run_id = log_run(
        tracking_uri=uri,
        tag="heldout",
        params={"model": "m", "prompts": "a.v1.md, b.v2.md"},
        rows=ROWS,
        advice_violations=0,
        artifacts=[artifact],
    )
    mlflow.set_tracking_uri(uri)
    run = mlflow.get_run(run_id)
    assert run.data.tags["set"] == "heldout"
    assert run.data.params["model"] == "m"
    assert run.data.metrics["accuracy_overall"] == pytest.approx(48 / 50)
    assert run.data.metrics["correct"] == 48
    assert run.data.metrics["wrong"] == 0
    assert run.data.metrics["acc_ftr_a"] == pytest.approx(0.95)
    assert run.data.metrics["advice_violations"] == 0
    assert run.data.metrics["tokens_in"] == 1500
    assert run.data.metrics["tokens_out"] == 2100
    assert run.data.metrics["seconds_total"] == pytest.approx(10.0)


def test_each_call_is_a_new_run(uri: str) -> None:
    kwargs = {"tracking_uri": uri, "tag": "dev", "params": {}, "rows": ROWS,
              "advice_violations": 0, "artifacts": []}  # fmt: skip
    assert log_run(**kwargs) != log_run(**kwargs)  # type: ignore[arg-type]
