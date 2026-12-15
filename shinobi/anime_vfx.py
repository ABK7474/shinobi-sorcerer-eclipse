"""Anime sinematik efekt yönetmeni: ekran sarsıntısı, hız çizgileri, Japonca Kanji damgaları,
mühür 'TAK!' sesi ve özel assets/ (ses + siyah arka planlı video VFX) yükleyicisi.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from shinobi.config import PROJECT_ROOT

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None

ASSETS_DIR = PROJECT_ROOT / "assets"
SOUNDS_DIR = ASSETS_DIR / "sounds"
VFX_DIR = ASSETS_DIR / "vfx"

CJK_FONT_CANDIDATES = (
    Path("/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc"),
    Path("/usr/share/fonts/google-noto-sans-cjk-vf-fonts/NotoSansCJK-VF.ttc"),
    Path("/usr/share/fonts/google-droid-sans-fonts/DroidSansJapanese.ttf"),
    Path("/usr/share/fonts/google-droid-sans-fonts/DroidSansFallbackFull.ttf"),
)


def ensure_assets_dirs() -> None:
    """assets/sounds ve assets/vfx klasörlerini ve kısa açıklama dosyasını oluşturur."""
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    VFX_DIR.mkdir(parents=True, exist_ok=True)
    readme = ASSETS_DIR / "README.txt"
    if not readme.exists():
        readme.write_text(
            "Ozel Naruto ses ve video efektleri (opsiyonel)\n"
            "==============================================\n"
            "1) Gercek anime sesleri icin `assets/sounds/` icine su isimlerle .mp3 / .wav / .ogg atabilirsin:\n"
            "   - seal.mp3          (her el muhrunde calan TAK sesi)\n"
            "   - kage_bunshin.mp3  (puf / duman sesi)\n"
            "   - chidori.mp3       (chidori bin kus elektrik sesi)\n"
            "   - katon.mp3         (ates topu sesi)\n\n"
            "2) Siyah arka planli gercek anime VFX videolari icin `assets/vfx/` icine atabilirsin:\n"
            "   - katon.mp4         (agizdan cikan ates topu efekt videosu)\n"
            "   - chidori.mp4       (sag elde simsek efekt videosu)\n"
            "   - smoke.mp4         (kage bunshin duman videosu)\n\n"
            "Dosya yoksa sistem kendi yerlesik anime VFX ve ses sentezleyicisini kullanir.\n",
            encoding="utf-8",
        )


def load_custom_audio(name: str, sample_rate: int = 22050) -> np.ndarray | None:
    """assets/sounds/<name>.{wav,mp3,ogg,m4a,flac} varsa ffmpeg ile mono float32 PCM yükler."""
    ensure_assets_dirs()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None

    target: Path | None = None
    for ext in (".wav", ".mp3", ".ogg", ".m4a", ".flac"):
        cand = SOUNDS_DIR / f"{name}{ext}"
        if cand.exists():
            target = cand
            break
    if target is None:
        return None

    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                str(target),
                "-ac",
                "1",
                "-ar",
                str(sample_rate),
                "-f",
                "f32le",
                "-",
            ],
            capture_output=True,
            check=True,
            timeout=10,
        )
        arr = np.frombuffer(proc.stdout, dtype=np.float32).copy()
        if len(arr) > 0:
            peak = float(np.max(np.abs(arr)))
            if peak > 1e-4:
                arr = arr * min(0.92 / peak, 1.0)
            print(f"[Assets] Özel ses yüklendi: {target.name}")
            return arr
    except Exception as exc:
        print(f"[Assets] Ses yüklenemedi ({target.name}): {exc}")
    return None


def find_custom_vfx_video(name: str) -> Path | None:
    """assets/vfx/<name>.{mp4,webm,mov,avi} varsa yolunu döner."""
    ensure_assets_dirs()
    for ext in (".mp4", ".webm", ".mov", ".avi"):
        cand = VFX_DIR / f"{name}{ext}"
        if cand.exists():
            return cand
    return None


def find_vfx_image(name: str) -> Path | None:
    """assets/vfx/<name>.{png,jpg,jpeg,webp} varsa yolunu döner."""
    ensure_assets_dirs()
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        cand = VFX_DIR / f"{name}{ext}"
        if cand.exists():
            return cand
    return None


class AdditiveSprite:
    """Siyah arka planlı yüksek detaylı anime VFX sprite'ını önbellekli açılarla hızla bindirir.

    Başlangıçta 24 farklı açıda (384x384) önbelleğe alır; canlı döngüde tek `cv2.resize` +
    `cv2.add` ile 0.5 ms altında döner, büyür ve pürüzsüz Screen/Additive parlar!
    """

    def __init__(self, image_path: Path | None, base_size: int = 384, num_angles: int = 24) -> None:
        self._frames: list[np.ndarray] = []
        if image_path is None or not image_path.exists():
            return
        raw = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if raw is None:
            return

        # Kenarlarda sızıntı kalmaması için yumuşak dairesel siyah kenar maskesi uygula
        base = cv2.resize(raw, (base_size, base_size), interpolation=cv2.INTER_AREA)
        yy, xx = np.mgrid[0:base_size, 0:base_size].astype(np.float32)
        c = (base_size - 1) * 0.5
        r = np.hypot(xx - c, yy - c) / max(c, 1.0)
        vignette = np.clip((1.0 - r) / 0.16, 0.0, 1.0).astype(np.float32)
        # Siyah gürültü tabanını temizle (<= 8 -> 0)
        clean = np.clip(base.astype(np.float32) - 6.0, 0.0, 255.0) * vignette[..., None]
        base_u8 = clean.astype(np.uint8)

        center = (base_size * 0.5, base_size * 0.5)
        for i in range(num_angles):
            angle = (360.0 * i) / num_angles
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rot = cv2.warpAffine(base_u8, M, (base_size, base_size), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
            self._frames.append(rot)

    @property
    def available(self) -> bool:
        return len(self._frames) > 0

    def stamp(
        self,
        frame: np.ndarray,
        cx: float,
        cy: float,
        size_px: int,
        angle_deg: float = 0.0,
        intensity: float = 1.0,
        flip_x: bool = False,
    ) -> None:
        """Sprite'ı (cx, cy) merkezine additive (parlak ışık) olarak çizer."""
        if not self._frames or intensity <= 0.02 or size_px < 12:
            return
        idx = int(round((angle_deg % 360.0) / 360.0 * len(self._frames))) % len(self._frames)
        src = self._frames[idx]
        if flip_x:
            src = cv2.flip(src, 1)

        s = int(size_px)
        resized = cv2.resize(src, (s, s), interpolation=cv2.INTER_LINEAR)

        h, w = frame.shape[:2]
        x0 = int(round(cx - s * 0.5))
        y0 = int(round(cy - s * 0.5))
        dx1, dy1 = max(0, x0), max(0, y0)
        dx2, dy2 = min(w, x0 + s), min(h, y0 + s)
        if dx2 <= dx1 or dy2 <= dy1:
            return

        sx1, sy1 = dx1 - x0, dy1 - y0
        sx2, sy2 = sx1 + (dx2 - dx1), sy1 + (dy2 - dy1)

        roi = frame[dy1:dy2, dx1:dx2]
        patch = resized[sy1:sy2, sx1:sx2]
        if intensity >= 0.99:
            cv2.add(roi, patch, dst=roi)
        else:
            cv2.addWeighted(roi, 1.0, patch, float(np.clip(intensity, 0.0, 1.4)), 0, dst=roi)


