"""Naruto — Rasengan (螺旋丸): Avuç içinde dönen rüzgar-çakra küresi, Oodama büyümesi ve patlama şok dalgası.

Aşamalar:
1. Sıkıştırma (0.00 - 0.42 sn): Çevreden avucuna doğru spiral şeklinde toplanan rüzgar şeritleri + yükselen türbin sesi.
2. Canlı Rasengan: Avucunun üzerinde ters yönlü hızla dönen 2 katmanlı anime Rasengan küresi,
   3D dönen rüzgar kabuk halkaları ve avucuna/yüzüne vuran parlak gök mavisi ışık.
   Elini kameraya yaklaştırdıkça Oodama Rasengan gibi büyür!
3. Patlatma: Elini yumruk yapıp kapattığında (veya R tuşuyla) mavi-beyaz şok dalgası + patlama sesiyle infilak eder.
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
from shinobi.effects import compute_hand_openness

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None


# ---------------------------------------------------------------------------
# RASENGAN SES SENTEZLEYİCİSİ (Dönen Rüzgar Türbini + Şarj + Patlama)
# ---------------------------------------------------------------------------


def _synthesize_rasengan_loop(sample_rate: int = 22050, duration: float = 2.4) -> np.ndarray:
    """Rasengan'ın ikonik hızla dönen rüzgar-çakra türbini uğultusu."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(777)

    # 1) Hızlı dönen çakra türbini harmonikleri (yoğun vibrato + dönme modülasyonu)
    spin_mod = 0.72 + 0.28 * np.sin(2.0 * np.pi * 14.5 * t)
    f_wobble = 1.0 + 0.035 * np.sin(2.0 * np.pi * 11.0 * t)
    turbine = (
        0.24 * np.sin(2.0 * np.pi * 210.0 * t * f_wobble)
        + 0.20 * np.sin(2.0 * np.pi * 420.0 * t * f_wobble)
        + 0.14 * np.sin(2.0 * np.pi * 845.0 * t * f_wobble)
        + 0.08 * np.sin(2.0 * np.pi * 1270.0 * t)
    ) * spin_mod

    # 2) Girdaplı yüksek basınç rüzgar hışırtısı (bant geçiren gürültü)
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k_lo = np.ones(19, dtype=np.float32) / 19.0
    k_hi = np.ones(5, dtype=np.float32) / 5.0
    wind_band = np.convolve(white, k_hi, mode="same") - np.convolve(white, k_lo, mode="same")
    swirl_env = 0.68 + 0.32 * np.sin(2.0 * np.pi * 7.5 * t) + 0.16 * np.sin(2.0 * np.pi * 17.0 * t)
    wind = wind_band * swirl_env * 1.15

    mix = np.tanh((turbine + wind) * 1.15).astype(np.float32) * 0.72
    xf = int(0.08 * sample_rate)
    ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)
    mix[:xf] = mix[:xf] * ramp + mix[-xf:] * (1.0 - ramp)
    return mix[:-xf].copy()


def _synthesize_rasengan_charge(sample_rate: int = 22050, duration: float = 0.48) -> np.ndarray:
    """Rasengan oluşurken yükselen rüzgar-çakra sıkışma ('VWWWOOOOSH!') sesi."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(778)

    f_up = 180.0 + 820.0 * (t / duration) ** 1.4
    whine = np.sin(2.0 * np.pi * np.cumsum(f_up) / sample_rate) * (t / duration) * 0.45
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(7, dtype=np.float32) / 7.0
    whoosh = np.convolve(white, k, mode="same") * np.sin(np.pi * t / duration) * 0.85
    return np.clip(whine + whoosh, -0.92, 0.92).astype(np.float32)


def _synthesize_rasengan_boom(sample_rate: int = 22050, duration: float = 0.55) -> np.ndarray:
    """Rasengan patladığındaki güçlü hava şok dalgası ('KABOOOM-VSHH!')."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(779)

    f_drop = 32.0 + 115.0 * np.exp(-t * 9.5)
    boom = np.sin(2.0 * np.pi * np.cumsum(f_drop) / sample_rate) * np.exp(-t * 5.2) * 0.72
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(9, dtype=np.float32) / 9.0
    blast = np.convolve(white, k, mode="same") * (1.0 - np.exp(-t * 45.0)) * np.exp(-t * 5.5) * 1.15
    return np.clip(boom + blast, -0.95, 0.95).astype(np.float32)


