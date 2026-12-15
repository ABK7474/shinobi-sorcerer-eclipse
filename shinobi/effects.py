"""Canlı görsel ve ses efektleri: Kage Bunshin no Jutsu (2 canlı klon + duman + puf sesi)."""

from __future__ import annotations

import locale
import threading
import time
import urllib.request
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from shinobi.anime_vfx import (
    AdditiveSprite,
    VideoOverlayPlayer,
    find_custom_vfx_video,
    find_vfx_image,
    load_custom_audio,
)
from shinobi.config import (
    FACE_DETECTOR_MODEL_PATH,
    FACE_DETECTOR_URL,
    SELFIE_SEGMENTER_MODEL_PATH,
    SELFIE_SEGMENTER_URL,
)
from shinobi.gpu import configure_runtime_env

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - ses cihazı olmayan ortamlar
    sd = None


def ensure_segmenter_model(model_path: Path = SELFIE_SEGMENTER_MODEL_PATH) -> Path:
    """selfie_segmenter.tflite dosyası yoksa otomatik indirir."""
    if model_path.exists() and model_path.stat().st_size > 100_000:
        return model_path
    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Kişi segmentasyon modeli indiriliyor -> {model_path} ...")
    urllib.request.urlretrieve(SELFIE_SEGMENTER_URL, str(model_path))
    print("İndirme tamamlandı.")
    return model_path


