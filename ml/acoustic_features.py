"""
Audio feature extraction for the VanRakshak logging-sound detector.

Pure numpy (plus scipy for resampling) so the same code runs on the gateway,
the backend and in training. Audio is resampled to 16 kHz, the rate of the
I2S MEMS microphones used on the sensor nodes.

Features (per clip, computed over non-silent frames only):
  - 40-band log-mel energies: mean, std, 90th percentile        (120)
  - spectral centroid, bandwidth, flatness, rolloff, flux, ZCR:
    mean and std                                                (12)
  - temporal modulation: share of energy-envelope variance in
    2-20 Hz (engine/saw stroke rhythm)                          (1)
"""
from __future__ import annotations

import io
import wave
from typing import Tuple

import numpy as np
from scipy.signal import resample_poly

SR = 16000
N_FFT = 512          # 32 ms
HOP = 160            # 10 ms
N_MELS = 40
FMIN, FMAX = 50.0, 8000.0
SILENCE_DB = 40.0    # frames more than 40 dB below the loudest frame are ignored


def read_wav(data: bytes | str) -> Tuple[np.ndarray, int]:
    """Read a PCM WAV file (path or bytes) to mono float32 in [-1, 1]."""
    fh = wave.open(io.BytesIO(data) if isinstance(data, (bytes, bytearray)) else data, "rb")
    with fh:
        sr, ch, width, n = fh.getframerate(), fh.getnchannels(), fh.getsampwidth(), fh.getnframes()
        raw = fh.readframes(n)
    if width == 2:
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        x = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported sample width: {width} bytes")
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def to_16k(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return x.astype(np.float32)
    g = np.gcd(sr, SR)
    return resample_poly(x, SR // g, sr // g).astype(np.float32)


def _mel_filterbank() -> np.ndarray:
    def hz_to_mel(f):
        return 2595.0 * np.log10(1.0 + f / 700.0)

    def mel_to_hz(m):
        return 700.0 * (10 ** (m / 2595.0) - 1.0)

    mels = np.linspace(hz_to_mel(FMIN), hz_to_mel(FMAX), N_MELS + 2)
    bins = np.floor((N_FFT + 1) * mel_to_hz(mels) / SR).astype(int)
    fb = np.zeros((N_MELS, N_FFT // 2 + 1), dtype=np.float32)
    for i in range(N_MELS):
        l, c, r = bins[i], bins[i + 1], bins[i + 2]
        if c > l:
            fb[i, l:c] = (np.arange(l, c) - l) / (c - l)
        if r > c:
            fb[i, c:r] = (r - np.arange(c, r)) / (r - c)
    return fb


_FB = _mel_filterbank()
_WIN = np.hanning(N_FFT).astype(np.float32)
_FREQS = np.linspace(0, SR / 2, N_FFT // 2 + 1)
FEATURE_DIM = 3 * N_MELS + 12 + 1


def features(x: np.ndarray, sr: int = SR) -> np.ndarray:
    x = to_16k(np.asarray(x, dtype=np.float32), sr)
    if len(x) < N_FFT:
        x = np.pad(x, (0, N_FFT - len(x)))
    n_frames = 1 + (len(x) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n_frames)[:, None]
    frames = x[idx] * _WIN
    power = np.abs(np.fft.rfft(frames, axis=1)) ** 2 + 1e-12

    energy_db = 10 * np.log10(power.sum(axis=1))
    keep = energy_db > energy_db.max() - SILENCE_DB
    if keep.sum() < 3:
        keep[:] = True
    P = power[keep]
    fr = frames[keep]

    logmel = np.log(P @ _FB.T + 1e-10)
    spec = np.sqrt(P)
    s = spec / spec.sum(axis=1, keepdims=True)
    centroid = (s * _FREQS).sum(axis=1)
    bandwidth = np.sqrt((s * (_FREQS - centroid[:, None]) ** 2).sum(axis=1))
    flatness = np.exp(np.log(P).mean(axis=1)) / P.mean(axis=1)
    cum = np.cumsum(s, axis=1)
    rolloff = _FREQS[np.argmax(cum >= 0.85, axis=1)]
    flux = np.r_[0.0, np.sqrt((np.diff(s, axis=0) ** 2).sum(axis=1))]
    zcr = (np.abs(np.diff(np.sign(fr), axis=1)) > 0).mean(axis=1)

    env = energy_db - energy_db.mean()
    env_spec = np.abs(np.fft.rfft(env)) ** 2
    env_f = np.fft.rfftfreq(len(env), d=HOP / SR)
    band = (env_f >= 2) & (env_f <= 20)
    modulation = env_spec[band].sum() / (env_spec[1:].sum() + 1e-12)

    spectral = np.stack([centroid / 1000, bandwidth / 1000, flatness, rolloff / 1000, flux, zcr], axis=1)
    return np.concatenate([
        logmel.mean(0), logmel.std(0), np.percentile(logmel, 90, axis=0),
        spectral.mean(0), spectral.std(0), [modulation],
    ]).astype(np.float32)


def mix_at_snr(signal: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    """Add background noise to a signal at the given signal-to-noise ratio."""
    n = np.resize(noise, signal.shape)
    ps, pn = np.mean(signal ** 2) + 1e-12, np.mean(n ** 2) + 1e-12
    return signal + n * np.sqrt(ps / (pn * 10 ** (snr_db / 10)))


# ---------------------------------------------------------------------------
# Segment-level scoring: the model scores 1-second segments; a clip's score is
# the mean of its TOP_K most confident non-silent segments. Training,
# evaluation and the backend all use these same two functions.
# ---------------------------------------------------------------------------
SEG_S = 1.0
SEG_HOP_S = 0.5
TOP_K = 3
SEG_SILENCE_DB = 30.0
ABS_FLOOR_RMS = 1e-4


def segments(x: np.ndarray, sr: int = SR) -> list:
    """Split 16 kHz audio into 1 s segments (0.5 s hop), dropping near-silent ones."""
    x = to_16k(np.asarray(x, dtype=np.float32), sr)
    n, h = int(SEG_S * SR), int(SEG_HOP_S * SR)
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    segs = [x[s:s + n] for s in range(0, len(x) - n + 1, h)]
    rms = np.array([np.sqrt(np.mean(s ** 2)) for s in segs])
    if rms.max() < ABS_FLOOR_RMS:
        return []
    db = 20 * np.log10(rms + 1e-12)
    return [s for s, d, r in zip(segs, db, rms) if d > db.max() - SEG_SILENCE_DB and r > ABS_FLOOR_RMS]


def clip_score(segment_probs: np.ndarray) -> float:
    if len(segment_probs) == 0:
        return 0.0
    top = np.sort(np.asarray(segment_probs))[::-1][:TOP_K]
    return float(top.mean())
