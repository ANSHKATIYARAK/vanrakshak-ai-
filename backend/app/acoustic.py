"""
Logging-sound classifier service.

Loads the model trained by ml/train_esc50.py and classifies WAV audio
(from a node, the gateway, the laptop microphone, or a bundled demo clip).
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict, List

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ML_DIR = ROOT / "ml"
MODEL_PATH = ML_DIR / "models" / "logging_detector.joblib"
CARD_PATH = ML_DIR / "models" / "model_card.json"
DEMO_DIR = ML_DIR / "demo_clips"

sys.path.insert(0, str(ML_DIR))
from acoustic_features import SR, clip_score, features, read_wav, segments, to_16k  # noqa: E402


class ModelMissing(RuntimeError):
    pass


@lru_cache(maxsize=1)
def model():
    if not MODEL_PATH.exists():
        raise ModelMissing(
            f"{MODEL_PATH} not found. Train it with: "
            "python ml/train_esc50.py --esc50 <path to ESC-50-master>")
    return joblib.load(MODEL_PATH)


@lru_cache(maxsize=1)
def model_card() -> Dict:
    return json.loads(CARD_PATH.read_text()) if CARD_PATH.exists() else {}


def threshold() -> float:
    return float(model_card().get("threshold", 0.5))


def classify_samples(x: np.ndarray, sr: int) -> Dict:
    """Score 1 s segments with the model; clip score = mean of the top-3 segments
    (identical to how the model was evaluated in ml/train_esc50.py)."""
    x = to_16k(x, sr)
    rms = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    segs = segments(x)
    if not segs:
        return {"probability": 0.0, "is_logging": False, "label": "Silence", "rms": round(rms, 5),
                "duration_s": round(len(x) / SR, 2), "segments": 0, "threshold": threshold()}
    probs = model().predict_proba(np.stack([features(s) for s in segs]))[:, 1]
    p = clip_score(probs)
    is_logging = p >= threshold()
    return {
        "probability": round(p, 3),
        "is_logging": bool(is_logging),
        "label": "Logging tool (chainsaw / saw)" if is_logging else "No logging sound",
        "rms": round(rms, 5),
        "duration_s": round(len(x) / SR, 2),
        "segments": len(segs),
        "threshold": threshold(),
    }


def classify_wav(data: bytes) -> Dict:
    x, sr = read_wav(data)
    return classify_samples(x, sr)


def demo_clips() -> List[Dict]:
    p = DEMO_DIR / "clips.json"
    return json.loads(p.read_text())["clips"] if p.exists() else []


def demo_clip_path(name: str) -> Path:
    allowed = {c["file"] for c in demo_clips()}
    if name not in allowed:
        raise FileNotFoundError(name)
    return DEMO_DIR / name
