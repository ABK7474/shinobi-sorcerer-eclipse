"""Jujutsu Kaisen — Sinematik Domain Expansion efektleri (RTX 3060 GPU segmentasyon + 478 noktalı yüz).

1. Gojo Satoru — Infinite Void (領域展開・無量空処):
   - Yüksek detaylı kozmik kara delik / olay ufku arka planı + canlı 3D kafa paralaksı + akan yıldız ışıkları
   - 478 noktalı göz kapağına kırpılmış, göz kırpınca kapanan kristal buz mavisi Gojo Six Eyes (六眼)
   - Silüet etrafında güçlü kozmik geri ışık (rim light) + açılış negatif renk flaşı.

2. Ryomen Sukuna — Malevolent Shrine (領域展開・伏魔御廚子):
   - Yüksek detaylı kemikli/boynuzlu Malevolent Shrine arka planı + yerden yükselme & 3D kafa paralaksı
   - 478 3D yüz noktasına Multiply cilt karışımıyla işlenmiş Sukuna siyah lanet dövmeleri + 2. çift kızıl göz
   - Ekranı sürekli yaran Cleave & Dismantle (解・捌) kesik arkları + uçuşan kızıl korlar.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import cv2
import numpy as np

from shinobi.anime_vfx import find_custom_vfx_video, find_vfx_image, load_custom_audio
from shinobi.effects import PersonSegmenter
from shinobi.face_mesh import FaceMeshTracker, render_gojo_six_eyes, render_sukuna_face

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None


def _synthesize_infinite_void_sound(sample_rate: int = 22050, duration: float = 2.8) -> np.ndarray:
    """Gojo'nun Infinite Void açılışı: derin kozmik bas düşüşü + eterik kristal/boşluk tınısı."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)

    f_sub = 34.0 + 82.0 * np.exp(-t * 4.5)
    sub = np.sin(2.0 * np.pi * np.cumsum(f_sub) / sample_rate) * np.exp(-t * 1.1) * 0.55

    shimmer = np.zeros(n, dtype=np.float32)
    for freq, amp, decay in (
        (523.25, 0.16, 0.75),
        (659.25, 0.14, 0.80),
        (987.77, 0.12, 0.90),
        (1318.5, 0.10, 1.10),
        (1975.5, 0.07, 1.35),
    ):
        vib = 1.0 + 0.004 * np.sin(2.0 * np.pi * 5.2 * t)
        env = (1.0 - np.exp(-t * 8.0)) * np.exp(-t * decay)
        shimmer += np.sin(2.0 * np.pi * freq * t * vib) * env * amp

    rng = np.random.default_rng(202)
    noise = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(11, dtype=np.float32) / 11.0
    airy = np.convolve(noise, k, mode="same") * np.exp(-t * 2.5) * 0.35

    return np.clip(np.tanh((sub + shimmer + airy) * 1.15) * 0.85, -0.95, 0.95).astype(np.float32)


def _synthesize_malevolent_shrine_sound(sample_rate: int = 22050, duration: float = 3.0) -> np.ndarray:
    """Sukuna'nın Malevolent Shrine açılışı: uğursuz tapınak gongu + karanlık lanet uğultusu."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)

    gong = (
        0.48 * np.sin(2.0 * np.pi * 68.0 * t) * np.exp(-t * 0.95)
        + 0.30 * np.sin(2.0 * np.pi * 136.0 * t) * np.exp(-t * 1.15)
        + 0.22 * np.sin(2.0 * np.pi * 213.0 * t) * np.exp(-t * 1.55)
        + 0.16 * np.sin(2.0 * np.pi * 319.0 * t) * np.exp(-t * 2.10)
        + 0.12 * np.sin(2.0 * np.pi * 491.0 * t) * np.exp(-t * 2.90)
    )
    hit = np.sin(2.0 * np.pi * np.cumsum(40.0 + 110.0 * np.exp(-t * 16.0)) / sample_rate) * np.exp(-t * 5.5) * 0.55

    rng = np.random.default_rng(666)
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    k = np.ones(25, dtype=np.float32) / 25.0
    rumble = np.convolve(white, k, mode="same") * (1.0 - np.exp(-t * 6.0)) * np.exp(-t * 0.75) * 1.1

    return np.clip(np.tanh((gong + hit + rumble) * 1.2) * 0.85, -0.95, 0.95).astype(np.float32)


def _synthesize_slash_sound(sample_rate: int = 22050, duration: float = 0.16) -> np.ndarray:
    """Sukuna Cleave / Dismantle keskin kılıç yarık ('SHING-KSH!') sesi."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(333)
    f_sw = 4600.0 * np.exp(-t * 18.0) + 750.0
    blade = np.sin(2.0 * np.pi * np.cumsum(f_sw) / sample_rate) * np.exp(-t * 18.0) * 0.32
    white = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    air = white * (1.0 - np.exp(-t * 85.0)) * np.exp(-t * 16.0) * 0.42
    return np.clip((blade + air) * 0.70, -0.85, 0.85).astype(np.float32)