class VideoOverlayPlayer:
    """Siyah arka planlı gerçek VFX efekt videosunu kareye additive/screen olarak bindirir."""

    def __init__(self, video_path: Path | None, loop: bool = False) -> None:
        self.path = video_path
        self.loop = loop
        self._cap: cv2.VideoCapture | None = None
        self.playing = False

    @property
    def available(self) -> bool:
        return self.path is not None and self.path.exists()

    def start(self) -> None:
        if not self.available:
            return
        self.stop()
        self._cap = cv2.VideoCapture(str(self.path))
        self.playing = self._cap.isOpened()

    def stop(self) -> None:
        self.playing = False
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def overlay_at(
        self,
        frame: np.ndarray,
        cx: float,
        cy: float,
        target_w: int,
        intensity: float = 1.0,
    ) -> bool:
        """Sonraki video karesini (cx, cy) merkezine additive olarak çizer. Aktifse True döner."""
        if not self.playing or self._cap is None:
            return False

        ok, vf = self._cap.read()
        if not ok:
            if self.loop:
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, vf = self._cap.read()
            if not ok:
                self.stop()
                return False

        vh, vw = vf.shape[:2]
        tw = max(32, int(target_w))
        th = max(32, int(round(tw * (vh / max(vw, 1)))))
        resized = cv2.resize(vf, (tw, th), interpolation=cv2.INTER_LINEAR)
        if intensity < 0.99:
            resized = (resized.astype(np.float32) * float(np.clip(intensity, 0.0, 1.0))).astype(np.uint8)

        h, w = frame.shape[:2]
        x0 = int(round(cx - tw * 0.5))
        y0 = int(round(cy - th * 0.5))
        dx1, dy1 = max(0, x0), max(0, y0)
        dx2, dy2 = min(w, x0 + tw), min(h, y0 + th)
        if dx2 <= dx1 or dy2 <= dy1:
            return True

        sx1, sy1 = dx1 - x0, dy1 - y0
        sx2, sy2 = sx1 + (dx2 - dx1), sy1 + (dy2 - dy1)
        roi = frame[dy1:dy2, dx1:dx2]
        cv2.add(roi, resized[sy1:sy2, sx1:sx2], dst=roi)
        return True