def _synthesize_poof_sound(sample_rate: int = 22050, duration: float = 0.42) -> np.ndarray:
    """Anime tarzı 'BOMP-PSSH!' duman patlaması sesi üretir (harici ses dosyası gerekmez)."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)

    # 1) Derin vurucu bas darbesi (130 Hz -> 42 Hz)
    freq = 42.0 + 90.0 * np.exp(-t * 18.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
    thump = np.sin(phase) * np.exp(-t * 14.0) * 0.65

    # 2) Yumuşatılmış beyaz gürültü (duman / hava puf sesi)
    rng = np.random.default_rng(7)
    noise = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    # Basit alçak geçiren yumuşatma
    kernel = np.ones(9, dtype=np.float32) / 9.0
    smooth_noise = np.convolve(noise, kernel, mode="same")
    env = (1.0 - np.exp(-t * 90.0)) * np.exp(-t * 7.5)
    puff = smooth_noise * env * 0.85

    audio = np.clip(thump + puff, -0.95, 0.95).astype(np.float32)
    return audio


_CUSTOM_POOF = load_custom_audio("kage_bunshin")
_POOF_AUDIO = _CUSTOM_POOF if _CUSTOM_POOF is not None else _synthesize_poof_sound()


def play_poof_sound() -> None:
    """Puf sesini kamerayı bloklamadan asenkron çalar."""
    if sd is None:
        return
    try:
        sd.play(_POOF_AUDIO, samplerate=22050, blocking=False)
    except Exception:
        pass


class PersonSegmenter:
    """MediaPipe ImageSegmenter ile karedeki insanın yumuşak alfa maskesini çıkarır."""

    def __init__(self, model_path: Path = SELFIE_SEGMENTER_MODEL_PATH, prefer_gpu: bool = True) -> None:
        has_gpu_icd = configure_runtime_env(prefer_gpu=prefer_gpu)
        resolved = ensure_segmenter_model(model_path)
        model_bytes = resolved.read_bytes()

        self.backend = "CPU"
        self._segmenter = None

        if prefer_gpu and has_gpu_icd:
            try:
                gpu_opts = mp_vision.ImageSegmenterOptions(
                    base_options=mp_python.BaseOptions(
                        model_asset_buffer=model_bytes,
                        delegate=mp_python.BaseOptions.Delegate.GPU,
                    ),
                    running_mode=mp_vision.RunningMode.VIDEO,
                    output_confidence_masks=True,
                    output_category_mask=False,
                )
                self._segmenter = mp_vision.ImageSegmenter.create_from_options(gpu_opts)
                self.backend = "GPU"
            except Exception:
                self._segmenter = None

        if self._segmenter is None:
            cpu_opts = mp_vision.ImageSegmenterOptions(
                base_options=mp_python.BaseOptions(model_asset_buffer=model_bytes),
                running_mode=mp_vision.RunningMode.VIDEO,
                output_confidence_masks=True,
                output_category_mask=False,
            )
            self._segmenter = mp_vision.ImageSegmenter.create_from_options(cpu_opts)
            self.backend = "CPU"

        print(f"[PersonSegmenter] Çalışma modu: {self.backend}")
        self._last_ts_ms = 0

    def segment(self, bgr_frame: np.ndarray) -> np.ndarray:
        """(H, W) boyutunda [0.0, 1.0] float32 kişi alfa maskesi döner (hızlı 256px iç ölçek)."""
        h, w = bgr_frame.shape[:2]
        # selfie_segmenter zaten içte 256x256 çalışır; küçük kareden geçirmek 4x hız kazandırır
        small_w = 256
        small_h = max(1, int(round(h * (small_w / w))))
        small_bgr = cv2.resize(bgr_frame, (small_w, small_h), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        now_ms = int(time.monotonic() * 1000)
        ts_ms = max(now_ms, self._last_ts_ms + 1)
        self._last_ts_ms = ts_ms

        result = self._segmenter.segment_for_video(mp_image, ts_ms)
        if not result.confidence_masks:
            return np.zeros((h, w), dtype=np.float32)

        raw = np.squeeze(result.confidence_masks[0].numpy_view()).astype(np.float32)
        mask_small = np.clip((raw - 0.30) / 0.40, 0.0, 1.0)
        mask_small = cv2.GaussianBlur(mask_small, (5, 5), 0)
        mask = cv2.resize(mask_small, (w, h), interpolation=cv2.INTER_LINEAR)
        return mask

    def close(self) -> None:
        self._segmenter.close()

    def __enter__(self) -> "PersonSegmenter":
        return self

    def __exit__(self, *args) -> None:
        self.close()


@dataclass
class _SmokePuff:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    max_radius: float
    born: float
    life: float
    tone: int


class KageBunshinEffect:
    """Sağda ve solda 2 canlı klon + duman bulutu + puf sesi efekti."""

    def __init__(
        self,
        duration_sec: float = 20.0,
        toggle_cooldown_sec: float = 1.8,
        clone_scale: float = 0.88,
        offset_ratio: float = 0.27,
    ) -> None:
        self.duration_sec = duration_sec
        self.toggle_cooldown_sec = toggle_cooldown_sec
        self.clone_scale = clone_scale
        self.offset_ratio = offset_ratio

        self.active: bool = False
        self._activated_at: float = 0.0
        self._expires_at: float = 0.0
        self._last_toggle_at: float = -10.0

        self._history: deque[tuple[np.ndarray, np.ndarray]] = deque(maxlen=6)
        self._puffs: list[_SmokePuff] = []
        self._rng = np.random.default_rng()
        self._last_person_center: tuple[float, float] = (0.5, 0.58)
        self._segmenter: PersonSegmenter | None = None

    def get_segmenter(self) -> PersonSegmenter:
        if self._segmenter is None:
            self._segmenter = PersonSegmenter()
        return self._segmenter

    def _get_segmenter(self) -> PersonSegmenter:
        return self.get_segmenter()

    @property
    def is_rendering(self) -> bool:
        return self.active or len(self._puffs) > 0

    def trigger(self, frame_shape: tuple[int, int, int], now: float | None = None, force_toggle: bool = False) -> bool:
        """Kage Bunshin'i açar (veya tekrar tetiklenince kapatır). Yeni aktiflik durumunu döner."""
        now = time.monotonic() if now is None else now
        if not force_toggle and (now - self._last_toggle_at) < self.toggle_cooldown_sec:
            return self.active

        self._last_toggle_at = now
        h, w = frame_shape[:2]

        if not self.active:
            self.active = True
            self._activated_at = now
            self._expires_at = now + self.duration_sec
            self._history.clear()
            self._spawn_clone_smoke(w, h, now)
            play_poof_sound()
        else:
            self.dismiss(frame_shape, now)

        return self.active

    def dismiss(self, frame_shape: tuple[int, int, int], now: float | None = None) -> None:
        if not self.active:
            return
        now = time.monotonic() if now is None else now
        h, w = frame_shape[:2]
        self.active = False
        self._history.clear()
        self._spawn_clone_smoke(w, h, now)
        play_poof_sound()

    def _spawn_clone_smoke(self, w: int, h: int, now: float) -> None:
        cx_norm, cy_norm = self._last_person_center
        cx = cx_norm * w
        cy = cy_norm * h
        dx = self.offset_ratio * w

        for center_x in (cx - dx, cx + dx):
            clamped_x = float(np.clip(center_x, w * 0.08, w * 0.92))
            for _ in range(26):
                angle = float(self._rng.uniform(0, 2 * np.pi))
                speed = float(self._rng.uniform(35.0, 175.0))
                px = clamped_x + float(self._rng.normal(0.0, w * 0.055))
                py = cy + float(self._rng.normal(0.0, h * 0.14))
                r0 = float(self._rng.uniform(18.0, 42.0))
                self._puffs.append(
                    _SmokePuff(
                        x=px,
                        y=py,
                        vx=float(np.cos(angle) * speed),
                        vy=float(np.sin(angle) * speed - 35.0),
                        radius=r0,
                        max_radius=r0 * float(self._rng.uniform(1.7, 2.6)),
                        born=now,
                        life=float(self._rng.uniform(0.55, 0.90)),
                        tone=int(self._rng.integers(218, 252)),
                    )
                )

    def _composite_shifted_clone(
        self,
        canvas: np.ndarray,
        src_frame: np.ndarray,
        src_mask: np.ndarray,
        dx_px: int,
        scale: float,
        opacity: float,
    ) -> None:
        h, w = canvas.shape[:2]
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))

        scaled_img = cv2.resize(src_frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        scaled_mask = cv2.resize(src_mask, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        # Klonu alt kenara hizala (omuz hizasında doğal duruş) ve yatayda kaydır
        x0 = (w - new_w) // 2 + dx_px
        y0 = h - new_h

        # Hedef ve kaynak dikdörtgen kesişimi
        dst_x1 = max(0, x0)
        dst_y1 = max(0, y0)
        dst_x2 = min(w, x0 + new_w)
        dst_y2 = min(h, y0 + new_h)
        if dst_x2 <= dst_x1 or dst_y2 <= dst_y1:
            return

        src_x1 = dst_x1 - x0
        src_y1 = dst_y1 - y0
        src_x2 = src_x1 + (dst_x2 - dst_x1)
        src_y2 = src_y1 + (dst_y2 - dst_y1)

        w1 = np.ascontiguousarray(scaled_mask[src_y1:src_y2, src_x1:src_x2] * opacity, dtype=np.float32)
        w2 = 1.0 - w1
        roi_dst = canvas[dst_y1:dst_y2, dst_x1:dst_x2]
        roi_src = scaled_img[src_y1:src_y2, src_x1:src_x2]
        canvas[dst_y1:dst_y2, dst_x1:dst_x2] = cv2.blendLinear(roi_src, roi_dst, w1, w2)

    def _render_smoke(self, frame: np.ndarray, now: float) -> None:
        if not self._puffs:
            return
        h, w = frame.shape[:2]
        scale = 0.25
        sw, sh = max(1, int(w * scale)), max(1, int(h * scale))
        smoke_layer = np.zeros((sh, sw, 3), dtype=np.uint8)
        smoke_alpha = np.zeros((sh, sw), dtype=np.float32)

        alive: list[_SmokePuff] = []
        for p in self._puffs:
            age = now - p.born
            if age >= p.life:
                continue
            alive.append(p)
            prog = age / p.life
            fade = (prog / 0.20) if prog < 0.20 else (1.0 - (prog - 0.20) / 0.80)
            a_val = float(np.clip(fade * 0.88, 0.0, 0.90))

            cx = int((p.x + p.vx * age * (1.0 - 0.35 * prog)) * scale)
            cy = int((p.y + p.vy * age * (1.0 - 0.35 * prog)) * scale)
            rad = max(2, int((p.radius + (p.max_radius - p.radius) * prog) * scale))
            cv2.circle(smoke_layer, (cx, cy), rad, (p.tone, p.tone, p.tone), -1, cv2.LINE_AA)
            cv2.circle(smoke_alpha, (cx, cy), rad, a_val, -1, cv2.LINE_AA)

        self._puffs = alive
        if not alive:
            return

        smoke_layer = cv2.GaussianBlur(smoke_layer, (9, 9), 0)
        smoke_alpha = cv2.GaussianBlur(smoke_alpha, (9, 9), 0)
        full_smoke = cv2.resize(smoke_layer, (w, h), interpolation=cv2.INTER_LINEAR)
        w1 = cv2.resize(smoke_alpha, (w, h), interpolation=cv2.INTER_LINEAR)
        frame[:] = cv2.blendLinear(full_smoke, frame, w1, 1.0 - w1)

    def apply(self, clean_bgr: np.ndarray, now: float | None = None) -> np.ndarray:
        """Kareye Kage Bunshin klonlarını ve duman efektini uygular (yeni kare döner)."""
        now = time.monotonic() if now is None else now
        if self.active and now >= self._expires_at:
            self.dismiss(clean_bgr.shape, now)

        if not self.is_rendering:
            return clean_bgr

        out = clean_bgr.copy()

        if self.active:
            seg = self._get_segmenter()
            mask = seg.segment(clean_bgr)

            # Kişinin merkezini takip et (dumanın doğru yerde patlaması için)
            ys, xs = np.where(mask > 0.55)
            if len(xs) > 500:
                h, w = clean_bgr.shape[:2]
                self._last_person_center = (float(xs.mean() / w), float(ys.mean() / h))

            self._history.append((clean_bgr.copy(), mask))

            # Duman patlamasından ~0.10 sn sonra klonlar yaylanarak (0.58x -> 1.04x -> 0.88x) fırlar!
            elapsed = now - self._activated_at
            clone_opacity = float(np.clip((elapsed - 0.08) / 0.16, 0.0, 0.96))

            if clone_opacity > 0.02:
                h, w = clean_bgr.shape[:2]
                dx = int(round(w * self.offset_ratio))
                if elapsed < 0.34:
                    p = float(np.clip((elapsed - 0.08) / 0.26, 0.0, 1.0))
                    # Anime elastik fırlama (overshoot spring)
                    spring = 0.58 + (self.clone_scale - 0.58) * (1.0 - (1.0 - p) ** 3) + 0.14 * float(np.sin(p * np.pi))
                else:
                    spring = self.clone_scale

                hist = list(self._history)
                left_src, left_mask = hist[max(0, len(hist) - 3)]
                right_src, right_mask = hist[max(0, len(hist) - 5)]

                # 1) Önce arka plandaki 2 klonu yaylanma ölçeğiyle çiz
                self._composite_shifted_clone(out, left_src, left_mask, -dx, spring, clone_opacity)
                self._composite_shifted_clone(out, right_src, right_mask, +dx, spring, clone_opacity)

                # Klon çıkış anında iki yanda genişleyen beyaz-altın çakra darbe halkası!
                if elapsed < 0.42:
                    rp = elapsed / 0.42
                    ring_r = max(12, int(min(w, h) * (0.08 + 0.30 * (1.0 - (1.0 - rp) ** 2))))
                    rfade = (1.0 - rp) ** 1.2
                    cy_r = int(self._last_person_center[1] * h)
                    cx_base = int(self._last_person_center[0] * w)
                    for cx_r in (cx_base - dx, cx_base + dx):
                        cv2.circle(out, (cx_r, cy_r), ring_r, (int(180 * rfade), int(230 * rfade), int(255 * rfade)), max(1, int(5 * rfade)), cv2.LINE_AA)

                # 2) Gerçek seni (ön plan maskesiyle) klonların ÜSTÜNE geri koy! (C++ SIMD blendLinear)
                out = cv2.blendLinear(clean_bgr, out, mask, 1.0 - mask)

        # 3) En üste duman bulutlarını çiz
        self._render_smoke(out, now)
        return out

    def close(self) -> None:
        if self._segmenter is not None:
            self._segmenter.close()
            self._segmenter = None


# ---------------------------------------------------------------------------
# CHIDORI: Ses Sentezleyici (Bin Kuş Cıvıltısı + Yüksek Voltaj Arkı) & Efekt
# ---------------------------------------------------------------------------


def _synthesize_chidori_loop(sample_rate: int = 22050, duration: float = 2.4) -> np.ndarray:
    """Chidori'nin ikonik 'bin kuş cıvıltısı + yüksek voltaj şimşek' sürekli döngüsünü üretir."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(42)

    # 1) Derin elektrik plazma uğultusu (60Hz + harmonikler + titreşim)
    hum_mod = 0.75 + 0.25 * np.sin(2.0 * np.pi * 11.0 * t)
    hum = (
        0.22 * np.sin(2.0 * np.pi * 65.0 * t)
        + 0.14 * np.sin(2.0 * np.pi * 130.0 * t)
        + 0.08 * np.sin(2.0 * np.pi * 260.0 * t)
    ) * hum_mod

    # 2) Yüksek voltaj cızırtı / elektrik arkı (yüksek geçiren gürültü + rastgele patlamalar)
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    high_crackle = white - np.convolve(white, np.ones(5, dtype=np.float32) / 5.0, mode="same")
    # Keskin elektrik kıvılcım zarfları
    spark_env = np.full(n, 0.22, dtype=np.float32)
    for _ in range(85):
        pos = int(rng.integers(0, n - 900))
        length = int(rng.integers(120, 850))
        local_t = np.linspace(0.0, 1.0, length, dtype=np.float32)
        amp = float(rng.uniform(0.35, 1.15))
        spark_env[pos : pos + length] += amp * np.exp(-local_t * 6.5)
    crackle = high_crackle * np.clip(spark_env, 0.0, 1.6) * 0.32

    # 3) "Bin Kuş" (Chidori) yüksek frekanslı keskin cıvıltı / FM taramaları
    chirps = np.zeros(n, dtype=np.float32)
    for _ in range(62):
        length = int(rng.integers(int(0.035 * sample_rate), int(0.11 * sample_rate)))
        pos = int(rng.integers(0, n - length))
        lt = np.linspace(0.0, length / sample_rate, length, endpoint=False, dtype=np.float32)
        f_start = float(rng.uniform(2100.0, 4800.0))
        f_end = f_start + float(rng.uniform(-1400.0, 2000.0))
        f_end = float(np.clip(f_end, 1600.0, 6800.0))
        # Hızlı vibrato + frekans kayması (kuş cıvıltısı + elektrik ıslığı karakteri)
        vib = 180.0 * np.sin(2.0 * np.pi * float(rng.uniform(35.0, 75.0)) * lt)
        inst_f = np.linspace(f_start, f_end, length, dtype=np.float32) + vib
        phase = 2.0 * np.pi * np.cumsum(inst_f) / sample_rate
        env = np.sin(np.pi * (lt / (length / sample_rate))) ** 1.4
        # Hafif doygunluk (keskin elektriksel tını)
        tone = np.tanh(1.8 * np.sin(phase)) * env * float(rng.uniform(0.10, 0.26))
        chirps[pos : pos + length] += tone

    mix = np.tanh((hum + crackle + chirps) * 1.15).astype(np.float32) * 0.72

    # Döngü başı ve sonunu pürüzsüz birleştir (crossfade)
    xf = int(0.08 * sample_rate)
    ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)
    mix[:xf] = mix[:xf] * ramp + mix[-xf:] * (1.0 - ramp)
    return mix[:-xf].copy()


def _synthesize_chidori_burst(sample_rate: int = 22050, duration: float = 0.45) -> np.ndarray:
    """Chidori ilk açıldığında çalan güçlü başlangıç şimşek çakması."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(99)

    # Keskin başlangıç şoku + yukarı-aşağı elektrik çığlığı
    f_sweep = 1400.0 + 3800.0 * np.exp(-t * 9.0) + 450.0 * np.sin(2.0 * np.pi * 55.0 * t)
    scream = np.tanh(2.0 * np.sin(2.0 * np.pi * np.cumsum(f_sweep) / sample_rate)) * np.exp(-t * 6.5) * 0.45
    boom = np.sin(2.0 * np.pi * np.cumsum(55.0 + 180.0 * np.exp(-t * 20.0)) / sample_rate) * np.exp(-t * 10.0) * 0.55
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    snap = white * np.exp(-t * 12.0) * 0.65
    return np.clip(scream + boom + snap, -0.95, 0.95).astype(np.float32)


def _synthesize_chidori_end(sample_rate: int = 22050, duration: float = 0.24) -> np.ndarray:
    """El açıldığında Chidori'nin sönme ('pzzzt!') sesi."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(101)
    f_down = 3400.0 * np.exp(-t * 11.0) + 250.0
    whine = np.sin(2.0 * np.pi * np.cumsum(f_down) / sample_rate) * np.exp(-t * 11.0) * 0.35
    fizz = rng.normal(0.0, 1.0, size=n).astype(np.float32) * np.exp(-t * 13.0) * 0.45
    return np.clip(whine + fizz, -0.9, 0.9).astype(np.float32)


_CUSTOM_CHIDORI = load_custom_audio("chidori")
_CHIDORI_LOOP = _CUSTOM_CHIDORI if _CUSTOM_CHIDORI is not None else _synthesize_chidori_loop()
_CHIDORI_BURST = _synthesize_chidori_burst()
_CHIDORI_END = _synthesize_chidori_end()


class ChidoriAudioPlayer:
    """Chidori sesini düşük gecikmeyle sürekli çalar ve el açılınca anında söndürür."""

    def __init__(self, sample_rate: int = 22050) -> None:
        self._sr = sample_rate
        self._lock = threading.Lock()
        self._playing = False
        self._loop_pos = 0
        self._oneshot: np.ndarray | None = None
        self._oneshot_pos = 0
        self._stream = None

        if sd is not None:
            try:
                self._stream = sd.OutputStream(
                    samplerate=self._sr,
                    channels=1,
                    dtype="float32",
                    blocksize=512,
                    callback=self._callback,
                )
                self._stream.start()
            except Exception:
                self._stream = None

    def _callback(self, outdata: np.ndarray, frames: int, time_info, status) -> None:
        buf = np.zeros(frames, dtype=np.float32)
        with self._lock:
            if self._playing:
                loop_len = len(_CHIDORI_LOOP)
                end = self._loop_pos + frames
                if end <= loop_len:
                    buf += _CHIDORI_LOOP[self._loop_pos : end]
                    self._loop_pos = end % loop_len
                else:
                    first = loop_len - self._loop_pos
                    buf[:first] += _CHIDORI_LOOP[self._loop_pos :]
                    rem = frames - first
                    buf[first:] += _CHIDORI_LOOP[:rem]
                    self._loop_pos = rem % loop_len

            if self._oneshot is not None:
                rem_os = len(self._oneshot) - self._oneshot_pos
                take = min(frames, rem_os)
                if take > 0:
                    buf[:take] += self._oneshot[self._oneshot_pos : self._oneshot_pos + take]
                    self._oneshot_pos += take
                if self._oneshot_pos >= len(self._oneshot):
                    self._oneshot = None
                    self._oneshot_pos = 0

        outdata[:, 0] = np.clip(buf, -0.95, 0.95)

    def start(self) -> None:
        with self._lock:
            self._playing = True
            self._oneshot = _CHIDORI_BURST
            self._oneshot_pos = 0

    def stop(self) -> None:
        with self._lock:
            was_playing = self._playing
            self._playing = False
            if was_playing:
                self._oneshot = _CHIDORI_END
                self._oneshot_pos = 0

    def close(self) -> None:
        self.stop()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None


def compute_hand_openness(lm: np.ndarray) -> float:
    """Elin açıklık ölçüsü: kapalı yumruk/pençe ≈ 0.75-1.25, açık el ≈ 1.65-2.10."""
    palm = max(float(np.linalg.norm(lm[9] - lm[0])), float(np.linalg.norm(lm[5] - lm[17])), 1e-4)
    dists = [float(np.linalg.norm(lm[tip] - lm[0])) / palm for tip in (8, 12, 16, 20)]
    return float(np.mean(dists))


def _generate_bolt_points(
    p0: tuple[float, float],
    p1: tuple[float, float],
    rng: np.random.Generator,
    segments: int = 7,
    jitter: float = 0.24,
) -> np.ndarray:
    """İki nokta arasında kırıklı (fraktal) şimşek zinciri üretir."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    length = max(float(np.hypot(dx, dy)), 1.0)
    # Dik birim vektör
    nx, ny = -dy / length, dx / length

    pts = [(x0, y0)]
    for i in range(1, segments):
        t = i / segments
        # Uçlarda sıfır, ortada maksimum sapma
        amp = length * jitter * np.sin(np.pi * t)
        off = float(rng.uniform(-amp, amp))
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    pts.append((x1, y1))
    return np.asarray(pts, dtype=np.int32)


class ChidoriEffect:
    """Sağ elde çalışan Chidori efekti ve durum makinesi.

    Durumlar:
        - inactive : Kapalı
        - armed    : Mühür dizisi (ox -> hare -> monkey) tamamlandı, sağ elin kapanmasını bekliyor
        - active   : Sağ el kapalı — şimşek arkları + mavi ışık + Chidori sesi aktif!
                     Sağ el açıldığı anda söner ve inactive olur.
    """

    def __init__(
        self,
        arm_timeout_sec: float = 15.0,
        close_threshold: float = 1.36,
        open_threshold: float = 1.56,
        close_frames: int = 3,
        open_frames: int = 4,
        lost_grace_sec: float = 0.55,
    ) -> None:
        self.arm_timeout_sec = arm_timeout_sec
        self.close_threshold = close_threshold
        self.open_threshold = open_threshold
        self.close_frames = close_frames
        self.open_frames = open_frames
        self.lost_grace_sec = lost_grace_sec

        self.state: str = "inactive"  # inactive | armed | active
        self._armed_at: float = 0.0
        self._close_streak: int = 0
        self._open_streak: int = 0

        self._last_center: tuple[float, float] | None = None
        self._prev_center: tuple[float, float] | None = None
        self._last_radius: float = 60.0
        self._last_seen_at: float = 0.0
        self._activated_at: float = 0.0
        self._flash_until: float = 0.0

        self._rng = np.random.default_rng()
        self._audio = ChidoriAudioPlayer()
        self._orb_sprite = AdditiveSprite(find_vfx_image("chidori_orb_sprite"), base_size=384, num_angles=24)
        self._custom_vfx = VideoOverlayPlayer(find_custom_vfx_video("chidori"), loop=True)
        self._last_shape: tuple[int, int] = (480, 640)

    @property
    def focus_norm(self) -> tuple[float, float]:
        if self._last_center is None:
            return (0.65, 0.55)
        h, w = self._last_shape
        return (
            float(np.clip(self._last_center[0] / max(w, 1), 0.1, 0.9)),
            float(np.clip(self._last_center[1] / max(h, 1), 0.1, 0.9)),
        )

    @property
    def is_active(self) -> bool:
        return self.state == "active"

    @property
    def is_armed(self) -> bool:
        return self.state == "armed"

    def arm(self, now: float | None = None) -> None:
        """Tekniği hazırla: sağ elini kapattığında Chidori başlayacak."""
        now = time.monotonic() if now is None else now
        if self.state == "active":
            return
        self.state = "armed"
        self._armed_at = now
        self._close_streak = 0
        self._open_streak = 0
        print("⚡ [CHIDORI HAZIR] Sag elini kapatinca baslayacak, acinca bitecek!")

    def cancel(self) -> None:
        if self.state == "active":
            self._audio.stop()
        self.state = "inactive"
        self._close_streak = 0
        self._open_streak = 0

    def _select_physical_right_hand(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
    ) -> np.ndarray | None:
        """Ayna görüntüsünde (cv2.flip) kullanıcının GERÇEK SAĞ ELİNİ seçer.

        MediaPipe Tasks aynalanmış karede ekranın sağındaki eli (gerçek sağ el)
        `left_lm` olarak etiketler. İki el görünüyorsa ekranın sağındaki el (büyük x)
        alınır; tek el sıkı yumrukken etiket geçici olarak dönerse son bilinen sağ el
        konumuna yakın olan el takip edilmeye devam edilir.
        """
        if left_lm is not None and right_lm is not None:
            return left_lm if float(left_lm[0, 0]) >= float(right_lm[0, 0]) else right_lm

        if left_lm is not None:
            return left_lm

        if right_lm is not None:
            # Sadece tek el varsa: ya ekranın sağ yarısındadır ya da aktif Chidori yumruğudur
            rx = float(right_lm[0, 0])
            if self.state == "active" and self._last_center is not None:
                return right_lm
            if rx >= 0.48:
                return right_lm

        return None

    def update(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        frame_shape: tuple[int, int, int],
        now: float | None = None,
    ) -> str:
        """Sağ elin kapalı/açık durumunu izleyerek Chidori durumunu günceller."""
        now = time.monotonic() if now is None else now
        if self.state == "inactive":
            return self.state

        if self.state == "armed" and (now - self._armed_at) > self.arm_timeout_sec:
            self.state = "inactive"
            return self.state

        hand = self._select_physical_right_hand(left_lm, right_lm)
        h, w = frame_shape[:2]
        self._last_shape = (h, w)

        if hand is not None:
            openness = compute_hand_openness(hand)
            # Avuç + yumruk merkezi
            palm_pts = hand[[0, 5, 9, 13, 17, 6, 10]]
            cx = float(palm_pts[:, 0].mean() * w)
            cy = float(palm_pts[:, 1].mean() * h)
            palm_px = float(
                np.hypot((hand[9, 0] - hand[0, 0]) * w, (hand[9, 1] - hand[0, 1]) * h)
            )
            self._prev_center = self._last_center
            self._last_center = (cx, cy)
            self._last_radius = float(np.clip(palm_px * 1.15, 42.0, 155.0))
            self._last_seen_at = now

            if self.state == "armed":
                if openness <= self.close_threshold:
                    self._close_streak += 1
                    if self._close_streak >= self.close_frames:
                        self.state = "active"
                        self._open_streak = 0
                        self._activated_at = now
                        self._flash_until = now + 0.34
                        self._audio.start()
                        if self._custom_vfx.available:
                            self._custom_vfx.start()
                        print("⚡⚡ [CHIDORI AKTIF!] Elini acinca bitecek.")
                else:
                    self._close_streak = 0

            elif self.state == "active":
                if openness >= self.open_threshold:
                    self._open_streak += 1
                    if self._open_streak >= self.open_frames:
                        self.state = "inactive"
                        self._open_streak = 0
                        self._flash_until = now + 0.12
                        self._audio.stop()
                        self._custom_vfx.stop()
                        print("⚡ [CHIDORI BITTI] El acildi.")
                else:
                    self._open_streak = 0
        else:
            # Hızlı harekette el kısa süre kaybolursa hemen kesme
            if self.state == "active" and (now - self._last_seen_at) > self.lost_grace_sec:
                self.state = "inactive"
                self._audio.stop()

        return self.state

    def apply(self, bgr_frame: np.ndarray, now: float | None = None) -> np.ndarray:
        """Sağ elin üzerine mavi elektrik parlaması, plazma çekirdeği ve şimşek arkları çizer."""
        now = time.monotonic() if now is None else now
        if self.state != "active" and now >= self._flash_until:
            return bgr_frame
        if self._last_center is None:
            return bgr_frame

        out = bgr_frame.copy()
        h, w = out.shape[:2]
        cx, cy = self._last_center
        radius = self._last_radius

        # Hareket izi vektörü (yumruğu hızlı savurunca şimşekler geriye uzar)
        vx, vy = 0.0, 0.0
        if self._prev_center is not None:
            vx = float(np.clip(cx - self._prev_center[0], -70.0, 70.0))
            vy = float(np.clip(cy - self._prev_center[1], -70.0, 70.0))

        # 1) Katman: 1/4 ölçekte hızlı mavi parlama + şimşek halesi (60x daha hızlı bloom!)
        s = 0.25
        sw, sh = max(1, int(w * s)), max(1, int(h * s))
        bloom_small = np.zeros((sh, sw, 3), dtype=np.uint8)

        pulse = 0.88 + 0.24 * float(np.sin(now * 42.0))
        scx, scy = int(cx * s), int(cy * s)
        r_outer = max(3, int(radius * 2.1 * pulse * s))
        r_mid = max(2, int(radius * 1.15 * pulse * s))
        r_core = max(2, int(radius * 0.48 * (0.9 + 0.25 * self._rng.random())))

        cv2.circle(bloom_small, (scx, scy), r_outer, (185, 95, 10), -1)
        cv2.circle(bloom_small, (scx, scy), r_mid, (255, 195, 55), -1)
        cv2.circle(bloom_small, (scx, scy), max(2, int(r_core * s)), (255, 250, 225), -1)

        # 2) Katman: Fraktal şimşek arkları (hale 1/4 ölçekte, keskin beyaz çekirdek tam çözünürlükte)
        num_bolts = 13 if self.state == "active" else 6
        bolts_to_draw: list[tuple[np.ndarray, int]] = []

        for i in range(num_bolts):
            ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
            bolt_len = radius * float(self._rng.uniform(1.1, 2.65))
            tx = cx + np.cos(ang) * bolt_len - vx * float(self._rng.uniform(0.4, 1.4))
            ty = cy + np.sin(ang) * bolt_len - vy * float(self._rng.uniform(0.4, 1.4))

            sx = cx + float(self._rng.normal(0.0, radius * 0.14))
            sy = cy + float(self._rng.normal(0.0, radius * 0.14))

            pts = _generate_bolt_points((sx, sy), (tx, ty), self._rng, segments=7, jitter=0.28)
            pts_s = (pts * s).astype(np.int32)
            cv2.polylines(bloom_small, [pts_s], False, (255, 185, 50), 2, cv2.LINE_AA)
            bolts_to_draw.append((pts, 2))

            # Çatallanan yan şimşek kolları
            if i % 2 == 0 and len(pts) >= 5:
                branch_start = tuple(pts[int(self._rng.integers(2, len(pts) - 2))])
                b_ang = ang + float(self._rng.uniform(-0.85, 0.85))
                b_len = bolt_len * float(self._rng.uniform(0.35, 0.60))
                b_end = (branch_start[0] + np.cos(b_ang) * b_len, branch_start[1] + np.sin(b_ang) * b_len)
                b_pts = _generate_bolt_points(branch_start, b_end, self._rng, segments=4, jitter=0.25)
                cv2.polylines(bloom_small, [(b_pts * s).astype(np.int32)], False, (255, 165, 40), 1, cv2.LINE_AA)
                bolts_to_draw.append((b_pts, 1))

        # Küçük haritada hızlı Gaussian blur + tam boyuta lineer büyütme
        sigma_s = max(3.5, radius * 0.085)
        bloom_small = cv2.GaussianBlur(bloom_small, (0, 0), sigmaX=sigma_s)
        bloom_full = cv2.resize(bloom_small, (w, h), interpolation=cv2.INTER_LINEAR)

        # Additive karıştırma (gerçek ışık parlaması)
        cv2.add(out, bloom_full, dst=out)

        elapsed_ch = max(0.0, now - self._activated_at)
        # Aşama 1 (0.00 - 0.26 sn): Çevreden yumruğa doğru İÇE TOPLANAN elektrik şarj arkları!
        if self.state == "active" and elapsed_ch < 0.26:
            cp = elapsed_ch / 0.26
            r_in = radius * (3.4 * (1.0 - cp) + 0.35)
            for _ in range(10):
                ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
                p_outer = (cx + np.cos(ang) * r_in, cy + np.sin(ang) * r_in)
                pts_in = _generate_bolt_points(p_outer, (cx, cy), self._rng, segments=6, jitter=0.30)
                cv2.polylines(out, [pts_in], False, (255, 200, 65), 4, cv2.LINE_AA)
                cv2.polylines(out, [pts_in], False, (255, 255, 255), 1, cv2.LINE_AA)
            # Şarj halkası yumruğa kapanır
            cv2.circle(out, (int(cx), int(cy)), max(8, int(r_in * 0.72)), (255, 225, 130), 2, cv2.LINE_AA)
            orb_scale_k = 0.45 + 0.65 * cp
        else:
            orb_scale_k = 1.0

        # Yüksek detaylı anime Chidori şimşek küresi sprite'ı (2 ters dönen, çıtırdayan katman!)
        if self._orb_sprite.available:
            ang1 = float(self._rng.uniform(0.0, 360.0))
            ang2 = (ang1 + float(self._rng.uniform(60.0, 170.0))) % 360.0
            sz1 = int(radius * (3.3 + 0.55 * self._rng.random()) * orb_scale_k)
            sz2 = int(radius * (2.3 + 0.45 * self._rng.random()) * orb_scale_k)
            self._orb_sprite.stamp(out, cx, cy, sz1, angle_deg=ang1, intensity=0.95, flip_x=bool(self._rng.random() < 0.5))
            self._orb_sprite.stamp(out, cx, cy, sz2, angle_deg=ang2, intensity=0.75, flip_x=bool(self._rng.random() < 0.5))

        # Aşama 2: Yumruktan kola ve omza doğru sıçrayan uzun canlı anime şimşekleri!
        if self.state == "active" and elapsed_ch >= 0.24:
            for _ in range(3):
                b_ang = float(self._rng.uniform(-np.pi * 0.85, np.pi * 0.65))
                b_dist = radius * float(self._rng.uniform(2.2, 4.0))
                p_end = (cx + np.cos(b_ang) * b_dist, cy + np.sin(b_ang) * b_dist)
                pts_arm = _generate_bolt_points((cx, cy), p_end, self._rng, segments=8, jitter=0.34)
                cv2.polylines(out, [pts_arm], False, (255, 185, 55), 4, cv2.LINE_AA)
                cv2.polylines(out, [pts_arm], False, (255, 255, 255), 1, cv2.LINE_AA)

        # Keskin beyaz şimşek çekirdekleri + uçuşan kıvılcımlar doğrudan tam çözünürlükte
        for pts, thick in bolts_to_draw:
            cv2.polylines(out, [pts], False, (255, 255, 255), thick, cv2.LINE_AA)

        for _ in range(18):
            ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
            d0 = radius * float(self._rng.uniform(0.5, 2.1))
            d1 = d0 + float(self._rng.uniform(8.0, 22.0))
            p0 = (int(cx + np.cos(ang) * d0), int(cy + np.sin(ang) * d0))
            p1 = (int(cx + np.cos(ang) * d1), int(cy + np.sin(ang) * d1))
            cv2.line(out, p0, p1, (255, 245, 200), 2, cv2.LINE_AA)

        # Parlak beyaz-mavi plazma merkezi
        cv2.circle(out, (int(cx), int(cy)), max(6, int(r_core * 0.72)), (255, 252, 235), -1, cv2.LINE_AA)

        # Özel assets/vfx/chidori.mp4 varsa sağ elin üstüne bindir
        if self._custom_vfx.playing:
            self._custom_vfx.overlay_at(out, cx, cy, int(radius * 3.2), intensity=1.0)

        # İlk patlama anında kısa parlak mavi flaş
        if now < self._flash_until:
            cv2.add(out, (75, 45, 10, 0), dst=out)

        return out

    def close(self) -> None:
        self._custom_vfx.stop()
        self._audio.close()



from shinobi.katon import KatonEffect  # noqa: E402, F401
