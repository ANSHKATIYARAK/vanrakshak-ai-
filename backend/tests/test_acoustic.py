"""Tests for the trained logging-sound detector (run from backend/: python -m pytest tests)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_model_card_has_measured_metrics():
    card = client.get("/acoustic/model-card").json()
    m = card["metrics"]
    assert 0 < m["f1"] < 1 and 0 < m["recall_chainsaw"] <= 1
    assert card["deployed_model_training_folds"] == [1, 2, 3, 4]


def test_demo_clips_are_held_out_fold5():
    clips = client.get("/acoustic/demo-clips").json()
    assert clips and all(c["file"].startswith("5-") for c in clips)


def test_chainsaw_flagged_and_wind_not():
    clips = {c["category"]: c["file"] for c in client.get("/acoustic/demo-clips").json()}
    saw = client.post(f"/acoustic/demo-clips/{clips['chainsaw']}/classify").json()
    wind = client.post(f"/acoustic/demo-clips/{clips['wind']}/classify?raise_alert=false").json()
    assert saw["ground_truth"] == "chainsaw" and saw["probability"] > wind["probability"]
    assert wind["is_logging"] is False