def _synthesize_seal_snap(sample_rate: int = 22050, duration: float = 0.095) -> np.ndarray:
    """Naruto'daki ikonik ahşap tıkırtılı / çakra mühür 'TAK!' sesi."""
    n = int(sample_rate * duration)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(19)

    # Keskin ahşap hyoshigi + tok çakra tıkırtısı (1150 Hz + 2450 Hz + 420 Hz)
    click = (
        0.55 * np.sin(2.0 * np.pi * 1180.0 * t) * np.exp(-t * 62.0)
        + 0.35 * np.sin(2.0 * np.pi * 2420.0 * t) * np.exp(-t * 85.0)
        + 0.40 * np.sin(2.0 * np.pi * 380.0 * t) * np.exp(-t * 48.0)
    )
    snap_noise = rng.normal(0.0, 1.0, size=n).astype(np.float32) * np.exp(-t * 95.0) * 0.35
    return np.clip((click + snap_noise) * 0.72, -0.9, 0.9).astype(np.float32)


_SEAL_SNAP_AUDIO = load_custom_audio("seal")
if _SEAL_SNAP_AUDIO is None:
    _SEAL_SNAP_AUDIO = _synthesize_seal_snap()


def play_seal_snap() -> None:
    """El mührü kilitlendiğinde keskin 'TAK!' sesi çalar."""
    if sd is None:
        return
    try:
        sd.play(_SEAL_SNAP_AUDIO, samplerate=22050, blocking=False)
    except Exception:
        pass


def _find_cjk_font() -> Path | None:
    for p in CJK_FONT_CANDIDATES:
        if p.exists():
            return p
    return None


