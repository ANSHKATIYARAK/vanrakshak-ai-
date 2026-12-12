"""
Train and evaluate the VanRakshak logging-sound detector on ESC-50.

    python ml/train_esc50.py --esc50 path/to/ESC-50-master

ESC-50 (Piczak, 2015): 2,000 labelled 5-second clips, 50 classes, 40 clips
each, split by the authors into 5 folds so that clips cut from the same
recording never fall in different folds.

Task: "logging tool" (chainsaw, hand_saw) vs EVERY other class (48 classes:
rain, wind, birds, insects, thunderstorm, engines, helicopters, people,
animals...). Using all other classes as negatives is stricter than a
forest-only background set.

Method: each clip is cut into 1-second segments (0.5 s hop, silent segments
dropped). The model scores segments; a clip's score is the mean of its 3 most
confident segments (acoustic_features.clip_score). The alert threshold is
chosen on training folds only (inner cross-validation), never on test data.

Evaluation: official 5-fold cross-validation. Reported:
  - precision, recall, F1 at the chosen threshold; PR-AUC
  - false alarms per background class
  - recall when chainsaw/saw clips are mixed with rain/wind/insect/bird
    background at 10 dB and 0 dB SNR (forest conditions)

The deployed model is trained on folds 1-4 only. Fold 5 is kept out so that
the demo clips bundled with the app (ml/demo_clips, all from fold 5) are
recordings the deployed model has never heard.
"""
from __future__ import annotations

import argparse
import csv
import json
import platform
import shutil
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acoustic_features import (  # noqa: E402
    SEG_HOP_S, SEG_S, SR, TOP_K, clip_score, features, mix_at_snr, read_wav, segments, to_16k)

POSITIVE = {"chainsaw", "hand_saw"}
FOREST_NOISE = ("rain", "wind", "insects", "crickets", "chirping_birds")
SEED = 42
DEMO_FOLD = 5
DEMO_CLASSES = ("chainsaw", "hand_saw", "rain", "wind", "chirping_birds", "insects",
                "engine", "helicopter", "thunderstorm", "crackling_fire")
HERE = Path(__file__).resolve().parent
OUT = HERE / "models"
DEMO_DIR = HERE / "demo_clips"
CACHE = HERE / ".segment_cache.npz"


def make_model():
    return HistGradientBoostingClassifier(
        max_iter=400, learning_rate=0.05, max_leaf_nodes=31, l2_regularization=1.0,
        class_weight="balanced", random_state=SEED)


def clip_probs(model, seg_X, seg_clip, clip_ids):
    p = model.predict_proba(seg_X)[:, 1]
    out = np.zeros(len(clip_ids))
    for j, c in enumerate(clip_ids):
        out[j] = clip_score(p[seg_clip == c])
    return out


def best_threshold(y, p):
    cands = np.unique(np.round(p, 3))
    f1s = [f1_score(y, p >= t, zero_division=0) for t in cands]
    return float(cands[int(np.argmax(f1s))])


