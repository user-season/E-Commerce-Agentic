import pytest


@pytest.fixture(autouse=True)
def isolate_recommendation_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("API_KEY", "x" * 32)
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    monkeypatch.chdir(tmp_path)