_CUSTOM_RASENGAN = load_custom_audio("rasengan")
_RASENGAN_LOOP = _CUSTOM_RASENGAN if _CUSTOM_RASENGAN is not None else _synthesize_rasengan_loop()
_RASENGAN_CHARGE = _synthesize_rasengan_charge()
_RASENGAN_BOOM = _synthesize_rasengan_boom()


class RasenganAudioPlayer:
    """Rasengan rüzgar türbini sesini sürekli çalar ve patlamada şok dalgası vurur."""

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
                loop_len = len(_RASENGAN_LOOP)
                end = self._loop_pos + frames
                if end <= loop_len:
                    buf += _RASENGAN_LOOP[self._loop_pos : end]
                    self._loop_pos = end % loop_len
                else:
                    first = loop_len - self._loop_pos
                    buf[:first] += _RASENGAN_LOOP[self._loop_pos :]
                    rem = frames - first
                    buf[first:] += _RASENGAN_LOOP[:rem]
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
            self._oneshot = _RASENGAN_CHARGE
            self._oneshot_pos = 0

    def detonate(self) -> None:
        with self._lock:
            was = self._playing
            self._playing = False
            if was:
                self._oneshot = _RASENGAN_BOOM
                self._oneshot_pos = 0

    def stop_silent(self) -> None:
        with self._lock:
            self._playing = False
            self._oneshot = None

    def close(self) -> None:
        self.stop_silent()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None


@dataclass
class _WindStreak:
    angle: float
    dist: float
    speed: float
    born: float
    life: float


