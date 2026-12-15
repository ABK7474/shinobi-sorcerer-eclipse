"""2D Dövüş Oyunu için arka plan thread'inde çalışan kamera + el mührü + üfleme köprüsü.

Oyun döngüsü sabit 60 FPS akarken, bu modül ayrı bir thread'de RTX 3060 GPU üzerinde
HandTracker ve eğitilmiş MLP modelini çalıştırır, tetiklenen jutsuları kuyruğa atar
ve oyun ekranının köşesi (PiP) için hazır küçük RGB kamera görüntüsü sunar.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import cv2
import joblib
import numpy as np

from live import SealRecognizerEngine
from shinobi.actions import ActionDispatcher, JutsuDefinition
from shinobi.config import DEFAULT_CAMERA_INDEX, MODEL_PATH
from shinobi.hand_tracker import HandTracker
from shinobi.katon import BreathDetector

GAME_JUTSUS: list[JutsuDefinition] = [
    JutsuDefinition(
        name="Katon: Goukakyuu no Jutsu",
        sequence=("snake", "ram", "monkey", "boar", "horse", "tiger"),
        description="Dev Ates Topu (6'li kombo + ufleme bonusu!)",
    ),
    JutsuDefinition(
        name="Kuchiyose no Jutsu",
        sequence=("boar", "dog", "bird", "monkey", "ram"),
        description="Gamabunta Cagirma - Sok dalgasi + Can/Cakra!",
    ),
    JutsuDefinition(
        name="Suiton: Suiryuudan no Jutsu",
        sequence=("ox", "dragon", "bird", "tiger"),
        description="Su Ejderhasi - Mermileri sondurur + sert itme!",
    ),
    JutsuDefinition(
        name="Chidori",
        sequence=("ox", "hare", "monkey"),
        description="Simsek Atilimi (3'lu kombo)",
    ),
    JutsuDefinition(
        name="Kawarimi no Jutsu",
        sequence=("ram", "boar", "tiger"),
        description="Yer Degistirme - 2.8 sn dokunulmazlik + Cakra!",
    ),
    JutsuDefinition(
        name="Katon: Housenka",
        sequence=("snake", "tiger"),
        description="Hizli Anka Atesi (2'li hizli kombo)",
    ),
    JutsuDefinition(
        name="Kage Bunshin no Jutsu",
        sequence=("kage_bunshin",),
        description="3 Golge Klonu Saldirisi + Kalkan",
    ),
    JutsuDefinition(
        name="Rasengan",
        sequence=("rasengan",),
        description="Donen Cakra Kuresi Saldirisi",
    ),
    JutsuDefinition(
        name="Shinra Tensei",
        sequence=("shinra_tensei",),
        description="Yuce Itme - Gelen tum mermileri geri yansitir!",
    ),
    JutsuDefinition(
        name="Kage Mane no Jutsu",
        sequence=("rat",),
        description="Golge Sabitleme - Boss 3.5 sn yere mihlanir!",
    ),
    JutsuDefinition(
        name="Hollow Purple",
        sequence=("hollow_purple",),
        description="Kyoshiki Murasaki - Dev mor delici bosluk kuresi!",
    ),
    JutsuDefinition(
        name="Black Flash",
        sequence=("black_flash",),
        description="Kokusen - Siyah-kizil uzay kirilmasi kritigi!",
    ),
    JutsuDefinition(
        name="Infinite Void",
        sequence=("infinite_void",),
        description="Domain Expansion: Boss 6 sn donar + %50 kritik!",
    ),
    JutsuDefinition(
        name="Malevolent Shrine",
        sequence=("malevolent_shrine",),
        description="Domain Expansion: Kesik yagmuru!",
    ),
]


@dataclass(frozen=True)
class JutsuEvent:
    name: str
    sps: float          # Saniyedeki mühür hızı (hız bonusu için)
    timestamp: float


@dataclass
class VisionSnapshot:
    pip_rgb: np.ndarray | None
    current_seal: str | None
    confidence: float
    combo: list[str]
    cam_fps: float
    camera_ok: bool
    breath_blowing: bool
    breath_power: float


class VisionBridge:
    """Kamera + el mührü + üfleme algılayıcısını oyundan bağımsız thread'de çalıştırır."""

    def __init__(
        self,
        model_path: Path = MODEL_PATH,
        camera_index: int = DEFAULT_CAMERA_INDEX,
        pip_size: tuple[int, int] = (224, 168),
    ) -> None:
        self.model_path = model_path
        self.camera_index = camera_index
        self.pip_size = pip_size

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._events: deque[JutsuEvent] = deque()
        self._snapshot = VisionSnapshot(
            pip_rgb=None,
            current_seal=None,
            confidence=0.0,
            combo=[],
            cam_fps=0.0,
            camera_ok=False,
            breath_blowing=False,
            breath_power=0.0,
        )

        self._combo_start_t: float | None = None
        self._last_combo_len: int = 0
        self._breath = BreathDetector()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="ShinobiVisionThread", daemon=True)
        self._thread.start()

    def set_breath_listening(self, enabled: bool) -> None:
        self._breath.set_listening(enabled)

    def poll_events(self) -> list[JutsuEvent]:
        with self._lock:
            out = list(self._events)
            self._events.clear()
            return out

    def get_snapshot(self) -> VisionSnapshot:
        blowing, power = self._breath.read()
        with self._lock:
            snap = self._snapshot
            return VisionSnapshot(
                pip_rgb=snap.pip_rgb,
                current_seal=snap.current_seal,
                confidence=snap.confidence,
                combo=list(snap.combo),
                cam_fps=snap.cam_fps,
                camera_ok=snap.camera_ok,
                breath_blowing=blowing,
                breath_power=power,
            )

    def _run(self) -> None:
        if not self.model_path.exists():
            print(f"[VisionBridge] Model bulunamadı: {self.model_path} (sadece klavye modu)")
            return

        bundle = joblib.load(self.model_path)
        dispatcher = ActionDispatcher(jutsus=GAME_JUTSUS)
        engine = SealRecognizerEngine(
            bundle=bundle,
            confidence_threshold=0.70,
            stable_frames=4,       # Oyun için hızlı tepki!
            smoothing_window=4,
            combo_timeout_sec=4.5,
            dispatcher=dispatcher,
        )

        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            print("[VisionBridge] Kamera açılamadı (klavye 1-7 ile oynanabilir).")
            return

        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        prev_t = time.monotonic()
        fps = 0.0

        with HandTracker() as tracker:
            while not self._stop_event.is_set():
                ok, raw = cap.read()
                if not ok:
                    time.sleep(0.02)
                    continue

                frame = cv2.flip(raw, 1)
                obs = tracker.process(frame)
                now = time.monotonic()
                dt = max(now - prev_t, 1e-6)
                fps = 0.85 * fps + 0.15 * (1.0 / dt)
                prev_t = now

                state = engine.update(obs.left_lm, obs.right_lm, now=now)
                combo = state["combo"]

                # SPS (Saniyedeki Mühür) ölçümü
                if len(combo) == 1 and self._last_combo_len == 0:
                    self._combo_start_t = now
                elif len(combo) == 0 and state["jutsu"] is None:
                    self._combo_start_t = None

                if state["jutsu"] is not None:
                    jutsu_name = state["jutsu"]
                    seq_len = next((len(j.sequence) for j in GAME_JUTSUS if j.name == jutsu_name), 1)
                    if self._combo_start_t is not None and seq_len > 1:
                        dur = max(now - self._combo_start_t, 0.25)
                        sps = float(seq_len / dur)
                    else:
                        sps = 1.5
                    self._combo_start_t = None
                    with self._lock:
                        self._events.append(JutsuEvent(name=jutsu_name, sps=sps, timestamp=now))

                self._last_combo_len = len(combo)

                # PiP penceresi için el iskeletli küçük RGB kare
                tracker.draw(frame, obs)
                pip_bgr = cv2.resize(frame, self.pip_size, interpolation=cv2.INTER_LINEAR)
                pip_rgb = cv2.cvtColor(pip_bgr, cv2.COLOR_BGR2RGB)

                with self._lock:
                    self._snapshot = VisionSnapshot(
                        pip_rgb=pip_rgb,
                        current_seal=state["seal"],
                        confidence=float(state["confidence"]),
                        combo=list(combo),
                        cam_fps=fps,
                        camera_ok=True,
                        breath_blowing=False,
                        breath_power=0.0,
                    )

        cap.release()

    def close(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
            self._thread = None
        self._breath.close()