_VOID_AUDIO = load_custom_audio("infinite_void")
if _VOID_AUDIO is None:
    _VOID_AUDIO = _synthesize_infinite_void_sound()

_SHRINE_AUDIO = load_custom_audio("malevolent_shrine")
if _SHRINE_AUDIO is None:
    _SHRINE_AUDIO = _synthesize_malevolent_shrine_sound()

_SLASH_AUDIO = load_custom_audio("slash")
if _SLASH_AUDIO is None:
    _SLASH_AUDIO = _synthesize_slash_sound()


def _play_audio(buf: np.ndarray) -> None:
    if sd is None:
        return
    try:
        sd.play(buf, samplerate=22050, blocking=False)
    except Exception:
        pass


def _prepare_cover_canvas(img: np.ndarray, target_w: int, target_h: int, overscan: float = 1.16) -> np.ndarray:
    """Görseli hedef çözünürlüğün %16 fazlasına (3D paralaks/zoom payı) en-boy koruyarak kırpar."""
    ow = int(round(target_w * overscan))
    oh = int(round(target_h * overscan))
    ih, iw = img.shape[:2]
    scale = max(ow / max(iw, 1), oh / max(ih, 1))
    rw, rh = int(round(iw * scale)), int(round(ih * scale))
    resized = cv2.resize(img, (rw, rh), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR)
    x0 = max(0, (rw - ow) // 2)
    y0 = max(0, (rh - oh) // 2)
    return resized[y0 : y0 + oh, x0 : x0 + ow].copy()


@dataclass
class _SlashArc:
    p0: tuple[int, int]
    p1: tuple[int, int]
    ctrl: tuple[int, int]
    born: float
    life: float
    thick: int


class DomainExpansionManager:
    """Gojo (Infinite Void) ve Sukuna (Malevolent Shrine) sinematik alan genişletmeleri."""

    def __init__(
        self,
        duration_sec: float = 16.0,
        toggle_cooldown_sec: float = 1.6,
        shared_segmenter: PersonSegmenter | None = None,
        shared_face_mesh: FaceMeshTracker | None = None,
    ) -> None:
        self.duration_sec = duration_sec
        self.toggle_cooldown_sec = toggle_cooldown_sec

        self.active_domain: str | None = None
        self._activated_at: float = 0.0
        self._expires_at: float = 0.0
        self._last_toggle_at: float = -10.0

        self._segmenter: PersonSegmenter | None = shared_segmenter
        self._owns_segmenter: bool = shared_segmenter is None
        self._face_mesh: FaceMeshTracker | None = shared_face_mesh
        self._owns_face_mesh: bool = shared_face_mesh is None
        self._smooth_lms: np.ndarray | None = None
        self._face_seen_at: float = 0.0
        self._head_pos: tuple[float, float] = (0.5, 0.45)

        self._rng = np.random.default_rng()
        self._stars = self._init_stars(110)
        self._slashes: list[_SlashArc] = []
        self._last_slash_at: float = 0.0
        self._ash = self._init_ash(75)

        # Yüksek detaylı MAPPA anime arka plan görsellerini yükle
        void_path = find_vfx_image("infinite_void_bg")
        shrine_path = find_vfx_image("malevolent_shrine_bg")
        self._void_raw: np.ndarray | None = cv2.imread(str(void_path)) if void_path else None
        self._shrine_raw: np.ndarray | None = cv2.imread(str(shrine_path)) if shrine_path else None
        self._cache_shape: tuple[int, int] | None = None
        self._void_canvas: np.ndarray | None = None
        self._shrine_canvas: np.ndarray | None = None

        # Opsiyonel özel arka plan videoları (assets/vfx/infinite_void.mp4 vb.)
        self._void_vid_path = find_custom_vfx_video("infinite_void")
        self._shrine_vid_path = find_custom_vfx_video("malevolent_shrine")
        self._bg_cap: cv2.VideoCapture | None = None

        self._rim_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        self._aura_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        # Domain kapanırken cam kırılma animasyonu
        self._shatter_until: float = 0.0
        self._shatter_started: float = 0.0
        self._shatter_color: tuple[int, int, int] = (255, 225, 130)
        self._shatter_cracks: list[np.ndarray] = []
        # Anime yerçekimi / enerji dalgası halkaları + manga impact karesi
        self._wave_rings: list[tuple[float, float]] = []  # (born, duration)
        self._last_wave_at: float = 0.0
        self._impact_until: float = 0.0

    def _init_stars(self, count: int) -> np.ndarray:
        angles = self._rng.uniform(0.0, 2.0 * np.pi, size=count)
        radii = self._rng.uniform(0.08, 1.0, size=count)
        zs = self._rng.uniform(0.08, 1.0, size=count)
        kind = self._rng.integers(0, 3, size=count).astype(np.float32)
        return np.stack([np.cos(angles) * radii, np.sin(angles) * radii, zs, kind], axis=1).astype(np.float32)

    def _init_ash(self, count: int) -> np.ndarray:
        return np.stack(
            [
                self._rng.uniform(0.0, 1.0, size=count),
                self._rng.uniform(0.0, 1.0, size=count),
                self._rng.uniform(0.14, 0.42, size=count),
                self._rng.uniform(0.0, 6.28, size=count),
                self._rng.uniform(1.5, 4.2, size=count),
            ],
            axis=1,
        ).astype(np.float32)

    def set_shared_segmenter(self, segmenter: PersonSegmenter) -> None:
        self._segmenter = segmenter
        self._owns_segmenter = False

    def set_shared_face_mesh(self, tracker: FaceMeshTracker) -> None:
        self._face_mesh = tracker
        self._owns_face_mesh = False

    def _get_segmenter(self) -> PersonSegmenter:
        if self._segmenter is None:
            self._segmenter = PersonSegmenter()
            self._owns_segmenter = True
        return self._segmenter

    def _get_face_mesh(self) -> FaceMeshTracker:
        if self._face_mesh is None:
            self._face_mesh = FaceMeshTracker()
            self._owns_face_mesh = True
        return self._face_mesh

    def _ensure_canvases(self, w: int, h: int) -> None:
        if self._cache_shape == (h, w):
            return
        self._cache_shape = (h, w)
        if self._void_raw is not None:
            self._void_canvas = _prepare_cover_canvas(self._void_raw, w, h, overscan=1.18)
        if self._shrine_raw is not None:
            self._shrine_canvas = _prepare_cover_canvas(self._shrine_raw, w, h, overscan=1.18)

    @property
    def is_active(self) -> bool:
        return self.active_domain is not None

    @property
    def is_rendering(self) -> bool:
        return self.active_domain is not None or time.monotonic() < self._shatter_until

    def trigger(self, domain: str, now: float | None = None, force_toggle: bool = False) -> str | None:
        now = time.monotonic() if now is None else now
        if not force_toggle and (now - self._last_toggle_at) < self.toggle_cooldown_sec:
            return self.active_domain

        self._last_toggle_at = now

        if self.active_domain == domain:
            self.cancel()
            return None

        self.active_domain = domain
        self._activated_at = now
        self._expires_at = now + self.duration_sec
        self._slashes.clear()
        self._last_slash_at = now

        if self._bg_cap is not None:
            self._bg_cap.release()
            self._bg_cap = None
        vpath = self._void_vid_path if domain == "infinite_void" else self._shrine_vid_path
        if vpath is not None and vpath.exists():
            self._bg_cap = cv2.VideoCapture(str(vpath))

        if domain == "infinite_void":
            _play_audio(_VOID_AUDIO)
            print("🤞 [DOMAIN EXPANSION: INFINITE VOID] 領域展開・無量空処!")
        else:
            _play_audio(_SHRINE_AUDIO)
            print("⛩️ [DOMAIN EXPANSION: MALEVOLENT SHRINE] 領域展開・伏魔御廚子!")

        return self.active_domain

    def cancel(self, with_shatter: bool = True, frame_shape: tuple[int, int] | None = None) -> None:
        if self.active_domain is not None:
            print(f"[DOMAIN KAPANDI] {self.active_domain}")
            if with_shatter:
                now = time.monotonic()
                self._shatter_started = now
                self._shatter_until = now + 0.42
                self._shatter_color = (255, 230, 140) if self.active_domain == "infinite_void" else (40, 50, 255)
                h, w = frame_shape if frame_shape is not None else (480, 640)
                self._shatter_cracks = self._build_shatter_cracks(w, h)
        self.active_domain = None
        self._slashes.clear()
        self._wave_rings.clear()
        if self._bg_cap is not None:
            self._bg_cap.release()
            self._bg_cap = None

    def _build_shatter_cracks(self, w: int, h: int) -> list[np.ndarray]:
        """Domain bariyeri parçalanırken cam gibi çatlayan anime kırık çizgileri üretir."""
        cracks: list[np.ndarray] = []
        cx, cy = w * 0.5, h * 0.45
        for _ in range(14):
            ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
            pts = [(int(cx), int(cy))]
            cur_x, cur_y = cx, cy
            for step in range(1, 7):
                r = step * (min(w, h) * 0.14)
                ang += float(self._rng.uniform(-0.28, 0.28))
                cur_x = cx + np.cos(ang) * r
                cur_y = cy + np.sin(ang) * r
                pts.append((int(cur_x), int(cur_y)))
            cracks.append(np.asarray(pts, dtype=np.int32))
        return cracks

    def _render_shatter(self, frame: np.ndarray, now: float) -> np.ndarray:
        if now >= self._shatter_until or not self._shatter_cracks:
            return frame
        out = frame.copy()
        prog = (now - self._shatter_started) / max(self._shatter_until - self._shatter_started, 0.01)
        fade = (1.0 - prog) ** 1.3
        col = tuple(int(c * fade) for c in self._shatter_color)
        core = (int(255 * fade), int(255 * fade), int(255 * fade))
        for pts in self._shatter_cracks:
            cv2.polylines(out, [pts], False, col, 4, cv2.LINE_AA)
            cv2.polylines(out, [pts], False, core, 1, cv2.LINE_AA)
        return out

    def _read_custom_bg(self, w: int, h: int) -> np.ndarray | None:
        if self._bg_cap is None:
            return None
        ok, vf = self._bg_cap.read()
        if not ok:
            self._bg_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, vf = self._bg_cap.read()
        if not ok:
            return None
        return cv2.resize(vf, (w, h), interpolation=cv2.INTER_LINEAR)

    def _sample_parallax_bg(
        self,
        canvas: np.ndarray,
        w: int,
        h: int,
        zoom: float = 1.0,
        extra_dy: float = 0.0,
        rot_deg: float = 0.0,
    ) -> np.ndarray:
        """Overscan anime tuvalinden 3D paralaks + canlı dönüş + nefes zoom'uyla kare keser."""
        ch, cw = canvas.shape[:2]
        hx, hy = self._head_pos
        max_px = max(1.0, (cw - w) * 0.45)
        max_py = max(1.0, (ch - h) * 0.45)
        shift_x = -(hx - 0.5) * max_px * 1.4
        shift_y = -(hy - 0.45) * max_py * 1.2 + extra_dy

        cx_src = cw * 0.5 + shift_x
        cy_src = ch * 0.5 + shift_y
        M = cv2.getRotationMatrix2D((cx_src, cy_src), rot_deg, zoom)
        M[0, 2] += w * 0.5 - cx_src
        M[1, 2] += h * 0.5 - cy_src
        return cv2.warpAffine(canvas, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def _render_infinite_void_bg(self, w: int, h: int, now: float, elapsed: float) -> np.ndarray:
        custom = self._read_custom_bg(w, h)
        if custom is not None:
            bg = custom
        else:
            self._ensure_canvases(w, h)
            if self._void_canvas is not None:
                # Canlı dönen kozmik girdap + nefes zoom + 3D kafa paralaksı!
                intro_zoom = 1.16 - 0.14 * min(1.0, elapsed / 0.60)
                breathe = 1.03 + 0.032 * float(np.sin(now * 1.6))
                swirl_deg = float(np.sin(now * 0.45) * 9.0 + (elapsed * 4.5) % 360.0 * 0.15)
                bg = self._sample_parallax_bg(self._void_canvas, w, h, zoom=intro_zoom * breathe, rot_deg=swirl_deg)
            else:
                bg = np.full((h, w, 3), (18, 8, 14), dtype=np.uint8)

        # Üstüne 3D perspektifle hızla akan canlı ışık/bilgi şeritleri + yerçekimi dalga halkaları!
        cx = w * (0.50 - (self._head_pos[0] - 0.5) * 0.14)
        cy = h * (0.40 - (self._head_pos[1] - 0.45) * 0.10)
        self._stars[:, 2] -= 0.042
        respawn = self._stars[:, 2] <= 0.04
        if np.any(respawn):
            cnt = int(respawn.sum())
            ang = self._rng.uniform(0.0, 2.0 * np.pi, size=cnt)
            rad = self._rng.uniform(0.14, 0.95, size=cnt)
            self._stars[respawn, 0] = np.cos(ang) * rad
            self._stars[respawn, 1] = np.sin(ang) * rad
            self._stars[respawn, 2] = self._rng.uniform(0.75, 1.0, size=cnt)

        scale_f = min(w, h) * 0.56
        colors = ((255, 250, 245), (255, 225, 125), (245, 145, 210))
        streak_layer = np.zeros_like(bg)
        for sx, sy, sz, sk in self._stars:
            inv_z = 1.0 / max(float(sz), 0.04)
            inv_prev = 1.0 / min(1.05, float(sz) + 0.085)
            x1, y1 = int(cx + sx * scale_f * inv_z), int(cy + sy * scale_f * inv_z)
            x0, y0 = int(cx + sx * scale_f * inv_prev), int(cy + sy * scale_f * inv_prev)
            if (0 <= x1 < w and 0 <= y1 < h) or (0 <= x0 < w and 0 <= y0 < h):
                col = colors[int(sk) % 3]
                thick = 2 if sz < 0.32 else 1
                cv2.line(streak_layer, (x0, y0), (x1, y1), col, thick, cv2.LINE_AA)

        # Kara delikten her 1.25 sn'de yayılan yerçekimi / sonsuz bilgi ışık halkası
        if (now - self._last_wave_at) >= 1.25:
            self._last_wave_at = now
            self._wave_rings.append((now, 1.15))
        alive_w: list[tuple[float, float]] = []
        max_r = float(np.hypot(w, h)) * 0.65
        for born, dur in self._wave_rings:
            age = now - born
            if age >= dur:
                continue
            alive_w.append((born, dur))
            prog = age / dur
            rr = max(12, int(min(w, h) * 0.14 + max_r * (prog ** 0.78)))
            fade = (1.0 - prog) ** 1.4
            cv2.circle(streak_layer, (int(cx), int(cy)), rr, (int(255 * fade), int(220 * fade), int(120 * fade)), max(1, int(4 * fade)), cv2.LINE_AA)
            cv2.circle(streak_layer, (int(cx), int(cy)), rr, (int(255 * fade), int(255 * fade), int(255 * fade)), 1, cv2.LINE_AA)
        self._wave_rings = alive_w

        cv2.addWeighted(bg, 1.0, streak_layer, 0.80, 0, dst=bg)
        return bg

    def _render_malevolent_shrine_bg(self, w: int, h: int, now: float, elapsed: float) -> np.ndarray:
        custom = self._read_custom_bg(w, h)
        if custom is not None:
            bg = custom
        else:
            self._ensure_canvases(w, h)
            if self._shrine_canvas is not None:
                # İlk 0.70 sn'de tapınak uğursuzca yükselip odaklanır + 3D paralaks!
                rise = 1.0 - min(1.0, elapsed / 0.70)
                rise_dy = -(rise ** 2) * h * 0.14
                pulse_z = 1.01 + 0.018 * float(np.sin(now * 2.1))
                bg = self._sample_parallax_bg(self._shrine_canvas, w, h, zoom=pulse_z, extra_dy=rise_dy)
            else:
                bg = np.full((h, w, 3), (12, 10, 48), dtype=np.uint8)

        # Yükselen parlayan kızıl korlar ve karanlık küller
        self._ash[:, 1] -= self._ash[:, 2] * 0.036
        reset = self._ash[:, 1] < -0.02
        if np.any(reset):
            self._ash[reset, 1] = 1.02
            self._ash[reset, 0] = self._rng.uniform(0.0, 1.0, size=int(reset.sum()))

        for ax, ay, _, ph, sz in self._ash:
            px = int((ax + 0.028 * np.sin(now * 2.8 + ph)) * w)
            py = int(ay * h)
            if 0 <= px < w and 0 <= py < h:
                col = (35, 95, 255) if sz > 2.7 else (20, 28, 195)
                cv2.circle(bg, (px, py), max(1, int(sz)), col, -1, cv2.LINE_AA)

        return bg

    def _render_cleave_slashes(self, frame: np.ndarray, now: float) -> bool:
        """Sukuna'nın yüksek kontrastlı Cleave & Dismantle (解・捌) kesik ağını çizer."""
        h, w = frame.shape[:2]
        spawned = False

        if (now - self._last_slash_at) >= float(self._rng.uniform(0.16, 0.30)):
            self._last_slash_at = now
            spawned = True
            # Ara sıra 6'lı çapraz Cleave kesik ağı + kısa anime manga darbe karesi!
            is_grid_burst = self._rng.random() < 0.24
            count = int(self._rng.integers(5, 8)) if is_grid_burst else int(self._rng.integers(2, 4))
            if is_grid_burst:
                self._impact_until = now + 0.065
            for _ in range(count):
                ang = float(self._rng.uniform(0.0, np.pi))
                cx = float(self._rng.uniform(0.10 * w, 0.90 * w))
                cy = float(self._rng.uniform(0.10 * h, 0.90 * h))
                half_l = float(self._rng.uniform(0.34, 0.68)) * min(w, h)
                p0 = (int(cx - np.cos(ang) * half_l), int(cy - np.sin(ang) * half_l))
                p1 = (int(cx + np.cos(ang) * half_l), int(cy + np.sin(ang) * half_l))
                bend = float(self._rng.uniform(-35.0, 35.0))
                ctrl = (int(cx - np.sin(ang) * bend), int(cy + np.cos(ang) * bend))
                self._slashes.append(
                    _SlashArc(
                        p0=p0,
                        p1=p1,
                        ctrl=ctrl,
                        born=now,
                        life=float(self._rng.uniform(0.16, 0.26)),
                        thick=int(self._rng.integers(2, 5)),
                    )
                )
            if self._rng.random() < 0.60:
                _play_audio(_SLASH_AUDIO)

        if not self._slashes:
            return spawned

        alive: list[_SlashArc] = []
        for sl in self._slashes:
            age = now - sl.born
            if age >= sl.life:
                continue
            alive.append(sl)
            prog = age / sl.life
            draw_t = min(1.0, prog / 0.20)
            fade = (1.0 - prog) ** 1.15

            ts = np.linspace(0.0, draw_t, 12, dtype=np.float32)
            pts = np.stack(
                [
                    (1 - ts) ** 2 * sl.p0[0] + 2 * (1 - ts) * ts * sl.ctrl[0] + ts ** 2 * sl.p1[0],
                    (1 - ts) ** 2 * sl.p0[1] + 2 * (1 - ts) * ts * sl.ctrl[1] + ts ** 2 * sl.p1[1],
                ],
                axis=1,
            ).astype(np.int32)

            # MAPPA tarzı siyah-kızıl dış yarık + kör edici beyaz kesik çekirdeği
            cv2.polylines(frame, [pts], False, (8, 6, 18), sl.thick + 7, cv2.LINE_AA)
            cv2.polylines(frame, [pts], False, (int(20 * fade), int(32 * fade), int(255 * fade)), sl.thick + 3, cv2.LINE_AA)
            cv2.polylines(frame, [pts], False, (int(235 * fade), int(242 * fade), int(255 * fade)), max(1, sl.thick), cv2.LINE_AA)

        self._slashes = alive
        return spawned

    def _update_face_mesh(self, clean_bgr: np.ndarray, now: float) -> np.ndarray | None:
        lms = self._get_face_mesh().detect(clean_bgr)
        if lms is not None:
            self._face_seen_at = now
            if self._smooth_lms is None:
                self._smooth_lms = lms
            else:
                self._smooth_lms = self._smooth_lms * 0.42 + lms * 0.58
            # 3D paralaks için kafa merkezini yumuşak güncelle
            nx, ny = float(self._smooth_lms[1, 0]), float(self._smooth_lms[1, 1])
            hx, hy = self._head_pos
            self._head_pos = (hx * 0.78 + nx * 0.22, hy * 0.78 + ny * 0.22)
        elif self._smooth_lms is not None and (now - self._face_seen_at) > 0.55:
            self._smooth_lms = None
        return self._smooth_lms

    def apply(self, clean_bgr: np.ndarray, now: float | None = None) -> tuple[np.ndarray, bool]:
        """Aktif Domain varsa animasyonlu bariyer açılışı + MAPPA sahne + 478 noktalı yüz efektini uygular."""
        now = time.monotonic() if now is None else now
        h, w = clean_bgr.shape[:2]

        if self.active_domain is None:
            return self._render_shatter(clean_bgr, now), False

        if now >= self._expires_at:
            self.cancel(with_shatter=True, frame_shape=(h, w))
            return self._render_shatter(clean_bgr, now), False

        elapsed = now - self._activated_at

        # 1) 478 noktalı yüz + RTX 3060 GPU kişi segmentasyonu
        lms = self._update_face_mesh(clean_bgr, now)
        seg = self._get_segmenter()
        mask = seg.segment(clean_bgr)

        # 2) Yüksek detaylı anime arka planı (3D paralaks + canlı atmosfer)
        if self.active_domain == "infinite_void":
            bg = self._render_infinite_void_bg(w, h, now, elapsed)
            rim_col = (255, 232, 165)
            fg = cv2.addWeighted(clean_bgr, 0.90, np.full_like(clean_bgr, (68, 34, 20)), 0.16, 0)
        else:
            bg = self._render_malevolent_shrine_bg(w, h, now, elapsed)
            rim_col = (28, 42, 248)
            fg = cv2.addWeighted(clean_bgr, 0.86, np.full_like(clean_bgr, (14, 10, 76)), 0.26, -6)

        # 2.5) ANİME BARİYER AÇILIŞ ANİMASYONU (0.00 - 0.52 sn: Odayı yutan kubbe / kan dalgası!)
        if elapsed < 0.52:
            p = elapsed / 0.52
            ease = p ** 0.72
            if self.active_domain == "infinite_void":
                # Merkezden dışa büyüyen parlayan kenarlı Void Bariyer Kubbesi!
                max_r = float(np.hypot(w, h)) * 0.65
                rad = max(8, int(max_r * ease))
                cx_d, cy_d = int(self._head_pos[0] * w), int(self._head_pos[1] * h)
                dome = np.zeros((h, w), dtype=np.float32)
                cv2.circle(dome, (cx_d, cy_d), rad, 1.0, -1, cv2.LINE_AA)
                dome = cv2.GaussianBlur(dome, (15, 15), 0)
                bg = cv2.blendLinear(bg, clean_bgr, dome, 1.0 - dome)
                # Parlayan beyaz-camgöbeği bariyer sınırı
                cv2.circle(bg, (cx_d, cy_d), rad, (255, 220, 120), 8, cv2.LINE_AA)
                cv2.circle(bg, (cx_d, cy_d), rad, (255, 255, 255), 3, cv2.LINE_AA)
            else:
                # Aşağıdan yukarıya odayı yutan kan kırmızısı Lanetli Enerji dalgası!
                wave_y = int(h * (1.0 - ease))
                tide = np.zeros((h, w), dtype=np.float32)
                if wave_y < h:
                    tide[max(0, wave_y) : h, :] = 1.0
                tide = cv2.GaussianBlur(tide, (21, 21), 0)
                bg = cv2.blendLinear(bg, clean_bgr, tide, 1.0 - tide)
                # Dalga tepesinde parlayan kızıl-siyah lanet sınırı
                if 0 < wave_y < h:
                    xs_w = np.linspace(0, w - 1, 24, dtype=np.int32)
                    ys_w = np.clip(wave_y + (np.sin(xs_w * 0.05 + now * 22.0) * 14).astype(np.int32), 0, h - 1)
                    pts_w = np.stack([xs_w, ys_w], axis=1)
                    cv2.polylines(bg, [pts_w], False, (12, 10, 28), 14, cv2.LINE_AA)
                    cv2.polylines(bg, [pts_w], False, (35, 55, 255), 5, cv2.LINE_AA)

        # 3) Kişi silüeti + canlı Lanetli Enerji (Cursed Energy) aurası (1/4 ölçekte hızlı!)
        ms_w, ms_h = max(1, w // 4), max(1, h // 4)
        mask_s = cv2.resize(mask, (ms_w, ms_h), interpolation=cv2.INTER_LINEAR)
        rim_s = np.clip((cv2.dilate(mask_s, self._rim_kernel) - mask_s) * 1.6, 0.0, 0.88)
        rim = cv2.resize(rim_s, (w, h), interpolation=cv2.INTER_LINEAR)
        out = cv2.blendLinear(fg, bg, mask, 1.0 - mask)

        # Sukuna'da bedeninin etrafında yukarı titreyerek yükselen siyah-kızıl lanetli enerji aurası!
        if self.active_domain == "malevolent_shrine" and elapsed > 0.30:
            aura_s = np.clip((cv2.dilate(mask_s, self._aura_kernel) - mask_s) * (1.0 + 0.55 * float(np.sin(now * 24.0))), 0.0, 0.85)
            shift_up = int(2 + 2 * abs(np.sin(now * 19.0)))
            aura_shifted = cv2.resize(np.roll(aura_s, -shift_up, axis=0), (w, h), interpolation=cv2.INTER_LINEAR)
            aura_col = np.full_like(out, (18, 22, 210))
            out = cv2.blendLinear(aura_col, out, aura_shifted * 0.65, 1.0 - aura_shifted * 0.65)

        rim_layer = np.empty_like(out)
        rim_layer[:] = rim_col
        out = cv2.blendLinear(rim_layer, out, rim, 1.0 - rim)

        # 4) 478 noktalı ANİMASYONLU yüz efektleri!
        if lms is not None:
            if self.active_domain == "infinite_void":
                # Açılışta gözlerden yatay fışkıran Six Eyes ışık hüzmesi!
                flare = max(0.0, 1.0 - abs(elapsed - 0.55) / 0.35) if elapsed < 0.95 else 0.0
                render_gojo_six_eyes(out, lms, now, flare_boost=flare)
            else:
                # Önce siyah dövmeler cilde işlenir (0.25-0.65 sn), sonra 2. çift göz AÇILIR (0.55-0.95 sn)!
                mark_p = float(np.clip((elapsed - 0.22) / 0.42, 0.0, 1.0))
                eye_p = float(np.clip((elapsed - 0.52) / 0.38, 0.0, 1.0))
                render_sukuna_face(out, lms, now, mark_prog=mark_p, sub_eye_open=eye_p)

        # 5) Sukuna'da ekranı yaran Cleave & Dismantle kesikleri + manga impact karesi!
        slash_hit = False
        if self.active_domain == "malevolent_shrine" and elapsed > 0.50:
            slash_hit = self._render_cleave_slashes(out, now)
            if now < self._impact_until:
                # Kısa yüksek kontrastlı manga kesik darbe karesi!
                gray_imp = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
                _, bw = cv2.threshold(gray_imp, 95, 255, cv2.THRESH_BINARY)
                imp_bgr = cv2.merge([bw // 6, bw // 6, bw])
                out = cv2.addWeighted(out, 0.45, imp_bgr, 0.55, 0)

        # 6) Bariyer tamamlandığı anda (0.48 - 0.64 sn) ikonik anime Impact Flash!
        if 0.48 <= elapsed < 0.64:
            k = 1.0 - (elapsed - 0.48) / 0.16
            if self.active_domain == "infinite_void":
                inv = 255 - out
                out = cv2.addWeighted(inv, k * 0.85, out, 1.0 - k * 0.85, 0)
            else:
                cv2.add(out, (int(12 * k), int(15 * k), int(145 * k), 0), dst=out)

        return out, slash_hit

    def close(self) -> None:
        self.cancel()
        if self._owns_segmenter and self._segmenter is not None:
            self._segmenter.close()
            self._segmenter = None
        if self._owns_face_mesh and self._face_mesh is not None:
            self._face_mesh.close()
            self._face_mesh = None