def _render_kanji_card(
    kanji: str,
    romaji: str,
    accent_rgb: tuple[int, int, int],
) -> tuple[np.ndarray, np.ndarray]:
    """Japonca Kanji + Romaji anime mühür kartını (BGR, alpha_float32) olarak önbelleğe çizer."""
    font_path = _find_cjk_font()
    if font_path is not None:
        f_kanji = ImageFont.truetype(str(font_path), 30)
        f_sub = ImageFont.truetype(str(font_path), 13)
    else:
        f_kanji = ImageFont.load_default()
        f_sub = ImageFont.load_default()

    # Metin boyutunu ölç
    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    kb = dd.textbbox((0, 0), kanji, font=f_kanji)
    sb = dd.textbbox((0, 0), romaji, font=f_sub)
    kw, kh = kb[2] - kb[0], kb[3] - kb[1]
    sw, sh = sb[2] - sb[0], sb[3] - sb[1]

    pad_l, pad_r, pad_y = 22, 24, 12
    card_w = max(kw, sw) + pad_l + pad_r + 12
    card_h = kh + sh + pad_y * 2 + 12

    img = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Eğik anime mürekkep şeridi (sağ ucu kesik paralelkenar)
    poly = [(0, 0), (card_w - 14, 0), (card_w, card_h), (0, card_h)]
    draw.polygon(poly, fill=(12, 14, 22, 215))

    # Sol kenarda parlak element şeridi + üst/alt ince vurgu çizgisi
    ar, ag, ab = accent_rgb
    draw.rectangle((0, 0, 7, card_h), fill=(ar, ag, ab, 255))
    draw.line([(0, 1), (card_w - 14, 1)], fill=(ar, ag, ab, 180), width=2)
    draw.line([(0, card_h - 2), (card_w - 2, card_h - 2)], fill=(ar, ag, ab, 210), width=2)

    # Kanji metni (siyah gölge + parlak beyaz yazı)
    tx, ty = pad_l, pad_y - kb[1]
    draw.text((tx + 2, ty + 2), kanji, font=f_kanji, fill=(0, 0, 0, 220))
    draw.text((tx, ty), kanji, font=f_kanji, fill=(255, 255, 255, 255))

    # Alt Romaji başlığı
    sy = pad_y + kh + 6 - sb[1]
    draw.text((tx, sy), romaji, font=f_sub, fill=(min(255, ar + 60), min(255, ag + 60), min(255, ab + 60), 245))

    rgba = np.asarray(img, dtype=np.uint8)
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    alpha = (rgba[:, :, 3].astype(np.float32) / 255.0)
    return bgr, alpha


