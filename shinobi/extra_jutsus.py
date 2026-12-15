"""Ekstra JJK & Naruto canlı kamera efektleri ve ses sentezleyicileri:

1. Hollow Purple (虚式・茈 — Gojo): Kırmızı (Aka) + Mavi (Ao) küreler çarpışır -> dev mor boşluk patlaması!
2. Black Flash (黒閃 — Kokusen): Yumrukta manga impact karesi + kızıl konturlu simsiyah şimşekler!
3. Shinra Tensei (神羅天征 — Pain): Tüm odayı dışa büken şeffaf yerçekimi hava şok dalgası!
"""

from __future__ import annotations

import time

import cv2
import numpy as np

from shinobi.anime_vfx import AdditiveSprite, find_vfx_image, load_custom_audio
from shinobi.effects import _generate_bolt_points
from shinobi.rasengan import RasenganEffect

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None


# ---------------------------------------------------------------------------
# SES SENTEZLEYİCİLERİ
# ---------------------------------------------------------------------------


def _synth_hollow_purple(sr: int = 22050, dur: float = 2.6) -> np.ndarray:
    """Aka+Ao çarpışma tınısı (0..0.65s) -> devasa mor boşluk bas patlaması (0.65..2.6s)."""
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(404)

    # 1) Birleşme yükselmesi (0 -> 0.65 sn)
    merge_mask = (t < 0.65).astype(np.float32)
    f_rise = 240.0 + 1100.0 * (np.clip(t / 0.65, 0.0, 1.0) ** 1.8)
    rise = np.sin(2.0 * np.pi * np.cumsum(f_rise) / sr) * merge_mask * (t / 0.65) * 0.45

    # 2) Mor boşluk patlaması (t >= 0.62 sn)
    tb = np.maximum(0.0, t - 0.62)
    blast_mask = (t >= 0.62).astype(np.float32)
    f_sub = 30.0 + 95.0 * np.exp(-tb * 4.2)
    sub = np.sin(2.0 * np.pi * np.cumsum(f_sub) / sr) * np.exp(-tb * 1.4) * blast_mask * 0.75
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(11, dtype=np.float32) / 11.0
    void_roar = np.convolve(white, k, mode="same") * (1.0 - np.exp(-tb * 28.0)) * np.exp(-tb * 1.5) * blast_mask * 1.15
    shimmer = np.sin(2.0 * np.pi * 660.0 * tb + 4.0 * np.sin(2.0 * np.pi * 19.0 * tb)) * np.exp(-tb * 2.1) * blast_mask * 0.22

    return np.clip(np.tanh((rise + sub + void_roar + shimmer) * 1.2) * 0.88, -0.95, 0.95).astype(np.float32)


def _synth_black_flash(sr: int = 22050, dur: float = 0.85) -> np.ndarray:
    """Black Flash (黒閃): Keskin uzay kırılması şimşeği + aşırı tok bas patlaması."""
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(505)

    # Keskin çatlama + derin bas darbesi
    f_drop = 28.0 + 180.0 * np.exp(-t * 16.0)
    punch = np.tanh(2.5 * np.sin(2.0 * np.pi * np.cumsum(f_drop) / sr)) * np.exp(-t * 4.5) * 0.80
    crack = rng.normal(0.0, 1.0, size=n).astype(np.float32) * np.exp(-t * 9.0) * 0.72
    zap = np.sin(2.0 * np.pi * (1800.0 * np.exp(-t * 10.0) + 320.0) * t) * np.exp(-t * 8.0) * 0.30
    return np.clip(punch + crack + zap, -0.95, 0.95).astype(np.float32)


def _synth_shinra_tensei(sr: int = 22050, dur: float = 1.25) -> np.ndarray:
    """Pain Shinra Tensei: Ağır yerçekimi vakum çekişi -> tüm odayı sarsan itme dalgası!"""
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(606)

    f_grav = 26.0 + 130.0 * np.exp(-t * 6.5)
    bass = np.sin(2.0 * np.pi * np.cumsum(f_grav) / sr) * np.exp(-t * 2.6) * 0.82
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(17, dtype=np.float32) / 17.0
    push = np.convolve(white, k, mode="same") * (1.0 - np.exp(-t * 35.0)) * np.exp(-t * 3.0) * 1.4
    return np.clip(np.tanh((bass + push) * 1.25) * 0.88, -0.95, 0.95).astype(np.float32)


