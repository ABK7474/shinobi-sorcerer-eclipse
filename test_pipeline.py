"""Tüm boru hattını (HandTracker, özellik çıkarımı, eğitim, canlı motor) doğrulayan duman testi."""

from __future__ import annotations

import tempfile
from pathlib import Path

import cv2
import joblib
import numpy as np

from live import SealRecognizerEngine
from shinobi.features import FEATURE_DIM, extract_features, pack_raw_sample, unpack_raw_sample
from shinobi.hand_tracker import HandTracker
from train import train_and_save


def _make_synthetic_hand(rng: np.random.Generator, offset_x: float, curl: float) -> np.ndarray:
    """Basit bir 21 eklemli sentetik el geometrisi üretir."""
    lm = np.zeros((21, 3), dtype=np.float32)
    lm[0] = [offset_x, 0.7, 0.0]
    finger_xs = [-0.08, -0.04, 0.0, 0.04, 0.08]
    for f_idx, fx in enumerate(finger_xs):
        base = 1 + f_idx * 4
        for j in range(4):
            y_step = (j + 1) * (0.06 * (1.0 - 0.65 * curl))
            z_step = -0.02 * curl * j
            lm[base + j] = [offset_x + fx * (1.0 + 0.1 * j), 0.7 - y_step, z_step]
    lm += rng.normal(0.0, 0.004, size=lm.shape).astype(np.float32)
    return lm


def test_end_to_end() -> None:
    rng = np.random.default_rng(123)

    # 1) Özellik boyutu ve paketleme kontrolü
    l0 = _make_synthetic_hand(rng, 0.4, 0.1)
    r0 = _make_synthetic_hand(rng, 0.6, 0.1)
    feat = extract_features(l0, r0)
    assert feat.shape == (FEATURE_DIM,), f"Beklenen {FEATURE_DIM}, gelen {feat.shape}"
    packed = pack_raw_sample(l0, r0)
    ul, ur = unpack_raw_sample(packed)
    assert ul is not None and ur is not None
    assert np.allclose(l0, ul) and np.allclose(r0, ur)

    # 2) Sentetik 4 sınıflı veriyle train_and_save + SealRecognizerEngine testi
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        samples_dir = tmp_dir / "samples"
        samples_dir.mkdir()
        model_path = tmp_dir / "test_model.joblib"

        specs = {
            "idle": (0.30, 0.70, 0.05, 0.05),
            "snake": (0.48, 0.52, 0.80, 0.80),
            "ram": (0.46, 0.54, 0.20, 0.75),
            "tiger": (0.49, 0.51, 0.10, 0.10),
        }
        for seal_id, (lx, rx, lc, rc) in specs.items():
            rows = [
                pack_raw_sample(
                    _make_synthetic_hand(rng, lx, lc),
                    _make_synthetic_hand(rng, rx, rc),
                )
                for _ in range(40)
            ]
            np.save(samples_dir / f"{seal_id}.npy", np.vstack(rows))

        bundle = train_and_save(
            samples_dir=samples_dir,
            model_path=model_path,
            aug_factor=2,
            model_choice="auto",
            test_size=0.25,
            seed=42,
        )
        assert model_path.exists()
        assert bundle["test_accuracy"] >= 0.90, f"Düşük doğruluk: {bundle['test_accuracy']}"

        loaded = joblib.load(model_path)
        engine = SealRecognizerEngine(loaded, confidence_threshold=0.6, stable_frames=3, smoothing_window=2)

        # snake -> ram -> tiger kombosunun Katon'u tetiklediğini doğrula
        triggered = None
        t = 1.0
        for seal_id in ("snake", "ram", "tiger"):
            lx, rx, lc, rc = specs[seal_id]
            for _ in range(5):
                t += 0.05
                out = engine.update(
                    _make_synthetic_hand(rng, lx, lc),
                    _make_synthetic_hand(rng, rx, rc),
                    now=t,
                )
                if out["jutsu"]:
                    triggered = out["jutsu"]
        assert triggered == "Katon: Goukakyuu no Jutsu", f"Kombo tetiklenmedi: {triggered}"

    # 3) Gerçek MediaPipe HandTracker + webcam kare testi
    cap = cv2.VideoCapture(0)
    ok, frame = cap.read()
    cap.release()
    assert ok and frame is not None, "Web kamerasından kare okunamadı!"
    with HandTracker() as tracker:
        obs = tracker.process(cv2.flip(frame, 1))
        tracker.draw(frame, obs)
        f_live = extract_features(obs.left_lm, obs.right_lm)
        assert f_live.shape == (FEATURE_DIM,)

    print("\n✅ TÜM TESTLER BAŞARILI (Özellikler, Eğitim, Kombo Motoru ve Canlı MediaPipe Kamera)!")


if __name__ == "__main__":
    test_end_to_end()
