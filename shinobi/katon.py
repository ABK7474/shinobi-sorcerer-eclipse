"""Katon: Goukakyuu no Jutsu — Studio Pierrot tarzı katmanlı anime alev topu, 478 noktalı dudak takibi & nefes sesi.

Yüksek detaylı anime alev sprite'ı (`assets/vfx/katon_fire_sprite.jpg`) dudaklarının tam
ortasından küçük bir çekirdek olarak doğar, üfleme şiddetine göre 3D perspektifle dönerek
kameraya doğru dev bir Goukakyuu alev dalgasına büyür, yüzüne sıcak ateş ışığı yansıtır.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import cv2
import numpy as np

from shinobi.anime_vfx import (
    AdditiveSprite,
    VideoOverlayPlayer,
    find_custom_vfx_video,
    find_vfx_image,
    load_custom_audio,
)
from shinobi.face_mesh import FaceMeshTracker, extract_mouth_and_head

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None


def _synthesize_fire_loop(sample_rate: int = 22050, duration: float = 2.6) -> np.ndarray:
    """Üfleme şiddetine göre canlı kontrol edilebilen sürekli gürleyen alev döngüsü."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(77)

    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k_deep = np.ones(31, dtype=np.float32) / 31.0
    deep = np.convolve(np.convolve(white, k_deep, mode="same"), k_deep, mode="same")
    k_mid = np.ones(9, dtype=np.float32) / 9.0
    mid = np.convolve(white, k_mid, mode="same") - deep

    billow = 0.78 + 0.22 * np.sin(2.0 * np.pi * 4.2 * t) + 0.12 * np.sin(2.0 * np.pi * 9.5 * t)
    roar = (deep * 3.0 + mid * 1.05) * billow

    crackles = np.zeros(n, dtype=np.float32)
    for _ in range(55):
        pos = int(rng.integers(0, n - 220))
        length = int(rng.integers(35, 160))
        lt = np.linspace(0.0, 1.0, length, dtype=np.float32)
        pop = rng.normal(0.0, 1.0, size=length).astype(np.float32) * np.exp(-lt * 10.0)
        crackles[pos : pos + length] += pop * float(rng.uniform(0.14, 0.36))

    mix = np.tanh((roar + crackles) * 1.15).astype(np.float32) * 0.78
    xf = int(0.10 * sample_rate)
    ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)
    mix[:xf] = mix[:xf] * ramp + mix[-xf:] * (1.0 - ramp)
    return mix[:-xf].copy()