class RasenganEffect:
    """Avuç içinde dönen anime Rasengan efekti + Oodama büyümesi + yumrukla patlatma."""

    def __init__(
        self,
        max_duration_sec: float = 18.0,
        toggle_cooldown_sec: float = 1.6,
        detonate_close_thresh: float = 1.24,
        detonate_close_frames: int = 4,
    ) -> None:
        self.max_duration_sec = max_duration_sec
        self.toggle_cooldown_sec = toggle_cooldown_sec
        self.detonate_close_thresh = detonate_close_thresh
        self.detonate_close_frames = detonate_close_frames

        self.active: bool = False
        self._activated_at: float = 0.0
        self._expires_at: float = 0.0
        self._last_toggle_at: float = -10.0
        self._close_streak: int = 0

        # Patlama şok dalgası animasyonu
        self._boom_at: float = 0.0
        self._boom_until: float = 0.0
        self._boom_center: tuple[float, float] = (320.0, 260.0)
        self._boom_radius: float = 80.0

        self._last_center: tuple[float, float] = (380.0, 280.0)
        self._prev_center: tuple[float, float] | None = None
        self._last_radius: float = 65.0
        self._last_shape: tuple[int, int] = (480, 640)
        self._streaks: list[_WindStreak] = []

        self._rng = np.random.default_rng()
        self._audio = RasenganAudioPlayer()
        real_path = find_vfx_image("rasengan_real_sprite") or find_vfx_image("rasengan_orb_sprite")
        self._orb_sprite = AdditiveSprite(real_path, base_size=384, num_angles=24)
        self._custom_vfx = VideoOverlayPlayer(find_custom_vfx_video("rasengan"), loop=True)

    @property
    def is_active(self) -> bool:
        return self.active

    @property
    def is_rendering(self) -> bool:
        return self.active or time.monotonic() < self._boom_until

    @property
    def focus_norm(self) -> tuple[float, float]:
        h, w = self._last_shape
        return (
            float(np.clip(self._last_center[0] / max(w, 1), 0.1, 0.9)),
            float(np.clip(self._last_center[1] / max(h, 1), 0.1, 0.9)),
        )

    def trigger(self, now: float | None = None, force_toggle: bool = False) -> bool:
        """Rasengan'ı başlatır (veya açıksa şok dalgasıyla patlatıp kapatır)."""
        now = time.monotonic() if now is None else now
        if not force_toggle and (now - self._last_toggle_at) < self.toggle_cooldown_sec:
            return self.active

        self._last_toggle_at = now
        if not self.active:
            self.active = True
            self._activated_at = now
            self._expires_at = now + self.max_duration_sec
            self._close_streak = 0
            self._streaks.clear()
            self._audio.start()
            if self._custom_vfx.available:
                self._custom_vfx.start()
            print("🌀 [RASENGAN!] 螺旋丸 — Avucunda donuyor (yumruk yapinca patlar)!")
        else:
            self.detonate(now=now)
        return self.active

    def detonate(self, now: float | None = None) -> None:
        if not self.active:
            return
        now = time.monotonic() if now is None else now
        self.active = False
        self._boom_at = now
        self._boom_until = now + 0.48
        self._boom_center = self._last_center
        self._boom_radius = self._last_radius
        self._audio.detonate()
        self._custom_vfx.stop()
        print("💥 [RASENGAN PATLADI!]")

    def cancel(self) -> None:
        self.active = False
        self._boom_until = 0.0
        self._audio.stop_silent()
        self._custom_vfx.stop()

    def _select_palm_hand(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
    ) -> np.ndarray | None:
        """Rasengan için avuç içi elini seçer (ayna modunda gerçek sağ el = left_lm öncelikli)."""
        if left_lm is not None and right_lm is not None:
            # İki el de açıksa gerçek sağ eli (ekranın sağındaki, büyük x) tercih et
            return left_lm if float(left_lm[0, 0]) >= float(right_lm[0, 0]) else right_lm
        return left_lm if left_lm is not None else right_lm

    def update(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        frame_shape: tuple[int, int, int],
        now: float | None = None,
    ) -> bool:
        """Avuç konumunu ve boyutunu takip eder; yumruk yapıldığında patlatır. Patlama anında True döner."""
        now = time.monotonic() if now is None else now
        h, w = frame_shape[:2]
        self._last_shape = (h, w)

        if not self.active:
            return False

        if now >= self._expires_at:
            self.detonate(now=now)
            return True

        hand = self._select_palm_hand(left_lm, right_lm)
        if hand is not None:
            palm_pts = hand[[0, 5, 9, 13, 17]]
            px = float(palm_pts[:, 0].mean() * w)
            py = float(palm_pts[:, 1].mean() * h)
            palm_px = float(np.hypot((hand[9, 0] - hand[0, 0]) * w, (hand[9, 1] - hand[0, 1]) * h))

            # Rasengan avucun hemen üstünde havada süzülür!
            target_c = (px, py - palm_px * 0.48)
            self._prev_center = self._last_center
            ox, oy = self._last_center
            self._last_center = (ox * 0.35 + target_c[0] * 0.65, oy * 0.35 + target_c[1] * 0.65)
            # Kameraya yaklaştıkça Oodama Rasengan'a büyür!
            target_r = float(np.clip(palm_px * 0.98, 44.0, 175.0))
            self._last_radius = self._last_radius * 0.65 + target_r * 0.35

            # Açılıştan 0.9 sn sonra elini sıkı yumruk yaparsan patlat!
            elapsed = now - self._activated_at
            if elapsed >= 0.90:
                openness = compute_hand_openness(hand)
                if openness <= self.detonate_close_thresh:
                    self._close_streak += 1
                    if self._close_streak >= self.detonate_close_frames:
                        self.detonate(now=now)
                        return True
                else:
                    self._close_streak = 0

        return False

    @staticmethod
    def _apply_air_refraction(
        frame: np.ndarray,
        cx: float,
        cy: float,
        radius: float,
        strength: float,
        swirl_phase: float,
        ring_only: bool = False,
    ) -> None:
        """Rasengan çevresindeki gerçek oda/el piksellerini dönen basınçlı hava merceği gibi büker."""
        h, w = frame.shape[:2]
        roi_r = int(round(radius * (1.35 if ring_only else 1.55)))
        x1 = max(0, int(cx - roi_r))
        y1 = max(0, int(cy - roi_r))
        x2 = min(w, int(cx + roi_r))
        y2 = min(h, int(cy + roi_r))
        rw, rh = x2 - x1, y2 - y1
        if rw < 16 or rh < 16:
            return

        roi = frame[y1:y2, x1:x2]
        gy, gx = np.mgrid[0:rh, 0:rw].astype(np.float32)
        lcx, lcy = cx - x1, cy - y1
        dx = gx - lcx
        dy = gy - lcy
        dist = np.hypot(dx, dy) + 1e-4
        r_norm = dist / max(radius, 1.0)

        if ring_only:
            # Patlama anında genişleyen gerçek şeffaf hava şok dalgası kırılması!
            band = np.exp(-((r_norm - 1.0) / 0.16) ** 2)
            radial_push = band * strength * 16.0
            map_x = gx - (dx / dist) * radial_push
            map_y = gy - (dy / dist) * radial_push
            warped = cv2.remap(roi, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            # İnce kromatik sapma (R ve B kanallarında hafif mercek kayması)
            warped_r = cv2.remap(roi[:, :, 2], map_x + band * 2.5, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            warped_b = cv2.remap(roi[:, :, 0], map_x - band * 2.5, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            warped[:, :, 2] = warped_r
            warped[:, :, 0] = warped_b
            roi[:] = warped
            return

        # Dönen sıkışmış hava merceği: küre içinde burgu + kenarda dışa optik bükülme
        falloff = np.exp(-(r_norm ** 2) * 1.15)
        ripple = 1.0 + 0.18 * np.sin(r_norm * 14.0 - swirl_phase)
        swirl_ang = falloff * strength * 0.62 * ripple
        bulge = falloff * strength * 0.22

        cos_a = np.cos(swirl_ang)
        sin_a = np.sin(swirl_ang)
        # Merkez etrafında hafif mercek büyümesi + dönen hava girdabı
        nx = (dx * (1.0 - bulge)) * cos_a - (dy * (1.0 - bulge)) * sin_a
        ny = (dx * (1.0 - bulge)) * sin_a + (dy * (1.0 - bulge)) * cos_a

        map_x = (lcx + nx).astype(np.float32)
        map_y = (lcy + ny).astype(np.float32)
        warped = cv2.remap(roi, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        # Kenar kırılmasında ince sinematik kromatik ayrışma
        edge = np.clip(falloff * (1.0 - falloff) * 4.0, 0.0, 1.0)
        if strength > 0.25:
            warped[:, :, 2] = cv2.remap(
                roi[:, :, 2], (map_x + edge * 2.2).astype(np.float32), map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT
            )
            warped[:, :, 0] = cv2.remap(
                roi[:, :, 0], (map_x - edge * 2.2).astype(np.float32), map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT
            )
        roi[:] = warped

    @staticmethod
    def _apply_inverse_square_light(
        frame: np.ndarray,
        cx: float,
        cy: float,
        radius: float,
        intensity: float,
    ) -> None:
        """Gerçek kamera pozlama düşüşü + ters-kare yasalı mavi ışık yayılımı (el & yüz aydınlanır)."""
        h, w = frame.shape[:2]
        s = 0.25
        sw, sh = max(1, int(w * s)), max(1, int(h * s))
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        dist2 = ((xx - cx * s) ** 2 + (yy - cy * s) ** 2) / max((radius * s * 1.45) ** 2, 1.0)

        # 1) Kamera pozlama tepkisi: uzaktaki oda hafifçe kararır, enerji çok daha parlak algılanır
        light_falloff = 1.0 / (1.0 + dist2 * 0.72)
        exp_small = np.clip(1.0 - 0.24 * intensity * (1.0 - light_falloff), 0.72, 1.0).astype(np.float32)
        exp_full = cv2.resize(exp_small, (w, h), interpolation=cv2.INTER_LINEAR)
        black = np.zeros_like(frame)
        frame[:] = cv2.blendLinear(frame, black, exp_full, 1.0 - exp_full)

        # 2) Yakın cilt/el/yüz yüzeylerine yumuşak mavi-camgöbeği ışık yansıması (spill light)
        spill_s = np.zeros((sh, sw, 3), dtype=np.uint8)
        f_spill = np.clip(light_falloff * intensity, 0.0, 1.0)
        spill_s[:, :, 0] = np.clip(f_spill * 215.0, 0, 255).astype(np.uint8)  # B
        spill_s[:, :, 1] = np.clip(f_spill * 145.0, 0, 255).astype(np.uint8)  # G
        spill_s[:, :, 2] = np.clip(f_spill * 45.0, 0, 255).astype(np.uint8)   # R
        spill_full = cv2.resize(spill_s, (w, h), interpolation=cv2.INTER_LINEAR)
        cv2.addWeighted(frame, 1.0, spill_full, 0.58, 0, dst=frame)

    @staticmethod
    def _apply_anamorphic_flare(frame: np.ndarray, cx: float, cy: float, radius: float, intensity: float) -> None:
        """Sinematik yatay anamorfik lens parlaması (gerçek kamera merceği hissi)."""
        h, w = frame.shape[:2]
        s = 0.25
        sw, sh = max(1, int(w * s)), max(1, int(h * s))
        fl = np.zeros((sh, sw, 3), dtype=np.uint8)
        scx, scy = int(cx * s), int(cy * s)
        half_w = max(14, int(radius * 2.8 * s))
        cv2.line(fl, (scx - half_w, scy), (scx + half_w, scy), (255, 195, 70), max(1, int(radius * 0.08 * s)), cv2.LINE_AA)
        cv2.line(fl, (scx - half_w // 2, scy), (scx + half_w // 2, scy), (255, 245, 220), 1, cv2.LINE_AA)
        fl = cv2.GaussianBlur(fl, (0, 0), sigmaX=max(4.0, half_w * 0.22), sigmaY=1.8)
        fl_full = cv2.resize(fl, (w, h), interpolation=cv2.INTER_LINEAR)
        cv2.addWeighted(frame, 1.0, fl_full, float(np.clip(intensity * 0.65, 0.0, 0.75)), 0, dst=frame)

    def apply(self, bgr_frame: np.ndarray, now: float | None = None) -> np.ndarray:
        now = time.monotonic() if now is None else now
        if not self.is_rendering:
            return bgr_frame

        out = bgr_frame.copy()
        h, w = out.shape[:2]

        # --- PATLAMA: ŞEFFAF HAVA ŞOK DALGASI KIRILMASI + VOLUMETRİK PATLAMA ---
        if not self.active and now < self._boom_until:
            prog = (now - self._boom_at) / max(self._boom_until - self._boom_at, 0.01)
            ease = 1.0 - (1.0 - prog) ** 2.4
            fade = (1.0 - prog) ** 1.3
            bx, by = self._boom_center
            wave_r = self._boom_radius * 0.6 + min(w, h) * 0.75 * ease

            # Gerçek hava basıncı şok dalgası pikselleri dışa doğru kırar!
            self._apply_air_refraction(out, bx, by, wave_r, strength=fade * 1.1, swirl_phase=now * 20.0, ring_only=True)
            self._apply_inverse_square_light(out, bx, by, wave_r * 0.55, intensity=fade * 0.9)

            if self._orb_sprite.available and prog < 0.70:
                sz_b = int(self._boom_radius * (2.5 + 5.8 * ease))
                self._orb_sprite.stamp(out, bx, by, sz_b, angle_deg=(now * 620.0) % 360.0, intensity=fade * 0.95)
            self._apply_anamorphic_flare(out, bx, by, self._boom_radius * (1.2 + ease), intensity=fade)

            if prog < 0.20:
                fk = 1.0 - prog / 0.20
                cv2.add(out, (int(95 * fk), int(75 * fk), int(30 * fk), 0), dst=out)
            return out

        cx, cy = self._last_center
        radius = self._last_radius
        elapsed = max(0.0, now - self._activated_at)
        charge_k = float(np.clip(elapsed / 0.42, 0.18, 1.0))
        pulse = 0.95 + 0.08 * float(np.sin(now * 24.0))

        # 1) GERÇEK HAVA KIRILMASI: Rasengan'ın arkasındaki oda & el pikselleri dönerek bükülür!
        self._apply_air_refraction(
            out,
            cx,
            cy,
            radius * 1.15 * charge_k,
            strength=0.95 * charge_k,
            swirl_phase=now * 18.0,
            ring_only=False,
        )

        # 2) GERÇEK KAMERA POZLAMA DÜŞÜŞÜ + EL/YÜZ MAVİ IŞIK YANSIMASI (Ters-Kare Yasası)
        self._apply_inverse_square_light(out, cx, cy, radius * charge_k, intensity=0.95 * charge_k * pulse)

        # 3) FOTOGERÇEKÇİ VOLUMETRİK RASENGAN (Çizgi film halkaları yok, 2 ters dönen katman!)
        if self._orb_sprite.available:
            ang_cw = (now * 520.0) % 360.0
            ang_ccw = (-now * 690.0) % 360.0
            sz_outer = int(radius * (2.55 + 0.10 * float(np.sin(now * 20.0))) * charge_k)
            sz_inner = int(radius * (1.72 + 0.08 * float(np.cos(now * 27.0))) * charge_k)
            self._orb_sprite.stamp(out, cx, cy, sz_outer, angle_deg=ang_cw, intensity=0.90 * charge_k, flip_x=False)
            self._orb_sprite.stamp(out, cx, cy, sz_inner, angle_deg=ang_ccw, intensity=0.72 * charge_k, flip_x=True)

        # 4) Özel video varsa ekle
        if self._custom_vfx.playing:
            self._custom_vfx.overlay_at(out, cx, cy, int(radius * 2.9), intensity=1.0)

        # 5) Yumuşak akkor iç çekirdek + sinematik anamorfik lens parlaması!
        self._apply_anamorphic_flare(out, cx, cy, radius * charge_k, intensity=0.85 * charge_k * pulse)
        return out

    def close(self) -> None:
        self._custom_vfx.stop()
        self._audio.close()