def fit_and_threshold(train_clips, segX, segY, segC, y, folds):
    """Fit on train_clips; choose the threshold by inner CV over their folds."""
    inner_p = np.zeros(len(y))
    for k in np.unique(folds[train_clips]):
        inner_tr = train_clips & (folds != k)
        inner_te = train_clips & (folds == k)
        m = make_model().fit(segX[np.isin(segC, np.where(inner_tr)[0])], segY[np.isin(segC, np.where(inner_tr)[0])])
        te_ids = np.where(inner_te)[0]
        inner_p[te_ids] = clip_probs(m, segX[np.isin(segC, te_ids)], segC[np.isin(segC, te_ids)], te_ids)
    thr = best_threshold(y[train_clips], inner_p[train_clips])
    ids = np.where(train_clips)[0]
    model = make_model().fit(segX[np.isin(segC, ids)], segY[np.isin(segC, ids)])
    return model, thr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esc50", required=True, type=Path)
    args = ap.parse_args()

    meta = list(csv.DictReader(open(args.esc50 / "meta" / "esc50.csv")))
    y = np.array([m["category"] in POSITIVE for m in meta], dtype=int)
    folds = np.array([int(m["fold"]) for m in meta])
    cats = np.array([m["category"] for m in meta])
    names = np.array([m["filename"] for m in meta])
    print(f"{len(meta)} clips; loading audio...")
    audio = [to_16k(*read_wav(str(args.esc50 / "audio" / n))) for n in names]

    if CACHE.exists() and np.array_equal(np.load(CACHE)["names"], names):
        d = np.load(CACHE)
        segX, segC = d["X"], d["C"]
        print(f"{len(segX)} segment features loaded from cache")
    else:
        segX, segC = [], []
        for i, x in enumerate(audio):
            for s in segments(x):
                segX.append(features(s))
                segC.append(i)
            if (i + 1) % 250 == 0:
                print(f"  {i + 1}/{len(meta)} clips, {len(segX)} segments", flush=True)
        segX, segC = np.stack(segX), np.array(segC)
        np.savez_compressed(CACHE, X=segX, C=segC, names=names)
    segY = y[segC]

    proba = np.zeros(len(y))
    pred = np.zeros(len(y), dtype=bool)
    thresholds = []
    noisy = {10: [], 0: []}
    rng = np.random.default_rng(SEED)
    for k in range(1, 6):
        tr, te = folds != k, folds == k
        model, thr = fit_and_threshold(tr, segX, segY, segC, y, folds)
        thresholds.append(thr)
        te_ids = np.where(te)[0]
        proba[te_ids] = clip_probs(model, segX[np.isin(segC, te_ids)], segC[np.isin(segC, te_ids)], te_ids)
        pred[te_ids] = proba[te_ids] >= thr
        noise_ids = [i for i in te_ids if cats[i] in FOREST_NOISE]
        for i in np.where(te & (y == 1))[0]:
            for snr in noisy:
                xm = mix_at_snr(audio[i], audio[rng.choice(noise_ids)], snr)
                segs = segments(xm)
                p = model.predict_proba(np.stack([features(s) for s in segs]))[:, 1] if segs else []
                noisy[snr].append(clip_score(p) >= thr)
        print(f"fold {k}: threshold {thr:.3f}, F1 {f1_score(y[te], pred[te]):.3f}", flush=True)

    fp_by_class = defaultdict(int)
    for c, p, t in zip(cats, pred, y):
        if p and not t:
            fp_by_class[c] += 1
    metrics = {
        "precision": round(float(precision_score(y, pred)), 3),
        "recall": round(float(recall_score(y, pred)), 3),
        "f1": round(float(f1_score(y, pred)), 3),
        "f1_per_fold": [round(float(f1_score(y[folds == k], pred[folds == k])), 3) for k in range(1, 6)],
        "pr_auc": round(float(average_precision_score(y, proba)), 3),
        "false_positive_rate": round(float((pred & (y == 0)).sum() / (y == 0).sum()), 4),
        "n_positive": int(y.sum()), "n_negative": int((y == 0).sum()),
        "recall_chainsaw": round(float(pred[cats == "chainsaw"].mean()), 3),
        "recall_hand_saw": round(float(pred[cats == "hand_saw"].mean()), 3),
        "false_positives_by_class": dict(sorted(fp_by_class.items(), key=lambda t: -t[1])),
        "recall_with_forest_noise": {f"{snr}dB": round(float(np.mean(v)), 3) for snr, v in noisy.items()},
        "thresholds_per_fold": [round(t, 3) for t in thresholds],
    }
    print(json.dumps(metrics, indent=2))

    # Deployed model: folds 1-4 only; threshold from inner CV on those folds.
    OUT.mkdir(exist_ok=True)
    deploy_model, deploy_thr = fit_and_threshold(folds != DEMO_FOLD, segX, segY, segC, y, folds)
    joblib.dump(deploy_model, OUT / "logging_detector.joblib", compress=3)

    if DEMO_DIR.exists():
        shutil.rmtree(DEMO_DIR)
    DEMO_DIR.mkdir()
    clips = []
    for c in DEMO_CLASSES:
        for m in [m for m in meta if m["category"] == c and int(m["fold"]) == DEMO_FOLD][:2]:
            shutil.copy(args.esc50 / "audio" / m["filename"], DEMO_DIR / m["filename"])
            clips.append({"file": m["filename"], "category": c,
                          "is_logging": c in POSITIVE, "freesound_id": m["src_file"]})
    (DEMO_DIR / "clips.json").write_text(json.dumps({
        "source": "ESC-50 fold 5 (not used to train the deployed model)",
        "license": "CC BY-NC 3.0; original recordings from freesound.org, see ESC-50 meta/esc50.csv",
        "clips": clips}, indent=2))

    card = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "task": "Detect logging tools (chainsaw, hand saw) in audio",
        "dataset": {
            "name": "ESC-50: Dataset for Environmental Sound Classification (Piczak, 2015)",
            "url": "https://github.com/karolpiczak/ESC-50",
            "license": "CC BY-NC 3.0",
            "clips": len(meta), "classes": 50,
            "positives": sorted(POSITIVE),
            "negatives": "all 48 other classes",
        },
        "evaluation": "official 5-fold cross-validation; threshold chosen by inner CV on training folds",
        "model": "HistGradientBoostingClassifier on 1 s segments; clip score = mean of top-3 segments",
        "features": "40-band log-mel statistics + 6 spectral descriptors + stroke-rhythm modulation (133 values), 16 kHz",
        "segment": {"length_s": SEG_S, "hop_s": SEG_HOP_S, "top_k": TOP_K},
        "threshold": round(deploy_thr, 3),
        "deployed_model_training_folds": [k for k in range(1, 6) if k != DEMO_FOLD],
        "metrics": metrics,
        "forest_noise_classes": FOREST_NOISE,
        "environment": {"python": platform.python_version(), "sklearn": sklearn.__version__, "sample_rate": SR},
    }
    (OUT / "model_card.json").write_text(json.dumps(card, indent=2))
    print(f"deployed threshold {deploy_thr:.3f}; saved to {OUT}")


if __name__ == "__main__":
    main()
