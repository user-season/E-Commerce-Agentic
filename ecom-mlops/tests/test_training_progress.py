from recommender.infrastructure.artifacts import ArtifactStore
from recommender.pipeline import train


def test_train_reports_stage_boundaries_and_result(dataset, tmp_path):
    events = []

    result = train(
        dataset,
        ArtifactStore(tmp_path),
        "progress-v1",
        progress=lambda stage, status, detail=None: events.append((stage, status, detail)),
    )

    assert [(stage, status) for stage, status, _ in events] == [
        ("evaluate", "running"),
        ("evaluate", "completed"),
        ("fit", "running"),
        ("fit", "completed"),
        ("save_artifact", "running"),
        ("save_artifact", "completed"),
    ]
    assert events[1][2]["evaluation"] == result["evaluation"]
    assert events[-1][2]["model_version"] == "progress-v1"


def test_train_reports_failed_stage_and_propagates_exception(dataset, tmp_path, monkeypatch):
    import recommender.pipeline as pipeline

    original = pipeline.evaluate

    def fail(*args, **kwargs):
        raise ValueError("evaluation failed")

    monkeypatch.setattr(pipeline, "evaluate", fail)
    events = []
    try:
        train(
            dataset,
            ArtifactStore(tmp_path),
            "progress-failed",
            progress=lambda stage, status, detail=None: events.append((stage, status, detail)),
        )
    except ValueError as exc:
        assert str(exc) == "evaluation failed"
    else:
        raise AssertionError("expected evaluation error")
    finally:
        monkeypatch.setattr(pipeline, "evaluate", original)
    assert events == [("evaluate", "running", None), ("evaluate", "failed", "evaluation failed")]
