"""Görsel varlık yöneticisi: HSV Chroma-Key + Despill sprite işleme,
otomatik portre/cut-in kesimi, sahne arka planları, additive VFX dokuları ve CJK+TR fontlar.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

import cv2
import numpy as np
import pygame

from shinobi.config import PROJECT_ROOT

ASSETS_DIR = PROJECT_ROOT / "assets"
SPRITES_DIR = ASSETS_DIR / "sprites"
VFX_DIR = ASSETS_DIR / "vfx"

LATIN_BOLD_CANDIDATES = (
    "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/google-noto/NotoSans-ExtraBold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
)

LATIN_REG_CANDIDATES = (
    "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
)

SYMBOL_FONT_CANDIDATES = (
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
)

CJK_FONT_CANDIDATES = (
    "/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc",
    "/usr/share/fonts/google-noto-sans-cjk-vf-fonts/NotoSansCJK-VF.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
)


def _is_cjk_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        (0x3000 <= cp <= 0x9FFF)
        or (0xF900 <= cp <= 0xFAFF)
        or (0xFF00 <= cp <= 0xFFEF)
    )


class SmartFont:
    """Türkçe (Noto Sans), Japonca Kanji (Noto Serif CJK) ve sembolleri (DejaVu)
    sıfır kare kutu (tofu) ile tek yüzeyde birleştiren önbellekli font sarmalayıcısı.
    """

    def __init__(
        self,
        latin_font: pygame.font.Font,
        cjk_font: pygame.font.Font | None,
        sym_font: pygame.font.Font | None,
    ) -> None:
        self.latin = latin_font
        self.cjk = cjk_font or latin_font
        self.sym = sym_font or latin_font
        self._cache: dict[tuple[str, Tuple[int, int, int]], pygame.Surface] = {}
        self._has_glyph_cache: dict[str, bool] = {}

    def _pick_font(self, ch: str) -> pygame.font.Font:
        cp = ord(ch)
        if _is_cjk_char(ch):
            return self.cjk
        # Oklar, geometrik şekiller, yıldız/uyarı sembolleri (→ ↑ ↓ ▶ ● ★ ◆ ⚠)
        if 0x2190 <= cp <= 0x2BFF:
            return self.sym
        has_g = self._has_glyph_cache.get(ch)
        if has_g is None:
            m = self.latin.metrics(ch)
            has_g = bool(m and m[0] is not None)
            self._has_glyph_cache[ch] = has_g
        return self.latin if has_g else self.sym

    def _split_runs(self, text: str) -> list[tuple[pygame.font.Font, str]]:
        if not text:
            return []
        runs: list[tuple[pygame.font.Font, str]] = []
        cur_font = self._pick_font(text[0])
        buf = [text[0]]
        for ch in text[1:]:
            f = self._pick_font(ch)
            if f is cur_font:
                buf.append(ch)
            else:
                runs.append((cur_font, "".join(buf)))
                cur_font = f
                buf = [ch]
        runs.append((cur_font, "".join(buf)))
        return runs

    def size(self, text: str) -> Tuple[int, int]:
        runs = self._split_runs(text)
        if not runs:
            return (0, self.latin.get_height())
        total_w = 0
        max_h = 0
        for f, seg in runs:
            w, h = f.size(seg)
            total_w += w
            if h > max_h:
                max_h = h
        return (total_w, max_h)

    def render(self, text: str, antialias: bool, color: Tuple[int, int, int]) -> pygame.Surface:
        col3 = (int(color[0]), int(color[1]), int(color[2]))
        key = (text, col3)
        cached = self._cache.get(key)
        if cached is not None:
            return cached.copy()

        runs = self._split_runs(text)
        if not runs:
            return pygame.Surface((1, max(1, self.latin.get_height())), pygame.SRCALPHA)

        if len(runs) == 1:
            surf = runs[0][0].render(runs[0][1], antialias, col3).convert_alpha()
        else:
            rendered = [(f, f.render(seg, antialias, col3)) for f, seg in runs]
            total_w = sum(s.get_width() for _, s in rendered)
            max_asc = max(f.get_ascent() for f, _ in rendered)
            max_desc = max(abs(f.get_descent()) for f, _ in rendered)
            total_h = max(max_asc + max_desc + 2, max(s.get_height() for _, s in rendered))
            surf = pygame.Surface((max(1, total_w), max(1, total_h)), pygame.SRCALPHA)
            x = 0
            for f, s in rendered:
                y = max(0, max_asc - f.get_ascent())
                surf.blit(s, (x, y))
                x += s.get_width()

        if len(self._cache) > 512:
            self._cache.clear()
        self._cache[key] = surf
        return surf.copy()

# Tight-bbox içindeki normalize (x0, y0, x1, y1) yüz/göz kesim bölgeleri
SPRITE_SPECS: dict[str, dict] = {
    "hero": {
        "raw": "hero_raw.jpg",
        "height": 292,
        "facing_right": True,
        "portrait_box": (0.40, 0.00, 0.78, 0.39),
        "cutin_box": (0.44, 0.07, 0.75, 0.22),
        "accent": (70, 215, 255),
    },
    "boss_rogue": {
        "raw": "boss_rogue_raw.jpg",
        "height": 296,
        "facing_right": False,
        "portrait_box": (0.26, 0.02, 0.64, 0.42),
        "cutin_box": (0.31, 0.13, 0.59, 0.27),
        "accent": (235, 55, 70),
    },
    "boss_curse": {
        "raw": "boss_curse_raw.jpg",
        "height": 324,
        "facing_right": False,
        "portrait_box": (0.18, 0.01, 0.58, 0.41),
        "cutin_box": (0.22, 0.13, 0.53, 0.27),
        "accent": (195, 80, 255),
    },
    "boss_sukuna": {
        "raw": "boss_sukuna_raw.jpg",
        "height": 310,
        "facing_right": False,
        "portrait_box": (0.24, 0.00, 0.62, 0.39),
        "cutin_box": (0.28, 0.10, 0.58, 0.24),
        "accent": (255, 50, 80),
    },
}


@dataclass
class CharacterSprites:
    key: str
    sprite: pygame.Surface           # Orijinal yön, şeffaf PNG (ayaklar tam alt kenarda)
    sprite_flipped: pygame.Surface   # Yatay aynalanmış hali
    hit_white: pygame.Surface        # Saf beyaz hit-flash silüeti
    hit_white_flipped: pygame.Surface
    portrait: pygame.Surface         # Diyalog/HUD için kare portre (156x156)
    cutin_strip: pygame.Surface      # Süper Cut-In için dramatik göz şeridi (580x172)
    accent: Tuple[int, int, int]
    _tint_cache: Dict[Tuple[int, int, int, bool], pygame.Surface]

    def get_tinted(self, color: Tuple[int, int, int], flip: bool = False) -> pygame.Surface:
        cache_key = (color[0], color[1], color[2], flip)
        cached = self._tint_cache.get(cache_key)
        if cached is not None:
            return cached
        base = self.hit_white_flipped if flip else self.hit_white
        surf = base.copy()
        surf.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
        self._tint_cache[cache_key] = surf
        return surf


def chroma_key_clean_rgba(raw_path: Path, cache_path: Path, force_rebuild: bool = False) -> np.ndarray:
    """#00FF00 yeşil perdeyi sıfır yeşil hare (despill) ile şeffaf RGBA dizisine çevirir ve önbelleğe alır."""
    if (
        not force_rebuild
        and cache_path.exists()
        and cache_path.stat().st_mtime >= raw_path.stat().st_mtime
    ):
        cached = cv2.imread(str(cache_path), cv2.IMREAD_UNCHANGED)
        if cached is not None and cached.ndim == 3 and cached.shape[2] == 4:
            return cv2.cvtColor(cached, cv2.COLOR_BGRA2RGBA)

    bgr = cv2.imread(str(raw_path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise FileNotFoundError(f"Sprite bulunamadı: {raw_path}")

    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h = hsv[:, :, 0].astype(np.float32)  # 0..179 (yeşil ~60)
    s = hsv[:, :, 1].astype(np.float32)
    v = hsv[:, :, 2].astype(np.float32)

    r = rgb[:, :, 0]
    g = rgb[:, :, 1]
    b = rgb[:, :, 2]
    max_rb = np.maximum(r, b)
    excess_g = g - max_rb

    # 1) Geniş yeşil perde maskesi (karakterlerin hiçbirinde yeşil kıyafet yok, güvenle agresif kesilebilir)
    hue_dist = np.abs(h - 60.0)
    in_green_hue = (hue_dist < 30.0) & (s > 36.0) & (v > 35.0)

    # Yumuşak geçişli alpha (JPEG sıkıştırma kenarlarını pürüzsüzleştirir)
    bg_strength = np.clip((excess_g - 14.0) / 56.0, 0.0, 1.0)
    # Koyu yeşil yarı-şeffaf kenar pikselleri (özellikle mor aura çevresi)
    dark_green_edge = np.clip((excess_g - 6.0) / 36.0, 0.0, 1.0) * (hue_dist < 26.0).astype(np.float32) * np.clip((s - 35.0) / 70.0, 0.0, 1.0)
    key_out = np.maximum(bg_strength * in_green_hue.astype(np.float32), dark_green_edge * 0.92)
    alpha = np.clip(1.0 - key_out, 0.0, 1.0)

    # Saf yeşil arka planı kesinlikle 0 yap
    alpha[(hue_dist < 24.0) & (excess_g > 42.0) & (s > 70.0)] = 0.0

    # 2) Küçük izole gürültü beneklerini temizle (ana gövde ve büyük aura parçalarını koru)
    binary = (alpha > 0.14).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    keep = np.zeros_like(binary)
    if num_labels > 1:
        areas = stats[1:, cv2.CC_STAT_AREA]
        max_area = int(areas.max()) if len(areas) > 0 else 0
        min_keep = max(45, int(max_area * 0.0006))
        for idx in range(1, num_labels):
            if stats[idx, cv2.CC_STAT_AREA] >= min_keep:
                keep[labels == idx] = 1
    alpha *= keep.astype(np.float32)

    # 3) Dış kenardan 1px yumuşak tıraş + hafif anti-alias
    alpha_u8 = (alpha * 255.0).astype(np.uint8)
    eroded = cv2.erode(alpha_u8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=1)
    # Sadece dış sınırdaki (alpha < 245) pikselleri hafifçe incelterek JPEG yeşil halkasını yok et
    edge_zone = (alpha_u8 > 0) & (alpha_u8 < 245)
    alpha_u8 = np.where(edge_zone, np.minimum(alpha_u8, eroded), alpha_u8)
    alpha_blur = cv2.GaussianBlur(alpha_u8, (3, 3), 0.6)
    alpha = np.where(alpha_u8 < 250, alpha_blur.astype(np.float32) / 255.0, 1.0)
    alpha[alpha < 0.06] = 0.0

    # 4) Güçlü Yeşil Despill (yeşil kanal asla max(R, B) üzerine çıkmasın + kenarlarda koyulaştırma)
    spill = np.maximum(0.0, g - max_rb)
    # Karakterin içinde yeşil ton yok, bu yüzden tüm yeşil taşmayı güvenle bastırabiliriz
    g_clean = g - spill * 1.05
    # Kenar piksellerde kalan hafif parlak yeşil yansımayı bastır
    border_mask = (alpha > 0.0) & (alpha < 0.96)
    r_clean = r.copy()
    b_clean = b.copy()
    despill_damp = np.where(border_mask, 1.0 - 0.35 * (1.0 - alpha), 1.0)
    g_clean = np.where(border_mask, np.minimum(g_clean, max_rb * 0.88), g_clean)
    r_clean = np.clip(r_clean * despill_damp, 0, 255)
    g_clean = np.clip(g_clean * despill_damp, 0, 255)
    b_clean = np.clip(b_clean * despill_damp, 0, 255)

    # Sıkı sınırlayıcı kutu (ayakların tam zemine oturması için)
    ys, xs = np.where(alpha > 0.15)
    if len(xs) > 0 and len(ys) > 0:
        pad = 4
        x0 = max(0, int(xs.min()) - pad)
        y0 = max(0, int(ys.min()) - pad)
        x1 = min(rgb.shape[1], int(xs.max()) + pad + 1)
        y1 = min(rgb.shape[0], int(ys.max()) + 2)  # Alt kenar neredeyse sıfır boşluk
    else:
        x0, y0, x1, y1 = 0, 0, rgb.shape[1], rgb.shape[0]

    rgba = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    rgba[:, :, 0] = r_clean[y0:y1, x0:x1].astype(np.uint8)
    rgba[:, :, 1] = g_clean[y0:y1, x0:x1].astype(np.uint8)
    rgba[:, :, 2] = b_clean[y0:y1, x0:x1].astype(np.uint8)
    rgba[:, :, 3] = np.clip(alpha[y0:y1, x0:x1] * 255.0, 0, 255).astype(np.uint8)

    # Önbelleğe kaydet
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(cache_path), cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
    return rgba


def _rgba_to_surface(rgba: np.ndarray) -> pygame.Surface:
    h, w = rgba.shape[:2]
    surf = pygame.image.frombuffer(rgba.tobytes(), (w, h), "RGBA")
    return surf.convert_alpha()


def _make_white_silhouette(surf: pygame.Surface) -> pygame.Surface:
    w, h = surf.get_size()
    alpha_arr = pygame.surfarray.pixels_alpha(surf).copy()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    out.fill((255, 255, 255, 255))
    dst_alpha = pygame.surfarray.pixels_alpha(out)
    dst_alpha[:, :] = alpha_arr
    del dst_alpha
    return out.convert_alpha()


def _crop_normalized(rgba: np.ndarray, box: tuple[float, float, float, float]) -> np.ndarray:
    h, w = rgba.shape[:2]
    x0 = max(0, min(w - 2, int(w * box[0])))
    y0 = max(0, min(h - 2, int(h * box[1])))
    x1 = max(x0 + 2, min(w, int(w * box[2])))
    y1 = max(y0 + 2, min(h, int(h * box[3])))
    return rgba[y0:y1, x0:x1].copy()


def _make_portrait(rgba: np.ndarray, box: tuple[float, float, float, float], accent: tuple[int, int, int], size: int = 156) -> pygame.Surface:
    crop = _crop_normalized(rgba, box)
    # Koyu dramatik anime arka plan üzerine yerleştir
    canvas = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        t = y / max(1, size - 1)
        r = int(14 + accent[0] * 0.18 * (1.0 - t * 0.5))
        g = int(12 + accent[1] * 0.16 * (1.0 - t * 0.5))
        b = int(22 + accent[2] * 0.22 * (1.0 - t * 0.5))
        pygame.draw.line(canvas, (r, g, b, 255), (0, y), (size, y))

    # Hafif radyal parlama
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(glow, (*accent, 55), (size // 2, size // 2 - 8), int(size * 0.46))
    canvas.blit(glow, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    # Portreyi oran koruyarak doldur (cover)
    ch, cw = crop.shape[:2]
    scale = max(size / cw, size / ch) * 1.04
    nw, nh = max(2, int(cw * scale)), max(2, int(ch * scale))
    char_surf = pygame.transform.smoothscale(_rgba_to_surface(crop), (nw, nh))
    canvas.blit(char_surf, ((size - nw) // 2, (size - nh) // 2 + 4))
    return canvas.convert_alpha()


def _make_cutin_strip(rgba: np.ndarray, box: tuple[float, float, float, float], accent: tuple[int, int, int], out_size: tuple[int, int] = (580, 172)) -> pygame.Surface:
    crop = _crop_normalized(rgba, box)
    # Kontrastı hafifçe artır (anime cut-in vuruşu!)
    rgb = crop[:, :, :3].astype(np.float32)
    rgb = np.clip((rgb - 122.0) * 1.18 + 128.0, 0, 255)
    crop[:, :, :3] = rgb.astype(np.uint8)

    w, h = out_size
    canvas = pygame.Surface((w, h), pygame.SRCALPHA)
    # Koyu eğimli enerji şeridi arka planı
    for y in range(h):
        t = abs((y / h) - 0.5) * 2.0
        r = int(12 + accent[0] * 0.34 * (1.0 - t * 0.65))
        g = int(10 + accent[1] * 0.28 * (1.0 - t * 0.65))
        b = int(18 + accent[2] * 0.36 * (1.0 - t * 0.65))
        pygame.draw.line(canvas, (r, g, b, 245), (0, y), (w, y))

    # Hız çizgileri (anime manga speed lines)
    rng = np.random.default_rng(sum(accent))
    for _ in range(36):
        ly = int(rng.integers(4, h - 4))
        lx0 = int(rng.integers(0, w // 2))
        lx1 = int(rng.integers(lx0 + 80, w))
        alpha_l = int(rng.integers(35, 115))
        pygame.draw.line(canvas, (*accent, alpha_l), (lx0, ly), (lx1, ly), int(rng.integers(1, 3)))

    ch, cw = crop.shape[:2]
    scale = max((h * 1.12) / ch, (w * 0.58) / cw)
    nw, nh = max(2, int(cw * scale)), max(2, int(ch * scale))
    eye_surf = pygame.transform.smoothscale(_rgba_to_surface(crop), (nw, nh))
    canvas.blit(eye_surf, ((w - nw) // 2, (h - nh) // 2))

    # Üst ve alt parlak enerji kenarlıkları
    pygame.draw.rect(canvas, (*accent, 255), (0, 0, w, 4))
    pygame.draw.rect(canvas, (255, 255, 255, 210), (0, 4, w, 2))
    pygame.draw.rect(canvas, (*accent, 255), (0, h - 4, w, 4))
    pygame.draw.rect(canvas, (255, 255, 255, 210), (0, h - 6, w, 2))

    # Şık eğimli anime paralelkenar kesimi (sağ ve sol kenar 34px eğimli!)
    slant = 34
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    poly = [(slant, 0), (w, 0), (w - slant, h), (0, h)]
    pygame.draw.polygon(mask, (255, 255, 255, 255), poly)
    canvas.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    # Eğimli kenarlara parlak beyaz-renkli şimşek hattı
    pygame.draw.line(canvas, (*accent, 255), (slant, 0), (0, h), 4)
    pygame.draw.line(canvas, (255, 255, 255, 230), (w - 2, 0), (w - slant - 2, h), 4)
    return canvas.convert_alpha()


def _load_vfx_additive(path: Path, size: int) -> pygame.Surface | None:
    """Siyah arka planlı VFX sprite'ını radyal yumuşak kenarlı olarak yükler."""
    if not path.exists():
        return None
    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        return None
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    rgb = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA).astype(np.float32)

    # Siyah gürültüyü temizle ve dairesel yumuşak kenar uygula (kare köşeler asla görünmez!)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = (size - 1) * 0.5
    dist = np.hypot(xx - cx, yy - cx) / max(cx, 1.0)
    radial = np.clip((1.0 - dist) / 0.28, 0.0, 1.0)
    radial = radial * radial * (3.0 - 2.0 * radial)

    rgb = np.maximum(0.0, rgb - 10.0) * (255.0 / 245.0)
    rgb *= radial[:, :, None]
    rgb_u8 = np.clip(rgb, 0, 255).astype(np.uint8)
    surf = pygame.image.frombuffer(rgb_u8.tobytes(), (size, size), "RGB")
    return surf.convert()


def _load_stage_bg(path: Path, target_size: tuple[int, int]) -> pygame.Surface | None:
    if not path.exists():
        return None
    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        return None
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    tw, th = target_size
    # Cover crop (aspect oranını koru, taşan kısmı kırp)
    sh, sw = rgb.shape[:2]
    scale = max(tw / sw, th / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    resized = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    cropped = resized[y0:y0 + th, x0:x0 + tw]
    return pygame.image.frombuffer(cropped.tobytes(), (tw, th), "RGB").convert()


class AssetManager:
    """Tüm karakter sprite'larını, portreleri, sahneleri, VFX dokularını ve fontları yükler."""

    def __init__(self, screen_w: int = 1280, screen_h: int = 720, overscan: int = 36) -> None:
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.overscan = overscan
        self.bg_size = (screen_w + overscan * 2, screen_h + overscan * 2)

        self.latin_bold_path = self._find_first(LATIN_BOLD_CANDIDATES)
        self.latin_reg_path = self._find_first(LATIN_REG_CANDIDATES) or self.latin_bold_path
        self.cjk_font_path = self._find_first(CJK_FONT_CANDIDATES)
        self.sym_font_path = self._find_first(SYMBOL_FONT_CANDIDATES)
        self._font_cache: dict[tuple[int, bool], SmartFont] = {}

        self.characters: dict[str, CharacterSprites] = {}
        self.stages: dict[str, pygame.Surface] = {}
        self.vfx: dict[str, pygame.Surface] = {}

        self._load_stages()
        self._load_vfx()
        self._load_characters()

    def _find_first(self, candidates: tuple[str, ...]) -> str | None:
        for cand in candidates:
            if Path(cand).exists():
                return cand
        return None

    def font(self, size: int, bold: bool = True) -> SmartFont:
        key = (size, bold)
        cached = self._font_cache.get(key)
        if cached is not None:
            return cached
        l_path = self.latin_bold_path if bold else self.latin_reg_path
        latin_f = pygame.font.Font(l_path, size) if l_path else pygame.font.SysFont("dejavusans", size, bold=bold)
        cjk_f = pygame.font.Font(self.cjk_font_path, size) if self.cjk_font_path else None
        if cjk_f is not None:
            cjk_f.set_bold(bold)
        sym_f = pygame.font.Font(self.sym_font_path, size) if self.sym_font_path else None
        sf = SmartFont(latin_f, cjk_f, sym_f)
        self._font_cache[key] = sf
        return sf

    def _load_stages(self) -> None:
        mapping = {
            "valley": VFX_DIR / "arena_stage_bg.jpg",
            "shibuya": VFX_DIR / "stage_shibuya_bg.jpg",
            "void": VFX_DIR / "infinite_void_bg.jpg",
            "shrine": VFX_DIR / "malevolent_shrine_bg.jpg",
        }
        for key, path in mapping.items():
            surf = _load_stage_bg(path, self.bg_size)
            if surf is not None:
                self.stages[key] = surf

    def _load_vfx(self) -> None:
        vfx_specs = {
            "katon": (VFX_DIR / "katon_fire_sprite.jpg", 220),
            "katon_big": (VFX_DIR / "katon_fire_sprite.jpg", 320),
            "chidori": (VFX_DIR / "chidori_orb_sprite.jpg", 200),
            "rasengan": (VFX_DIR / "rasengan_real_sprite.jpg", 200),
            "hollow_purple": (VFX_DIR / "hollow_purple_sprite.jpg", 280),
        }
        for key, (path, size) in vfx_specs.items():
            surf = _load_vfx_additive(path, size)
            if surf is not None:
                self.vfx[key] = surf

    def _load_characters(self, force_rebuild: bool = False) -> None:
        for key, spec in SPRITE_SPECS.items():
            raw_path = SPRITES_DIR / spec["raw"]
            cache_path = SPRITES_DIR / f"{key}_clean.png"
            rgba = chroma_key_clean_rgba(raw_path, cache_path, force_rebuild=force_rebuild)
            full_surf = _rgba_to_surface(rgba)

            # Hedef boya orantılı ölçekle
            target_h = spec["height"]
            fw, fh = full_surf.get_size()
            target_w = max(2, int(round(fw * (target_h / max(1, fh)))))
            scaled = pygame.transform.smoothscale(full_surf, (target_w, target_h)).convert_alpha()
            flipped = pygame.transform.flip(scaled, True, False).convert_alpha()
            white = _make_white_silhouette(scaled)
            white_flipped = pygame.transform.flip(white, True, False).convert_alpha()

            portrait = _make_portrait(rgba, spec["portrait_box"], spec["accent"], size=156)
            cutin = _make_cutin_strip(rgba, spec["cutin_box"], spec["accent"], out_size=(580, 172))

            self.characters[key] = CharacterSprites(
                key=key,
                sprite=scaled,
                sprite_flipped=flipped,
                hit_white=white,
                hit_white_flipped=white_flipped,
                portrait=portrait,
                cutin_strip=cutin,
                accent=spec["accent"],
                _tint_cache={},
            )