def _synth_water_dragon(sr: int = 22050, dur: float = 1.6) -> np.ndarray:
    """Suiton: Gürleyen su dalgası / şelale patlaması."""
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(707)
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(13, dtype=np.float32) / 13.0
    rush = np.convolve(white, k, mode="same")
    env = (1.0 - np.exp(-t * 10.0)) * np.exp(-t * 1.6) * (0.8 + 0.2 * np.sin(2.0 * np.pi * 6.0 * t))
    return np.clip(rush * env * 1.6, -0.9, 0.9).astype(np.float32)


_PURPLE_AUDIO = load_custom_audio("hollow_purple")
if _PURPLE_AUDIO is None:
    _PURPLE_AUDIO = _synth_hollow_purple()

_BLACK_FLASH_AUDIO = load_custom_audio("black_flash")
if _BLACK_FLASH_AUDIO is None:
    _BLACK_FLASH_AUDIO = _synth_black_flash()

_SHINRA_AUDIO = load_custom_audio("shinra_tensei")
if _SHINRA_AUDIO is None:
    _SHINRA_AUDIO = _synth_shinra_tensei()

_SUITON_AUDIO = load_custom_audio("suiton")
if _SUITON_AUDIO is None:
    _SUITON_AUDIO = _synth_water_dragon()


def _play(buf: np.ndarray) -> None:
    if sd is None:
        return
    try:
        sd.play(buf, samplerate=22050, blocking=False)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# CANLI KAMERA EFEKTLERİ
# ---------------------------------------------------------------------------