def _synthesize_fire_ignite(sample_rate: int = 22050, duration: float = 0.50) -> np.ndarray:
    """Üfleme başladığı andaki 'FWOOSH-BOOM!' ateşleme patlaması."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(78)

    freq = 36.0 + 75.0 * np.exp(-t * 10.0)
    boom = np.sin(2.0 * np.pi * np.cumsum(freq) / sample_rate) * np.exp(-t * 6.5) * 0.65
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(7, dtype=np.float32) / 7.0
    whoosh = np.convolve(white, k, mode="same") * (1.0 - np.exp(-t * 32.0)) * np.exp(-t * 5.0) * 1.1
    return np.clip(boom + whoosh, -0.95, 0.95).astype(np.float32)


_CUSTOM_KATON_AUDIO = load_custom_audio("katon")
_FIRE_LOOP = _CUSTOM_KATON_AUDIO if _CUSTOM_KATON_AUDIO is not None else _synthesize_fire_loop()
_FIRE_IGNITE = _synthesize_fire_ignite()


class KatonAudioPlayer:
    """Nefes/alev yoğunluğuna göre anlık ses seviyesi değişen canlı ateş ses oynatıcısı."""

    def __init__(self, sample_rate: int = 22050) -> None:
        self._sr = sample_rate
        self._lock = threading.Lock()
        self._target_gain: float = 0.0
        self._current_gain: float = 0.0
        self._loop_pos: int = 0
        self._oneshot: np.ndarray | None = None
        self._oneshot_pos: int = 0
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
            target = self._target_gain
            cur = self._current_gain
            if cur > 0.004 or target > 0.004:
                loop_len = len(_FIRE_LOOP)
                end = self._loop_pos + frames
                if end <= loop_len:
                    chunk = _FIRE_LOOP[self._loop_pos : end]
                    self._loop_pos = end % loop_len
                else:
                    first = loop_len - self._loop_pos
                    chunk = np.concatenate([_FIRE_LOOP[self._loop_pos :], _FIRE_LOOP[: frames - first]])
                    self._loop_pos = (frames - first) % loop_len

                next_gain = cur + (target - cur) * 0.25
                gain_ramp = np.linspace(cur, next_gain, frames, dtype=np.float32)
                self._current_gain = float(next_gain)
                buf += chunk * gain_ramp
            else:
                self._current_gain = 0.0

            if self._oneshot is not None:
                rem = len(self._oneshot) - self._oneshot_pos
                take = min(frames, rem)
                if take > 0:
                    buf[:take] += self._oneshot[self._oneshot_pos : self._oneshot_pos + take]
                    self._oneshot_pos += take
                if self._oneshot_pos >= len(self._oneshot):
                    self._oneshot = None
                    self._oneshot_pos = 0

        outdata[:, 0] = np.clip(buf, -0.95, 0.95)

    def ignite_burst(self) -> None:
        with self._lock:
            self._oneshot = _FIRE_IGNITE
            self._oneshot_pos = 0

    def set_intensity(self, intensity: float) -> None:
        with self._lock:
            self._target_gain = float(np.clip(intensity, 0.0, 1.0))

    def close(self) -> None:
        self.set_intensity(0.0)
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None


class BreathDetector:
    """Mikrofondan üfleme ('FUUUUH') hava akışını algılayan düşük gecikmeli ses izleyici."""

    def __init__(self, sample_rate: int = 16000, min_rms: float = 0.115) -> None:
        self._sr = sample_rate
        self.min_rms = min_rms
        self._lock = threading.Lock()
        self._rms: float = 0.0
        self._ambient: float = 0.015
        self._blow_streak: int = 0
        self._is_blowing: bool = False
        self._power: float = 0.0
        self._listening: bool = False
        self._stream = None

        if sd is not None:
            try:
                self._stream = sd.InputStream(
                    samplerate=self._sr,
                    channels=1,
                    dtype="float32",
                    blocksize=512,
                    callback=self._callback,
                )
                self._stream.start()
            except Exception:
                self._stream = None

    @property
    def available(self) -> bool:
        return self._stream is not None

    def set_listening(self, enabled: bool) -> None:
        with self._lock:
            if enabled and not self._listening:
                self._blow_streak = 0
                self._is_blowing = False
                self._power = 0.0
            self._listening = enabled

    def _callback(self, indata: np.ndarray, frames: int, time_info, status) -> None:
        samples = indata[:, 0]
        rms = float(np.sqrt(np.mean(samples * samples)))

        diff = np.diff(samples)
        zcr_like = float(np.sqrt(np.mean(diff * diff))) / (rms + 1e-6)
        is_wind_like = zcr_like < 1.38

        with self._lock:
            self._rms = rms
            thresh = max(self._ambient * 3.6, self.min_rms)

            if self._listening and rms > thresh and is_wind_like:
                self._blow_streak = min(self._blow_streak + 1, 20)
            else:
                self._blow_streak = max(self._blow_streak - 1, 0)
                if rms < thresh:
                    self._ambient = 0.94 * self._ambient + 0.06 * rms

            self._is_blowing = self._blow_streak >= 3
            norm_power = (rms - self._ambient) / max(thresh * 1.8, 0.16)
            self._power = float(np.clip(norm_power, 0.0, 1.5))

    def read(self) -> tuple[bool, float]:
        with self._lock:
            return self._is_blowing, self._power

    def close(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None


@dataclass
class _FireSpriteParcel:
    """Dudaklardan doğup 3D perspektifle kameraya doğru dönerek büyüyen anime ateş dalgası."""

    x: float
    y: float
    vx: float
    vy: float
    size0: float
    size_max: float
    angle0: float
    spin: float
    flip_x: bool
    born: float
    life: float
    peak_intensity: float


@dataclass
class _EmberSpark:
    x: float
    y: float
    vx: float
    vy: float
    vz: float
    born: float
    life: float
    size: float


class KatonEffect:
    """Katon: Goukakyuu no Jutsu — 478 noktalı dudak takibi + Studio Pierrot anime alev sprite akışı."""

    def __init__(
        self,
        arm_timeout_sec: float = 15.0,
        max_fire_sec: float = 4.5,
        stop_grace_sec: float = 0.35,
        shared_face_mesh: FaceMeshTracker | None = None,
    ) -> None:
        self.arm_timeout_sec = arm_timeout_sec
        self.max_fire_sec = max_fire_sec
        self.stop_grace_sec = stop_grace_sec

        self.state: str = "inactive"
        self._armed_at: float = 0.0
        self._started_at: float = 0.0
        self._last_blow_at: float = 0.0
        self._forced_until: float = 0.0
        self._breath_power: float = 0.0
        self._feed: float = 0.0

        self._mouth: tuple[float, float] = (0.50, 0.48)
        self._aim: tuple[float, float] = (0.0, 0.0)
        self._mouth_found: bool = False
        self._last_spawn_at: float = 0.0

        self._parcels: list[_FireSpriteParcel] = []
        self._embers: list[_EmberSpark] = []
        self._shock_rings: list[tuple[float, float, float, float, float]] = []  # (x, y, vx, vy, born)
        self._last_ring_at: float = 0.0
        self._rng = np.random.default_rng()

        self._face_mesh: FaceMeshTracker | None = shared_face_mesh
        self._owns_face_mesh: bool = shared_face_mesh is None
        self._breath = BreathDetector()
        self._audio = KatonAudioPlayer()

        # Yüksek detaylı Studio Pierrot alev sprite'ı + opsiyonel özel mp4
        self._fire_sprite = AdditiveSprite(find_vfx_image("katon_fire_sprite"), base_size=400, num_angles=24)
        self._custom_vfx = VideoOverlayPlayer(find_custom_vfx_video("katon"), loop=True)

    def set_shared_face_mesh(self, tracker: FaceMeshTracker) -> None:
        self._face_mesh = tracker
        self._owns_face_mesh = False

    def _get_face_mesh(self) -> FaceMeshTracker:
        if self._face_mesh is None:
            self._face_mesh = FaceMeshTracker()
            self._owns_face_mesh = True
        return self._face_mesh

    @property
    def mouth_norm(self) -> tuple[float, float]:
        return self._mouth

    @property
    def fire_power(self) -> float:
        return float(np.clip(max(self._feed, min(1.0, len(self._parcels) / 10.0)), 0.0, 1.3))

    @property
    def is_armed(self) -> bool:
        return self.state == "armed"

    @property
    def is_firing(self) -> bool:
        return self.state == "firing"

    @property
    def is_rendering(self) -> bool:
        return (
            self.state == "firing"
            or len(self._parcels) > 0
            or len(self._embers) > 0
            or len(self._shock_rings) > 0
        )

    @property
    def breath_level(self) -> float:
        return float(np.clip(self._breath_power, 0.0, 1.0))

    def arm(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        if self.state == "firing":
            return
        self.state = "armed"
        self._armed_at = now
        self._mouth_found = False
        self._breath.set_listening(True)
        print("🔥 [KATON HAZIR] Agzindan mikrofona dogru ufle!")

    def ignite(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        now: float | None = None,
        forced: bool = False,
    ) -> None:
        now = time.monotonic() if now is None else now
        self.state = "firing"
        self._started_at = now
        self._last_blow_at = now
        self._last_spawn_at = 0.0
        self._forced_until = (now + 2.4) if forced else 0.0
        self._feed = 1.05 if forced else max(0.75, self._breath_power)
        self._breath.set_listening(True)
        if not self._mouth_found:
            self._fallback_origin_from_hands(left_lm, right_lm)
        if self._custom_vfx.available:
            self._custom_vfx.start()
        self._audio.ignite_burst()
        print("🔥🔥 [KATON: GOUKAKYUU NO JUTSU!] Agizdan anime alev topu patladi!")

    def cancel(self) -> None:
        self.state = "inactive"
        self._feed = 0.0
        self._breath.set_listening(False)
        self._audio.set_intensity(0.0)
        self._custom_vfx.stop()
        self._parcels.clear()
        self._embers.clear()
        self._shock_rings.clear()

    def _fallback_origin_from_hands(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
    ) -> None:
        pts = []
        if left_lm is not None:
            pts.append(left_lm[[0, 5, 8, 9]].mean(axis=0)[:2])
        if right_lm is not None:
            pts.append(right_lm[[0, 5, 8, 9]].mean(axis=0)[:2])
        if pts:
            mid = np.mean(pts, axis=0)
            self._mouth = (float(np.clip(mid[0], 0.18, 0.82)), float(np.clip(mid[1] - 0.08, 0.18, 0.72)))

    def _track_mouth(self, bgr_frame: np.ndarray) -> None:
        lms = self._get_face_mesh().detect(bgr_frame)
        if lms is None:
            return
        (mx, my), (yaw, pitch), _ = extract_mouth_and_head(lms)
        if not self._mouth_found:
            self._mouth = (mx, my)
            self._aim = (yaw, pitch)
            self._mouth_found = True
        else:
            ox, oy = self._mouth
            self._mouth = (ox * 0.50 + mx * 0.50, oy * 0.50 + my * 0.50)
            ax, ay = self._aim
            self._aim = (ax * 0.65 + yaw * 0.35, ay * 0.65 + pitch * 0.35)

    def update(
        self,
        bgr_frame: np.ndarray,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        now: float | None = None,
    ) -> str:
        now = time.monotonic() if now is None else now
        if self.state == "inactive":
            self._audio.set_intensity(min(0.55, len(self._parcels) * 0.05))
            return self.state

        self._track_mouth(bgr_frame)
        blowing, power = self._breath.read()
        self._breath_power = power

        if self.state == "armed":
            if (now - self._armed_at) > self.arm_timeout_sec:
                self.state = "inactive"
                self._breath.set_listening(False)
                return self.state
            if (now - self._armed_at) >= 0.22 and blowing:
                self.ignite(left_lm, right_lm, now=now, forced=False)

        elif self.state == "firing":
            elapsed = now - self._started_at
            is_forced = now < self._forced_until
            active_blow = is_forced or (blowing and power >= 0.30)

            if active_blow:
                self._last_blow_at = now
                target_feed = 1.08 if is_forced else float(np.clip(0.50 + power * 0.85, 0.50, 1.40))
                self._feed = self._feed * 0.55 + target_feed * 0.45
            else:
                self._feed *= 0.65

            self._audio.set_intensity(float(np.clip(self._feed * 0.85, 0.0, 1.0)))

            if elapsed >= self.max_fire_sec or (
                not is_forced and elapsed >= 0.45 and (now - self._last_blow_at) > self.stop_grace_sec
            ):
                # Bitiş anında kameraya doğru dev bir son Goukakyuu alev dalgası fırlat!
                h, w = bgr_frame.shape[:2]
                mx_px, my_px = self._mouth[0] * w, self._mouth[1] * h
                min_dim = min(w, h)
                self._parcels.append(
                    _FireSpriteParcel(
                        x=mx_px,
                        y=my_px,
                        vx=self._aim[0] * 140.0,
                        vy=-25.0,
                        size0=min_dim * 0.42,
                        size_max=min_dim * 1.55,
                        angle0=float(self._rng.uniform(0.0, 360.0)),
                        spin=240.0,
                        flip_x=False,
                        born=now,
                        life=0.52,
                        peak_intensity=1.05,
                    )
                )
                self.state = "inactive"
                self._feed = 0.0
                self._breath.set_listening(False)
                self._custom_vfx.stop()
                print("🔥 [KATON BITTI]")

        return self.state

    def apply(
        self,
        bgr_frame: np.ndarray,
        now: float | None = None,
    ) -> np.ndarray:
        now = time.monotonic() if now is None else now
        if not self.is_rendering:
            return bgr_frame

        h, w = bgr_frame.shape[:2]
        mx = self._mouth[0] * w
        my = self._mouth[1] * h
        aim_x, aim_y = self._aim

        # 1) Üflerken dudakların tam ortasından dönen anime alev dalgaları fırlat!
        if self.state == "firing" and self._feed > 0.12:
            f = self._feed
            if (now - self._last_spawn_at) >= 0.045:
                self._last_spawn_at = now
                min_dim = min(w, h)
                self._parcels.append(
                    _FireSpriteParcel(
                        x=mx + float(self._rng.normal(0.0, 4.0)),
                        y=my + float(self._rng.normal(0.0, 3.0)),
                        vx=aim_x * 190.0 + float(self._rng.normal(0.0, 32.0)),
                        vy=aim_y * 75.0 - float(self._rng.uniform(18.0, 58.0)),
                        size0=min_dim * 0.11,
                        size_max=min_dim * float(self._rng.uniform(0.68, 0.96)) * (0.65 + 0.45 * min(f, 1.3)),
                        angle0=float(self._rng.uniform(0.0, 360.0)),
                        spin=float(self._rng.choice([-1.0, 1.0]) * self._rng.uniform(140.0, 290.0)),
                        flip_x=bool(self._rng.random() < 0.5),
                        born=now,
                        life=float(self._rng.uniform(0.46, 0.68)),
                        peak_intensity=float(np.clip(0.58 + 0.32 * f, 0.55, 0.95)),
                    )
                )

            # Ağızdan kameraya doğru genişleyen anime hava basınç / ısı şok halkaları
            if (now - self._last_ring_at) >= 0.17:
                self._last_ring_at = now
                self._shock_rings.append((mx, my, aim_x * 130.0, aim_y * 55.0 - 18.0, now))

            # 3D perspektifle ağızdan fışkıran keskin kor kıvılcımları
            for _ in range(int(4 + 5 * f)):
                ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
                spd = float(self._rng.uniform(100.0, 310.0)) * (0.6 + 0.55 * f)
                self._embers.append(
                    _EmberSpark(
                        x=mx + float(self._rng.normal(0.0, 8.0)),
                        y=my + float(self._rng.normal(0.0, 6.0)),
                        vx=float(np.cos(ang) * spd + aim_x * 195.0),
                        vy=float(np.sin(ang) * spd * 0.8 - self._rng.uniform(50.0, 185.0)),
                        vz=float(self._rng.uniform(0.9, 2.1)),
                        born=now,
                        life=float(self._rng.uniform(0.42, 0.95)),
                        size=float(self._rng.uniform(2.0, 4.2)),
                    )
                )

        out = bgr_frame.copy()

        # 2) Yüzüne ve dudaklarına vuran sıcak turuncu ateş ortam ışığı (1/4 ölçekte hızlı)
        power_now = self.fire_power
        if power_now > 0.05:
            s = 0.25
            sw, sh = max(1, int(w * s)), max(1, int(h * s))
            glow_s = np.zeros((sh, sw, 3), dtype=np.uint8)
            rad_s = max(8, int(min(sw, sh) * (0.38 + 0.28 * power_now)))
            cv2.circle(glow_s, (int(mx * s), int(my * s)), rad_s, (10, 58, 175), -1)
            cv2.circle(glow_s, (int(mx * s), int(my * s)), max(4, rad_s // 2), (35, 130, 245), -1)
            glow_s = cv2.GaussianBlur(glow_s, (0, 0), sigmaX=12.0)
            glow_full = cv2.resize(glow_s, (w, h), interpolation=cv2.INTER_LINEAR)
            cv2.addWeighted(out, 1.0, glow_full, float(np.clip(0.55 * power_now, 0.0, 0.65)), 0, dst=out)

        # 3) 3D perspektifle dudaklardan kameraya doğru büyüyen yüksek detaylı Studio Pierrot alev katmanları!
        alive_parcels: list[_FireSpriteParcel] = []
        # Önce en eski/en büyük (kameraya yakın) yerine küçükten büyüğe çiz -> derinlikli katmanlama!
        for p in self._parcels:
            age = now - p.born
            if age >= p.life:
                continue
            alive_parcels.append(p)
            prog = age / p.life
            # Perspektif büyüme eğrisi: ağızdan küçük çıkar, hızla kameraya devleşir!
            ease = prog ** 0.72
            px = p.x + p.vx * age
            py = p.y + p.vy * age - 25.0 * (age ** 2)
            sz = int(p.size0 + (p.size_max - p.size0) * ease)
            ang = p.angle0 + p.spin * age
            # Hızlı giriş, güçlü gövde, pürüzsüz sönüş
            fade = (prog / 0.14) if prog < 0.14 else (1.0 - (prog - 0.14) / 0.86) ** 1.25
            intensity = p.peak_intensity * float(np.clip(fade, 0.0, 1.0))

            if self._fire_sprite.available:
                self._fire_sprite.stamp(out, px, py, sz, angle_deg=ang, intensity=intensity, flip_x=p.flip_x)
        self._parcels = alive_parcels

        # Dudak çıkışında kör edici sıcak sarı-beyaz ateş çekirdeği (üflerken canlı kalır)
        if self.state == "firing" and self._feed > 0.15 and self._fire_sprite.available:
            jet_sz = int(min(w, h) * (0.18 + 0.14 * min(self._feed, 1.3)))
            self._fire_sprite.stamp(
                out,
                mx + aim_x * 12.0,
                my + 4.0,
                jet_sz,
                angle_deg=(now * 480.0) % 360.0,
                intensity=0.88,
            )

        # Özel assets/vfx/katon.mp4 varsa doğrudan bindir
        if self._custom_vfx.playing:
            vfx_w = int(w * (0.50 + 0.28 * min(self._feed, 1.3)))
            self._custom_vfx.overlay_at(out, mx + aim_x * 45.0, my + h * 0.03, vfx_w, intensity=1.0)

        # 3.5) Genişleyen anime ısı basınç / şok halkaları
        alive_rings = []
        ring_life = 0.42
        max_ring_r = min(w, h) * 0.36
        for rx0, ry0, rvx, rvy, born in self._shock_rings:
            age = now - born
            if age >= ring_life:
                continue
            alive_rings.append((rx0, ry0, rvx, rvy, born))
            prog = age / ring_life
            ease = 1.0 - (1.0 - prog) ** 2
            cx_r = int(rx0 + rvx * ease)
            cy_r = int(ry0 + rvy * ease)
            rad = max(6, int(10 + max_ring_r * ease))
            fade = (1.0 - prog) ** 1.35
            cv2.ellipse(out, (cx_r, cy_r), (rad, int(rad * 0.84)), 0, 0, 360, (int(28 * fade), int(150 * fade), int(255 * fade)), max(1, int(5 * fade)), cv2.LINE_AA)
            cv2.ellipse(out, (cx_r, cy_r), (rad, int(rad * 0.84)), 0, 0, 360, (int(200 * fade), int(245 * fade), int(255 * fade)), max(1, int(2 * fade)), cv2.LINE_AA)
        self._shock_rings = alive_rings

        # 4) Keskin uçuşan kor kıvılcımları
        alive_embers: list[_EmberSpark] = []
        for e in self._embers:
            age = now - e.born
            if age >= e.life:
                continue
            alive_embers.append(e)
            prog = age / e.life
            ex = e.x + e.vx * age + 14.0 * np.sin(age * 16.0 + e.size)
            ey = e.y + e.vy * age - 50.0 * (age ** 2)
            ex_prev = ex - e.vx * 0.026
            ey_prev = ey - (e.vy - 100.0 * age) * 0.026
            fade = 1.0 - prog
            col = (int(95 * fade), int(220 * fade), int(255 * fade))
            thick = max(1, int(e.size * (0.6 + e.vz * age) * fade))
            if 0 <= int(ex) < w and 0 <= int(ey) < h:
                cv2.line(out, (int(ex_prev), int(ey_prev)), (int(ex), int(ey)), col, thick, cv2.LINE_AA)
        self._embers = alive_embers

        return out

    def close(self) -> None:
        self._custom_vfx.stop()
        self._breath.close()
        self._audio.close()
        if self._owns_face_mesh and self._face_mesh is not None:
            self._face_mesh.close()
            self._face_mesh = None