class AnimeDirector:
    """Kamera sarsıntısı, anime hız çizgileri, renk tonu ve Japonca Kanji damgalarını yönetir."""

    def __init__(self) -> None:
        ensure_assets_dirs()
        self._rng = np.random.default_rng()

        # Kamera sarsıntısı durumu
        self._shake_start: float = 0.0
        self._shake_dur: float = 0.0
        self._shake_amp: float = 0.0
        self._cont_shake: float = 0.0

        # Hız çizgileri durumu
        self._speed_until: float = 0.0
        self._speed_color: tuple[int, int, int] = (255, 255, 255)
        self._speed_focus: tuple[float, float] = (0.5, 0.5)
        self._speed_intensity: float = 0.0

        # Kanji kartları önbelleği
        self._cards: dict[str, tuple[np.ndarray, np.ndarray]] = {
            "katon": _render_kanji_card("火遁・豪火球の術", "KATON: GOUKAKYUU NO JUTSU", (255, 110, 30)),
            "chidori": _render_kanji_card("千鳥", "CHIDORI · ONE THOUSAND BIRDS", (65, 200, 255)),
            "rasengan": _render_kanji_card("螺旋丸", "RASENGAN · SPIRALING SPHERE", (80, 225, 255)),
            "kage_bunshin": _render_kanji_card("影分身の術", "KAGE BUNSHIN NO JUTSU", (255, 185, 55)),
            "infinite_void": _render_kanji_card("領域展開・無量空処", "DOMAIN EXPANSION: INFINITE VOID", (110, 195, 255)),
            "malevolent_shrine": _render_kanji_card("領域展開・伏魔御廚子", "DOMAIN EXPANSION: MALEVOLENT SHRINE", (235, 35, 45)),
            "hollow_purple": _render_kanji_card("虚式・茈", "HOLLOW TECHNIQUE: PURPLE", (195, 75, 255)),
            "black_flash": _render_kanji_card("黒閃", "BLACK FLASH · KOKUSEN", (235, 30, 50)),
            "shinra_tensei": _render_kanji_card("神羅天征", "SHINRA TENSEI · ALMIGHTY PUSH", (215, 225, 255)),
            "suiton": _render_kanji_card("水遁・水龍弾の術", "SUITON: WATER DRAGON", (55, 175, 255)),
            "kuchiyose": _render_kanji_card("口寄せの術", "KUCHIYOSE · SUMMONING JUTSU", (255, 165, 65)),
            "kage_mane": _render_kanji_card("影真似の術", "KAGE MANE · SHADOW POSSESSION", (140, 150, 185)),
            "kawarimi": _render_kanji_card("変わり身の術", "KAWARIMI · SUBSTITUTION", (210, 175, 105)),
        }
        self._active_card: str | None = None
        self._card_start: float = 0.0
        self._card_until: float = 0.0

        # Önbelleğe alınmış vinyet maskesi (çözünürlüğe göre oluşturulur)
        self._vig_shape: tuple[int, int] | None = None
        self._vig_mask: np.ndarray | None = None

    def trigger_callout(
        self,
        jutsu_key: str,
        duration: float = 2.6,
        shake_amp: float = 9.0,
        shake_dur: float = 0.42,
        speed_dur: float = 0.65,
        speed_color: tuple[int, int, int] = (255, 255, 255),
        focus: tuple[float, float] = (0.5, 0.5),
        now: float | None = None,
    ) -> None:
        """Jutsu patladığında Kanji damgası + kamera sarsıntısı + hız çizgilerini tetikler."""
        now = time.monotonic() if now is None else now
        if jutsu_key in self._cards:
            self._active_card = jutsu_key
            self._card_start = now
            self._card_until = now + duration
        if shake_amp > 0 and shake_dur > 0:
            self._shake_start = now
            self._shake_dur = shake_dur
            self._shake_amp = shake_amp
        if speed_dur > 0:
            self._speed_until = max(self._speed_until, now + speed_dur)
            self._speed_color = speed_color
            self._speed_focus = focus
            self._speed_intensity = 1.0

    def set_continuous_action(
        self,
        shake_amp: float = 0.0,
        speed_lines: float = 0.0,
        speed_color: tuple[int, int, int] = (255, 255, 255),
        focus: tuple[float, float] = (0.5, 0.5),
    ) -> None:
        """Chidori veya Katon sürerken canlı sarsıntı ve hız çizgilerini besler."""
        self._cont_shake = shake_amp
        if speed_lines > 0.05:
            self._speed_color = speed_color
            self._speed_focus = focus
            self._speed_intensity = max(self._speed_intensity, speed_lines)

    def _get_vignette(self, h: int, w: int) -> np.ndarray:
        if self._vig_shape != (h, w) or self._vig_mask is None:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            nx = (xx - w * 0.5) / (w * 0.55)
            ny = (yy - h * 0.5) / (h * 0.55)
            r2 = np.clip(nx * nx + ny * ny, 0.0, 2.0)
            self._vig_mask = np.clip(1.0 - 0.36 * r2, 0.42, 1.0).astype(np.float32)
            self._vig_shape = (h, w)
        return self._vig_mask

    def apply(
        self,
        frame: np.ndarray,
        grade: str = "none",  # none | fire | lightning
        grade_strength: float = 0.0,
        now: float | None = None,
    ) -> np.ndarray:
        """Kareye sinematik tonlama, kamera sarsıntısı, hız çizgileri ve Kanji kartı uygular."""
        now = time.monotonic() if now is None else now
        out = frame
        h, w = out.shape[:2]

        # 1) Sinematik anime renk tonu + dramatik vinyet (alev/şimşek çok daha canlı patlar)
        if grade != "none" and grade_strength > 0.05:
            k = float(np.clip(grade_strength, 0.0, 1.0))
            vig = self._get_vignette(h, w)
            dark_k = 1.0 - k * 0.65 * (1.0 - vig)
            # C++ blendLinear ile hızlı vinyet + hafif renk sıcaklığı/soğukluğu
            tint = np.empty_like(out)
            if grade == "fire":
                tint[:] = (10, 26, 72)  # Sıcak sinematik ateş tonu
            elif grade == "shrine":
                tint[:] = (14, 10, 68)  # Karanlık kan kırmızısı Sukuna tonu
            elif grade == "void":
                tint[:] = (76, 30, 52)  # Kozmik mavi-mor Gojo tonu
            else:
                tint[:] = (78, 36, 8)   # Soğuk elektrik mavi tonu
            out = cv2.blendLinear(out, tint, dark_k, (1.0 - dark_k) * 0.55)

        # 2) Kamera sarsıntısı (kenarlarda siyah boşluk olmaması için hafif %4 zoom ile)
        amp = self._cont_shake
        if self._shake_dur > 0 and (now - self._shake_start) < self._shake_dur:
            prog = (now - self._shake_start) / self._shake_dur
            amp = max(amp, self._shake_amp * (1.0 - prog) ** 1.5)
        if amp > 0.4:
            dx = float(self._rng.uniform(-amp, amp))
            dy = float(self._rng.uniform(-amp, amp))
            zoom = 1.0 + min(0.06, (amp / max(w, 1)) * 2.4 + 0.015)
            M = np.array(
                [
                    [zoom, 0.0, dx - w * (zoom - 1.0) * 0.5],
                    [0.0, zoom, dy - h * (zoom - 1.0) * 0.5],
                ],
                dtype=np.float32,
            )
            out = cv2.warpAffine(out, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        # 3) Anime manga hız çizgileri (ekran çevresinden merkeze doğru, yüzü kapatmaz!)
        sp_int = self._speed_intensity
        if now < self._speed_until:
            rem = (self._speed_until - now) / 0.65
            sp_int = max(sp_int, float(np.clip(rem, 0.0, 1.0)))
        if sp_int > 0.08:
            fx = self._speed_focus[0] * w
            fy = self._speed_focus[1] * h
            max_r = float(np.hypot(w, h)) * 0.72
            n_lines = int(28 + 26 * sp_int)
            line_layer = np.zeros_like(out)
            for _ in range(n_lines):
                ang = float(self._rng.uniform(0.0, 2.0 * np.pi))
                inner_r = max_r * float(self._rng.uniform(0.46, 0.68))
                outer_r = max_r * 1.05
                p0 = (int(fx + np.cos(ang) * inner_r), int(fy + np.sin(ang) * inner_r))
                p1 = (int(fx + np.cos(ang) * outer_r), int(fy + np.sin(ang) * outer_r))
                thick = int(self._rng.integers(1, 4))
                cv2.line(line_layer, p0, p1, self._speed_color, thick, cv2.LINE_AA)
            cv2.addWeighted(out, 1.0, line_layer, float(np.clip(sp_int * 0.58, 0.0, 0.65)), 0, dst=out)
        self._speed_intensity = 0.0
        self._cont_shake = 0.0

        # 4) Sol alt köşede kayarak gelen Japonca Kanji mühür damgası (yüzü kapatmaz!)
        if self._active_card and now < self._card_until:
            card_bgr, card_alpha = self._cards[self._active_card]
            ch, cw = card_bgr.shape[:2]
            age = now - self._card_start
            rem = self._card_until - now
            # İlk 0.18 sn'de soldan kayarak gir, son 0.35 sn'de yumuşakça sön
            slide = min(1.0, age / 0.18)
            slide_ease = 1.0 - (1.0 - slide) ** 3
            fade = min(1.0, rem / 0.35)

            x0 = int(14 - (1.0 - slide_ease) * (cw + 20))
            y0 = h - 54 - ch - 10
            dx1, dy1 = max(0, x0), max(0, y0)
            dx2, dy2 = min(w, x0 + cw), min(h, y0 + ch)
            if dx2 > dx1 and dy2 > dy1:
                sx1, sy1 = dx1 - x0, dy1 - y0
                sx2, sy2 = sx1 + (dx2 - dx1), sy1 + (dy2 - dy1)
                a = card_alpha[sy1:sy2, sx1:sx2] * float(fade)
                out[dy1:dy2, dx1:dx2] = cv2.blendLinear(
                    card_bgr[sy1:sy2, sx1:sx2],
                    out[dy1:dy2, dx1:dx2],
                    a,
                    1.0 - a,
                )
        elif self._active_card and now >= self._card_until:
            self._active_card = None

        return out