class ExtraJutsuEffects:
    """Hollow Purple, Black Flash ve Shinra Tensei canlı kamera efektlerini tek çatıda yönetir."""

    def __init__(self) -> None:
        self._rng = np.random.default_rng()
        self._purple_sprite = AdditiveSprite(find_vfx_image("hollow_purple_sprite"), base_size=400, num_angles=24)

        # Aktif efekt durumu: None | "hollow_purple" | "black_flash" | "shinra_tensei"
        self.active_name: str | None = None
        self._started_at: float = 0.0
        self._duration: float = 0.0
        self._origin: tuple[float, float] = (0.5, 0.5)
        self._last_trigger: float = -10.0

    @property
    def is_rendering(self) -> bool:
        return self.active_name is not None

    def cancel(self) -> None:
        self.active_name = None

    def _hand_center(self, left_lm: np.ndarray | None, right_lm: np.ndarray | None) -> tuple[float, float]:
        pts = []
        if left_lm is not None:
            pts.append(left_lm[[0, 5, 9, 13]].mean(axis=0)[:2])
        if right_lm is not None:
            pts.append(right_lm[[0, 5, 9, 13]].mean(axis=0)[:2])
        if not pts:
            return (0.5, 0.5)
        m = np.mean(pts, axis=0)
        return (float(np.clip(m[0], 0.12, 0.88)), float(np.clip(m[1], 0.14, 0.86)))

    def trigger(
        self,
        kind: str,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        now: float | None = None,
    ) -> bool:
        now = time.monotonic() if now is None else now
        if (now - self._last_trigger) < 0.85:
            return False
        self._last_trigger = now
        self.active_name = kind
        self._started_at = now
        self._origin = self._hand_center(left_lm, right_lm)

        if kind == "hollow_purple":
            self._duration = 2.65
            _play(_PURPLE_AUDIO)
            print("🟣 [HOLLOW PURPLE!] 虚式・茈 — Aka + Ao birlesti!")
        elif kind == "black_flash":
            self._duration = 1.05
            _play(_BLACK_FLASH_AUDIO)
            print("⚫🔴 [BLACK FLASH!] 黒閃 — Uzay kirilmasi!")
        elif kind == "shinra_tensei":
            self._duration = 1.15
            _play(_SHINRA_AUDIO)
            print("💫 [SHINRA TENSEI!] 神羅天征 — Yuce Itme!")
        return True

    def apply(
        self,
        bgr_frame: np.ndarray,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        now: float | None = None,
    ) -> np.ndarray:
        now = time.monotonic() if now is None else now
        if self.active_name is None:
            return bgr_frame

        elapsed = now - self._started_at
        if elapsed >= self._duration:
            self.active_name = None
            return bgr_frame

        out = bgr_frame.copy()
        h, w = out.shape[:2]
        # İlk anlarda eli yumuşak takip et
        if elapsed < 0.70 and (left_lm is not None or right_lm is not None):
            nx, ny = self._hand_center(left_lm, right_lm)
            ox, oy = self._origin
            self._origin = (ox * 0.6 + nx * 0.4, oy * 0.6 + ny * 0.4)

        cx, cy = self._origin[0] * w, self._origin[1] * h

        if self.active_name == "hollow_purple":
            self._render_hollow_purple(out, cx, cy, elapsed, now)
        elif self.active_name == "black_flash":
            self._render_black_flash(out, cx, cy, elapsed, now)
        elif self.active_name == "shinra_tensei":
            self._render_shinra_tensei(out, cx, cy, elapsed, now)

        return out

    def _render_hollow_purple(self, out: np.ndarray, cx: float, cy: float, elapsed: float, now: float) -> None:
        h, w = out.shape[:2]
        min_d = min(w, h)

        # Aşama 1 (0.00 - 0.65 sn): Kırmızı (Aka) ve Mavi (Ao) küreler dönerek ortada çarpışır!
        if elapsed < 0.65:
            p = elapsed / 0.65
            ease = 1.0 - (1.0 - p) ** 2
            sep = min_d * 0.34 * (1.0 - ease)
            ang = p * 4.2
            rx, ry = cx + np.cos(ang) * sep, cy + np.sin(ang) * sep * 0.55
            bx, by = cx - np.cos(ang) * sep, cy - np.sin(ang) * sep * 0.55

            s = 0.25
            sw, sh = max(1, int(w * s)), max(1, int(h * s))
            gl = np.zeros((sh, sw, 3), dtype=np.uint8)
            r_orb = max(5, int(min_d * (0.09 + 0.05 * p) * s))
            cv2.circle(gl, (int(rx * s), int(ry * s)), int(r_orb * 2.2), (25, 30, 255), -1)   # Aka (Red)
            cv2.circle(gl, (int(bx * s), int(by * s)), int(r_orb * 2.2), (255, 165, 30), -1)  # Ao (Blue)
            gl = cv2.GaussianBlur(gl, (0, 0), sigmaX=8.0)
            cv2.addWeighted(out, 1.0, cv2.resize(gl, (w, h)), 0.85, 0, dst=out)

            cv2.circle(out, (int(rx), int(ry)), max(8, int(min_d * 0.055)), (190, 195, 255), -1, cv2.LINE_AA)
            cv2.circle(out, (int(bx), int(by)), max(8, int(min_d * 0.055)), (255, 235, 190), -1, cv2.LINE_AA)
            return

        # Aşama 2 (0.65 - 2.65 sn): DEVASA HOLLOW PURPLE BOŞLUK KÜRESİ!
        t2 = elapsed - 0.65
        dur2 = self._duration - 0.65
        prog = t2 / max(dur2, 0.01)
        grow = min(1.0, t2 / 0.30)
        fade = 1.0 if prog < 0.72 else max(0.0, 1.0 - (prog - 0.72) / 0.28)
        rad = min_d * (0.28 + 0.32 * grow + 0.25 * (prog ** 2))

        # Boşluk küresi arkasındaki pikselleri yerçekimi merceği gibi bük!
        RasenganEffect._apply_air_refraction(out, cx, cy, rad * 0.85, strength=0.85 * fade, swirl_phase=now * 16.0)

        # Oda pozlamasını düşürüp mor boşluk parlaması yay
        s = 0.25
        sw, sh = max(1, int(w * s)), max(1, int(h * s))
        gl = np.zeros((sh, sw, 3), dtype=np.uint8)
        cv2.circle(gl, (int(cx * s), int(cy * s)), max(8, int(rad * 1.45 * s)), (210, 35, 155), -1)
        cv2.circle(gl, (int(cx * s), int(cy * s)), max(4, int(rad * 0.75 * s)), (255, 130, 235), -1)
        gl = cv2.GaussianBlur(gl, (0, 0), sigmaX=12.0)
        cv2.addWeighted(out, 0.82, cv2.resize(gl, (w, h)), 0.90 * fade, 0, dst=out)

        if self._purple_sprite.available:
            sz1 = int(rad * 2.55)
            sz2 = int(rad * 1.85)
            self._purple_sprite.stamp(out, cx, cy, sz1, angle_deg=(now * 440.0) % 360.0, intensity=0.98 * fade)
            self._purple_sprite.stamp(out, cx, cy, sz2, angle_deg=(-now * 580.0) % 360.0, intensity=0.80 * fade, flip_x=True)

        # Mor-beyaz boşluk şimşekleri
        for _ in range(7):
            ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
            bl = rad * float(self._rng.uniform(0.85, 1.55))
            pts = _generate_bolt_points((cx, cy), (cx + np.cos(ang) * bl, cy + np.sin(ang) * bl), self._rng, segments=6, jitter=0.30)
            cv2.polylines(out, [pts], False, (int(240 * fade), int(65 * fade), int(215 * fade)), 4, cv2.LINE_AA)
            cv2.polylines(out, [pts], False, (int(255 * fade), int(235 * fade), int(255 * fade)), 1, cv2.LINE_AA)

        # Çarpışma anı beyaz-mor flaş
        if t2 < 0.16:
            fk = 1.0 - t2 / 0.16
            cv2.add(out, (int(130 * fk), int(45 * fk), int(125 * fk), 0), dst=out)

    def _render_black_flash(self, out: np.ndarray, cx: float, cy: float, elapsed: float, now: float) -> None:
        h, w = out.shape[:2]
        prog = elapsed / max(self._duration, 0.01)
        fade = (1.0 - prog) ** 1.1
        rad = min(w, h) * (0.28 + 0.38 * (prog ** 0.5))

        # İlk 0.14 sn: İkonik JJK yüksek kontrastlı siyah-beyaz-kızıl manga darbe karesi!
        if elapsed < 0.14:
            gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
            _, bw = cv2.threshold(gray, 105, 255, cv2.THRESH_BINARY)
            inv_bw = 255 - bw
            manga = cv2.merge([inv_bw // 8, inv_bw // 8, np.maximum(inv_bw // 4, bw)])
            k = 1.0 - elapsed / 0.14
            out[:] = cv2.addWeighted(out, 1.0 - 0.72 * k, manga, 0.72 * k, 0)

        # Kızıl şok kırılması
        RasenganEffect._apply_air_refraction(out, cx, cy, rad * 0.9, strength=0.95 * fade, swirl_phase=now * 24.0, ring_only=True)

        # İKONİK BLACK FLASH ŞİMŞEKLERİ: KIZIL KONTURLU SİMSİYAH ÇATALLI ŞİMŞEKLER!
        for _ in range(14):
            ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
            bl = rad * float(self._rng.uniform(0.75, 1.95))
            pts = _generate_bolt_points((cx, cy), (cx + np.cos(ang) * bl, cy + np.sin(ang) * bl), self._rng, segments=7, jitter=0.35)
            # Dış parlak kızıl alevli kontur -> iç saf ZİFİRİ SİYAH çekirdek!
            cv2.polylines(out, [pts], False, (int(18 * fade), int(24 * fade), int(255 * fade)), 11, cv2.LINE_AA)
            cv2.polylines(out, [pts], False, (int(110 * fade), int(125 * fade), int(255 * fade)), 7, cv2.LINE_AA)
            cv2.polylines(out, [pts], False, (4, 4, 8), 4, cv2.LINE_AA)

        # Merkez siyah-kızıl kırılma noktası
        cv2.circle(out, (int(cx), int(cy)), max(10, int(rad * 0.22 * fade)), (20, 28, 255), -1, cv2.LINE_AA)
        cv2.circle(out, (int(cx), int(cy)), max(6, int(rad * 0.14 * fade)), (5, 4, 10), -1, cv2.LINE_AA)

    def _render_shinra_tensei(self, out: np.ndarray, cx: float, cy: float, elapsed: float, now: float) -> None:
        h, w = out.shape[:2]
        prog = elapsed / max(self._duration, 0.01)
        ease = 1.0 - (1.0 - prog) ** 2.3
        fade = (1.0 - prog) ** 1.15
        wave_r = min(w, h) * (0.12 + 0.95 * ease)

        # Çift genişleyen şeffaf yerçekimi hava kırılması dalgası (tüm odayı dışa iter!)
        RasenganEffect._apply_air_refraction(out, cx, cy, wave_r, strength=1.45 * fade, swirl_phase=now * 10.0, ring_only=True)
        if prog > 0.15:
            RasenganEffect._apply_air_refraction(out, cx, cy, wave_r * 0.65, strength=0.95 * fade, swirl_phase=now * 10.0, ring_only=True)

        # Şeffaf beyaz-gümüş basınç halkası parıltısı
        cv2.circle(out, (int(cx), int(cy)), max(8, int(wave_r)), (int(235 * fade), int(225 * fade), int(215 * fade)), max(1, int(5 * fade)), cv2.LINE_AA)
        if elapsed < 0.14:
            fk = 1.0 - elapsed / 0.14
            cv2.add(out, (int(85 * fk), int(85 * fk), int(90 * fk), 0), dst=out)
