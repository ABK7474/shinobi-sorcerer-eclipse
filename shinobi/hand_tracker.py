"""MediaPipe Tasks API (HandLandmarker) tabanlı 2 elli takip ve çizim modülü."""

from __future__ import annotations

import locale
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from shinobi.config import HAND_LANDMARKER_MODEL_PATH, HAND_LANDMARKER_URL
from shinobi.gpu import configure_runtime_env

# MediaPipe 21 el eklemi arasındaki iskelet bağlantıları
HAND_CONNECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),          # Başparmak
    (0, 5), (5, 6), (6, 7), (7, 8),          # İşaret
    (5, 9), (9, 10), (10, 11), (11, 12),     # Orta
    (9, 13), (13, 14), (14, 15), (15, 16),   # Yüzük
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # Serçe + avuç
)


@dataclass
class HandObservation:
    left_lm: np.ndarray | None   # shape (21, 3) float32
    right_lm: np.ndarray | None  # shape (21, 3) float32

    @property
    def num_hands(self) -> int:
        return int(self.left_lm is not None) + int(self.right_lm is not None)


def ensure_landmarker_model(model_path: Path = HAND_LANDMARKER_MODEL_PATH) -> Path:
    """hand_landmarker.task dosyası yoksa otomatik indirir."""
    if model_path.exists() and model_path.stat().st_size > 1_000_000:
        return model_path
    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"MediaPipe el takip modeli indiriliyor -> {model_path} ...")
    urllib.request.urlretrieve(HAND_LANDMARKER_URL, str(model_path))
    print("İndirme tamamlandı.")
    return model_path


class HandTracker:
    """Kameradan gelen karelerde 2 ele kadar landmark tespit eder."""

    def __init__(
        self,
        model_path: Path = HAND_LANDMARKER_MODEL_PATH,
        min_detection_confidence: float = 0.5,
        min_presence_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        prefer_gpu: bool = True,
    ) -> None:
        has_gpu_icd = configure_runtime_env(prefer_gpu=prefer_gpu)
        resolved = ensure_landmarker_model(model_path)
        model_bytes = resolved.read_bytes()

        self.backend = "CPU"
        self._landmarker = None

        if prefer_gpu and has_gpu_icd:
            try:
                gpu_opts = mp_vision.HandLandmarkerOptions(
                    base_options=mp_python.BaseOptions(
                        model_asset_buffer=model_bytes,
                        delegate=mp_python.BaseOptions.Delegate.GPU,
                    ),
                    running_mode=mp_vision.RunningMode.VIDEO,
                    num_hands=2,
                    min_hand_detection_confidence=min_detection_confidence,
                    min_hand_presence_confidence=min_presence_confidence,
                    min_tracking_confidence=min_tracking_confidence,
                )
                self._landmarker = mp_vision.HandLandmarker.create_from_options(gpu_opts)
                self.backend = "GPU"
            except Exception:
                self._landmarker = None

        if self._landmarker is None:
            cpu_opts = mp_vision.HandLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_buffer=model_bytes),
                running_mode=mp_vision.RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=min_detection_confidence,
                min_hand_presence_confidence=min_presence_confidence,
                min_tracking_confidence=min_tracking_confidence,
            )
            self._landmarker = mp_vision.HandLandmarker.create_from_options(cpu_opts)
            self.backend = "CPU"

        print(f"[HandTracker] Çalışma modu: {self.backend}")
        self._last_ts_ms = 0

    def process(self, bgr_frame: np.ndarray) -> HandObservation:
        """BGR OpenCV karesini işleyip sol/sağ el landmarklarını döner."""
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        now_ms = int(time.monotonic() * 1000)
        ts_ms = max(now_ms, self._last_ts_ms + 1)
        self._last_ts_ms = ts_ms

        result = self._landmarker.detect_for_video(mp_image, ts_ms)
        if not result.hand_landmarks:
            return HandObservation(None, None)

        detected: list[tuple[str, np.ndarray]] = []
        for idx, hand_lms in enumerate(result.hand_landmarks):
            arr = np.array([[lm.x, lm.y, lm.z] for lm in hand_lms], dtype=np.float32)
            label = "Right"
            if result.handedness and idx < len(result.handedness) and result.handedness[idx]:
                label = result.handedness[idx][0].category_name
            detected.append((label, arr))

        left_lm: np.ndarray | None = None
        right_lm: np.ndarray | None = None

        if len(detected) == 1:
            label, arr = detected[0]
            if label.lower() == "left":
                left_lm = arr
            else:
                right_lm = arr
        else:
            # İki el tespit edildiyse önce etiketlere bak, çakışırsa bilek x koordinatına göre ayır
            labels = [d[0].lower() for d in detected[:2]]
            if labels[0] != labels[1]:
                for lbl, arr in detected[:2]:
                    if lbl.lower() == "left":
                        left_lm = arr
                    else:
                        right_lm = arr
            else:
                ordered = sorted(detected[:2], key=lambda item: float(item[1][0, 0]))
                left_lm = ordered[0][1]
                right_lm = ordered[1][1]

        return HandObservation(left_lm=left_lm, right_lm=right_lm)

    def draw(self, bgr_frame: np.ndarray, obs: HandObservation) -> None:
        """Sol (camgöbeği) ve sağ (turuncu) el iskeletlerini kare üzerine çizer."""
        h, w = bgr_frame.shape[:2]
        for lm, color, tag in (
            (obs.left_lm, (255, 200, 40), "L"),
            (obs.right_lm, (40, 165, 255), "R"),
        ):
            if lm is None:
                continue
            pts = [(int(lm[i, 0] * w), int(lm[i, 1] * h)) for i in range(21)]
            for a, b in HAND_CONNECTIONS:
                cv2.line(bgr_frame, pts[a], pts[b], color, 2, cv2.LINE_AA)
            for idx, pt in enumerate(pts):
                radius = 5 if idx in (4, 8, 12, 16, 20) else 3
                cv2.circle(bgr_frame, pt, radius, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(bgr_frame, pt, radius, color, 1, cv2.LINE_AA)
            wx, wy = pts[0]
            cv2.putText(
                bgr_frame,
                tag,
                (wx - 8, wy + 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                color,
                2,
                cv2.LINE_AA,
            )

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *args) -> None:
        self.close()
