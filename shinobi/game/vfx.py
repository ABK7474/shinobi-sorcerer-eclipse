"""60 FPS Anime VFX Motoru: Süper Cut-In, Alan Geçişleri, Parçacıklar, Mermiler,
Klonlar, Gölge Bağları, Su Ejderhası, Gamabunta Çağrısı, Black Flash Uzay Kırılması ve Stil Derecesi.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import List, Tuple

import pygame

from shinobi.game.assets import AssetManager


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: Tuple[int, int, int]
    gravity: float = 0.0
    additive: bool = True
    kind: str = "circle"  # "circle" | "spark" | "ring" | "smoke" | "shard"
    angle: float = 0.0
    spin: float = 0.0


@dataclass
class Afterimage:
    surf: pygame.Surface
    x: float
    y: float
    life: float
    max_life: float


@dataclass
class FloatingText:
    x: float
    y: float
    vy: float
    text: str
    color: Tuple[int, int, int]
    size: int
    life: float
    max_life: float
    outline: Tuple[int, int, int] = (10, 10, 18)


@dataclass
class SlashLine:
    x1: float
    y1: float
    x2: float
    y2: float
    color: Tuple[int, int, int]
    width: int
    life: float
    max_life: float


@dataclass
class LightningBolt:
    points: List[Tuple[float, float]]
    color: Tuple[int, int, int]
    core_color: Tuple[int, int, int]
    width: int
    life: float
    max_life: float


@dataclass
class Projectile:
    owner: str                   # "player" | "boss"
    kind: str                    # "katon_big" | "katon_small" | "rasengan" | "hollow_purple" | "suiton" | "kunai" | "curse_orb" | "fuga_arrow" | "dismantle"
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    damage: float
    color: Tuple[int, int, int]
    sprite_key: str | None = None
    piercing: bool = False
    extinguishes_fire: bool = False
    stun_sec: float = 0.0
    knockback: float = 0.0
    reflected: bool = False
    age: float = 0.0
    max_age: float = 4.2
    hit_targets: set = field(default_factory=set)
    trail: List[Tuple[float, float]] = field(default_factory=list)


@dataclass
class ShadowClone:
    x: float
    y: float
    vx: float
    life: float
    max_life: float
    hp: int = 1
    attack_cd: float = 0.4


@dataclass
class SuperCutIn:
    char_key: str
    title: str
    kanji: str
    accent: Tuple[int, int, int]
    duration: float = 0.62
    timer: float = 0.0
    from_right: bool = False

    @property
    def active(self) -> bool:
        return self.timer < self.duration

    @property
    def progress(self) -> float:
        return min(1.0, self.timer / max(0.01, self.duration))


@dataclass
class DomainTransition:
    kind: str         # "void" | "shrine" | "shatter"
    timer: float = 0.0
    duration: float = 0.65

    @property
    def active(self) -> bool:
        return self.timer < self.duration

    @property
    def progress(self) -> float:
        return min(1.0, self.timer / max(0.01, self.duration))


@dataclass
class ActiveEffect:
    """Kawarimi kütüğü, Gamabunta mührü, Kage Mane gölge bağı, Shinra Tensei dalgası gibi sahne efektleri."""
    kind: str         # "shinra_ring" | "gamabunta" | "kawarimi_log" | "kage_mane" | "black_flash_crack"
    x: float
    y: float
    target_x: float
    target_y: float
    timer: float
    duration: float
    color: Tuple[int, int, int]


class StyleRankTracker:
    """Devil May Cry / Anime Dövüş tarzı dinamik Stil Derecesi (D → S++)."""

    RANKS = [
        (0.0, "D", "DULL", (165, 175, 195)),
        (16.0, "C", "CHAKRA", (95, 200, 255)),
        (34.0, "B", "BLAZING", (80, 240, 155)),
        (54.0, "A", "AWAKENED", (255, 205, 70)),
        (76.0, "S", "SHINOBI", (255, 115, 55)),
        (100.0, "SS", "SORCERER", (215, 85, 255)),
        (128.0, "S++", "SPECIAL GRADE", (255, 45, 95)),
    ]

    def __init__(self) -> None:
        self.score: float = 0.0
        self.combo_hits: int = 0
        self.combo_timer: float = 0.0
        self.peak_score: float = 0.0
        self.recent_techniques: List[str] = []
        self.pulse: float = 0.0

    def reset(self) -> None:
        self.score = 0.0
        self.combo_hits = 0
        self.combo_timer = 0.0
        self.peak_score = 0.0
        self.recent_techniques.clear()
        self.pulse = 0.0

    def register_action(self, technique: str, base_points: float, hits: int = 1) -> None:
        # Çeşitlilik bonusu (aynı tekniği spamlamak yerine farklı teknikler S++ verir!)
        repeat_count = self.recent_techniques[-3:].count(technique)
        mult = max(0.35, 1.0 - 0.28 * repeat_count)
        self.score = min(150.0, self.score + base_points * mult)
        self.peak_score = max(self.peak_score, self.score)
        self.combo_hits += hits
        self.combo_timer = 4.2
        self.pulse = 1.0
        self.recent_techniques.append(technique)
        if len(self.recent_techniques) > 8:
            self.recent_techniques.pop(0)

    def register_hurt(self) -> None:
        self.score = max(0.0, self.score - 24.0)
        self.combo_hits = 0
        self.combo_timer = 0.0

    def update(self, dt: float) -> None:
        self.pulse = max(0.0, self.pulse - dt * 3.8)
        if self.combo_timer > 0.0:
            self.combo_timer = max(0.0, self.combo_timer - dt)
            if self.combo_timer == 0.0:
                self.combo_hits = 0
        decay = 3.2 if self.combo_timer <= 0.0 else 0.9
        self.score = max(0.0, self.score - decay * dt)

    def current_rank(self) -> Tuple[str, str, Tuple[int, int, int], float]:
        chosen = self.RANKS[0]
        next_thresh = self.RANKS[1][0]
        for idx, entry in enumerate(self.RANKS):
            if self.score >= entry[0]:
                chosen = entry
                next_thresh = self.RANKS[idx + 1][0] if idx + 1 < len(self.RANKS) else 150.0
        span = max(1.0, next_thresh - chosen[0])
        frac = min(1.0, max(0.0, (self.score - chosen[0]) / span))
        return chosen[1], chosen[2], chosen[3], frac

    def final_grade(self) -> Tuple[str, Tuple[int, int, int]]:
        chosen = self.RANKS[0]
        for entry in self.RANKS:
            if self.peak_score >= entry[0]:
                chosen = entry
        return chosen[1], chosen[3]


class VFXSystem:
    """Tüm oyun görsel efektlerini yöneten yüksek hızlı 60 FPS efekt motoru."""

    def __init__(self, assets: AssetManager, width: int = 1280, height: int = 720) -> None:
        self.assets = assets
        self.w = width
        self.h = height
        self.particles: List[Particle] = []
        self.afterimages: List[Afterimage] = []
        self.texts: List[FloatingText] = []
        self.slashes: List[SlashLine] = []
        self.bolts: List[LightningBolt] = []
        self.effects: List[ActiveEffect] = []

        self.cutin: SuperCutIn | None = None
        self.domain_transition: DomainTransition | None = None
        self.shake_power: float = 0.0
        self.shake_x: int = 0
        self.shake_y: int = 0
        self.flash_alpha: float = 0.0
        self.flash_color: Tuple[int, int, int] = (255, 255, 255)
        self.black_flash_invert: float = 0.0  # JJK Black Flash 2-frame negatif anime darbesi!
        self.speed_lines_timer: float = 0.0
        self.speed_lines_color: Tuple[int, int, int] = (255, 255, 255)

        # Sabit yarı-saydam yüzey önbelleği
        self._overlay = pygame.Surface((width, height), pygame.SRCALPHA)

    def clear(self) -> None:
        self.particles.clear()
        self.afterimages.clear()
        self.texts.clear()
        self.slashes.clear()
        self.bolts.clear()
        self.effects.clear()
        self.cutin = None
        self.domain_transition = None
        self.shake_power = 0.0
        self.flash_alpha = 0.0
        self.black_flash_invert = 0.0
        self.speed_lines_timer = 0.0

    def trigger_shake(self, power: float) -> None:
        self.shake_power = min(28.0, max(self.shake_power, power))

    def trigger_flash(self, color: Tuple[int, int, int], alpha: float = 165.0) -> None:
        self.flash_color = color
        self.flash_alpha = max(self.flash_alpha, alpha)

    def trigger_cutin(self, char_key: str, title: str, kanji: str, accent: Tuple[int, int, int], from_right: bool = False) -> None:
        self.cutin = SuperCutIn(
            char_key=char_key,
            title=title,
            kanji=kanji,
            accent=accent,
            duration=0.60,
            timer=0.0,
            from_right=from_right,
        )
        self.speed_lines_timer = 0.62
        self.speed_lines_color = accent

    def trigger_domain_transition(self, kind: str) -> None:
        self.domain_transition = DomainTransition(kind=kind, timer=0.0, duration=0.68)
        self.trigger_shake(18.0)

    def add_text(self, x: float, y: float, text: str, color: Tuple[int, int, int], size: int = 28, life: float = 0.95) -> None:
        self.texts.append(FloatingText(x=x, y=y, vy=-74.0, text=text, color=color, size=size, life=life, max_life=life))

    def add_afterimage(self, surf: pygame.Surface, x: float, y: float, life: float = 0.24) -> None:
        self.afterimages.append(Afterimage(surf=surf, x=x, y=y, life=life, max_life=life))
        if len(self.afterimages) > 24:
            self.afterimages.pop(0)

    def add_effect(self, kind: str, x: float, y: float, target_x: float, target_y: float, duration: float, color: Tuple[int, int, int]) -> None:
        self.effects.append(ActiveEffect(kind=kind, x=x, y=y, target_x=target_x, target_y=target_y, timer=0.0, duration=duration, color=color))

    def emit_burst(
        self,
        x: float,
        y: float,
        color: Tuple[int, int, int],
        count: int = 18,
        speed_range: Tuple[float, float] = (90.0, 380.0),
        size_range: Tuple[float, float] = (3.0, 9.0),
        life_range: Tuple[float, float] = (0.25, 0.65),
        gravity: float = 180.0,
        kind: str = "circle",
        additive: bool = True,
    ) -> None:
        for _ in range(count):
            ang = random.uniform(0.0, math.tau)
            spd = random.uniform(*speed_range)
            life = random.uniform(*life_range)
            self.particles.append(
                Particle(
                    x=x + random.uniform(-8, 8),
                    y=y + random.uniform(-8, 8),
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd - (55.0 if gravity > 0 else 0.0),
                    life=life,
                    max_life=life,
                    size=random.uniform(*size_range),
                    color=color,
                    gravity=gravity,
                    additive=additive,
                    kind=kind,
                    angle=ang,
                    spin=random.uniform(-6.0, 6.0),
                )
            )
        if len(self.particles) > 420:
            self.particles = self.particles[-420:]

    def emit_slash(self, cx: float, cy: float, radius: float = 95.0, color: Tuple[int, int, int] = (255, 65, 85), width: int = 6) -> None:
        ang = random.uniform(-math.pi, math.pi)
        dx = math.cos(ang) * radius
        dy = math.sin(ang) * radius
        self.slashes.append(
            SlashLine(
                x1=cx - dx, y1=cy - dy, x2=cx + dx, y2=cy + dy,
                color=color, width=width, life=0.22, max_life=0.22,
            )
        )

    def emit_lightning(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: Tuple[int, int, int] = (80, 215, 255),
        core_color: Tuple[int, int, int] = (240, 252, 255),
        segments: int = 9,
        jitter: float = 28.0,
        width: int = 4,
        life: float = 0.16,
    ) -> None:
        pts: List[Tuple[float, float]] = [(x1, y1)]
        for i in range(1, segments):
            t = i / segments
            px = x1 + (x2 - x1) * t + random.uniform(-jitter, jitter)
            py = y1 + (y2 - y1) * t + random.uniform(-jitter, jitter)
            pts.append((px, py))
        pts.append((x2, y2))
        self.bolts.append(LightningBolt(points=pts, color=color, core_color=core_color, width=width, life=life, max_life=life))

    def emit_black_flash_impact(self, cx: float, cy: float) -> None:
        """İkonik JJK Black Flash (黒閃) darbe patlaması!"""
        self.black_flash_invert = 0.14
        self.trigger_shake(24.0)
        self.trigger_flash((255, 35, 75), 185.0)
        self.speed_lines_timer = 0.45
        self.speed_lines_color = (255, 40, 80)
        for _ in range(12):
            ang = random.uniform(0.0, math.tau)
            dist = random.uniform(110.0, 290.0)
            self.emit_lightning(
                cx, cy, cx + math.cos(ang) * dist, cy + math.sin(ang) * dist,
                color=(255, 25, 65), core_color=(15, 5, 15), segments=8, jitter=34.0, width=7, life=0.34,
            )
            self.emit_lightning(
                cx, cy, cx + math.cos(ang) * dist * 0.8, cy + math.sin(ang) * dist * 0.8,
                color=(255, 90, 120), core_color=(255, 245, 250), segments=7, jitter=22.0, width=3, life=0.28,
            )
        self.emit_burst(cx, cy, (255, 30, 75), count=36, speed_range=(140, 560), size_range=(4, 11), life_range=(0.25, 0.6), gravity=60)
        self.add_effect("black_flash_crack", cx, cy, cx, cy, 0.48, (255, 35, 75))

    def update(self, dt: float) -> None:
        # Ekran sarsıntısı
        if self.shake_power > 0.25:
            mag = int(self.shake_power)
            self.shake_x = random.randint(-mag, mag)
            self.shake_y = random.randint(-mag, mag)
            self.shake_power *= math.exp(-dt * 11.5)
        else:
            self.shake_power = 0.0
            self.shake_x = 0
            self.shake_y = 0

        if self.flash_alpha > 0.0:
            self.flash_alpha = max(0.0, self.flash_alpha - dt * 520.0)
        if self.black_flash_invert > 0.0:
            self.black_flash_invert = max(0.0, self.black_flash_invert - dt)
        if self.speed_lines_timer > 0.0:
            self.speed_lines_timer = max(0.0, self.speed_lines_timer - dt)

        if self.cutin is not None:
            self.cutin.timer += dt
            if not self.cutin.active:
                self.cutin = None

        if self.domain_transition is not None:
            self.domain_transition.timer += dt
            if not self.domain_transition.active:
                self.domain_transition = None

        # Parçacıklar
        alive_p: List[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += p.gravity * dt
            p.angle += p.spin * dt
            alive_p.append(p)
        self.particles = alive_p

        # Ardıl görüntüler (afterimages)
        alive_ai: List[Afterimage] = []
        for a in self.afterimages:
            a.life -= dt
            if a.life > 0.0:
                alive_ai.append(a)
        self.afterimages = alive_ai

        # Yüzen yazılar
        alive_t: List[FloatingText] = []
        for ft in self.texts:
            ft.life -= dt
            if ft.life <= 0.0:
                continue
            ft.y += ft.vy * dt
            ft.vy *= 0.94
            alive_t.append(ft)
        self.texts = alive_t

        alive_sl: List[SlashLine] = []
        for s in self.slashes:
            s.life -= dt
            if s.life > 0.0:
                alive_sl.append(s)
        self.slashes = alive_sl

        alive_b: List[LightningBolt] = []
        for b in self.bolts:
            b.life -= dt
            if b.life > 0.0:
                alive_b.append(b)
        self.bolts = alive_b

        alive_ef: List[ActiveEffect] = []
        for ef in self.effects:
            ef.timer += dt
            if ef.timer < ef.duration:
                alive_ef.append(ef)
        self.effects = alive_ef

    def draw_back_effects(self, screen: pygame.Surface, ox: int, oy: int) -> None:
        """Karakterlerin ARKASINDA çizilen efektler (Gölge bağı, Gamabunta mührü, ardıl görüntüler)."""
        # Ardıl görüntüler (dash / chidori / black flash)
        for ai in self.afterimages:
            frac = ai.life / max(0.01, ai.max_life)
            ai.surf.set_alpha(int(175 * frac))
            screen.blit(ai.surf, (int(ai.x) + ox, int(ai.y) + oy))

        for ef in self.effects:
            p = ef.timer / max(0.01, ef.duration)
            if ef.kind == "kage_mane":
                # Yerde sürünen karanlık gölge kolu
                sx, sy = int(ef.x) + ox, int(ef.y) + oy
                tx = int(ef.x + (ef.target_x - ef.x) * min(1.0, p * 4.0)) + ox
                ty = int(ef.target_y) + oy
                pts = []
                steps = 12
                for i in range(steps + 1):
                    t = i / steps
                    px = sx + (tx - sx) * t
                    py = sy + (ty - sy) * t + math.sin(t * 14.0 + ef.timer * 12.0) * 6.0
                    pts.append((px, py))
                if len(pts) >= 2:
                    pygame.draw.lines(screen, (15, 10, 28), False, pts, 14)
                    pygame.draw.lines(screen, (145, 95, 255), False, pts, 3)
                # Hedef ayak çevresinde karanlık bağ halkası
                if p > 0.22:
                    pulse = 1.0 + 0.12 * math.sin(ef.timer * 15.0)
                    rx = int(58 * pulse)
                    ry = int(18 * pulse)
                    pygame.draw.ellipse(screen, (18, 12, 34), (tx - rx, ty - ry, rx * 2, ry * 2))
                    pygame.draw.ellipse(screen, (165, 115, 255), (tx - rx, ty - ry, rx * 2, ry * 2), 3)

            elif ef.kind == "gamabunta":
                # Dönen kızıl-altın ninja çağrı mührü (Kuchiyose!)
                cx, cy = int(ef.x) + ox, int(ef.y) + oy
                fade = 1.0 - max(0.0, (p - 0.65) / 0.35)
                rad = int(185 * min(1.0, p * 3.5))
                if rad > 10 and fade > 0.02:
                    ring_s = pygame.Surface((rad * 2 + 12, rad // 2 + 24), pygame.SRCALPHA)
                    rcx, rcy = ring_s.get_width() // 2, ring_s.get_height() // 2
                    col_a = (255, 195, 75, int(230 * fade))
                    col_b = (255, 75, 55, int(200 * fade))
                    pygame.draw.ellipse(ring_s, col_a, (6, 6, rad * 2, rad // 2 + 8), 4)
                    pygame.draw.ellipse(ring_s, col_b, (24, 12, max(4, rad * 2 - 36), max(4, rad // 2 - 4)), 2)
                    # İç yıldız çizgileri
                    for k in range(6):
                        a1 = ef.timer * 2.4 + k * (math.tau / 6)
                        a2 = a1 + math.tau / 3
                        p1 = (rcx + math.cos(a1) * (rad * 0.85), rcy + math.sin(a1) * (rad * 0.24))
                        p2 = (rcx + math.cos(a2) * (rad * 0.85), rcy + math.sin(a2) * (rad * 0.24))
                        pygame.draw.line(ring_s, col_a, p1, p2, 2)
                    screen.blit(ring_s, (cx - rcx, cy - rcy))

                    # Altın ışık sütunu
                    if p < 0.55:
                        col_h = int(520 * (1.0 - p / 0.55))
                        beam = pygame.Surface((rad, max(10, col_h)), pygame.SRCALPHA)
                        beam.fill((255, 200, 95, int(90 * (1.0 - p / 0.55))))
                        screen.blit(beam, (cx - rad // 2, cy - col_h), special_flags=pygame.BLEND_RGBA_ADD)

    def draw_projectiles(self, screen: pygame.Surface, projectiles: List[Projectile], ox: int, oy: int) -> None:
        for pr in projectiles:
            px = int(pr.x) + ox
            py = int(pr.y) + oy

            # Işıltılı iz (trail)
            if len(pr.trail) >= 2:
                for idx in range(len(pr.trail) - 1):
                    t_frac = (idx + 1) / len(pr.trail)
                    tx0, ty0 = pr.trail[idx]
                    tx1, ty1 = pr.trail[idx + 1]
                    w_line = max(2, int(pr.radius * 0.65 * t_frac))
                    col = tuple(int(c * (0.45 + 0.55 * t_frac)) for c in pr.color)
                    pygame.draw.line(screen, col, (int(tx0) + ox, int(ty0) + oy), (int(tx1) + ox, int(ty1) + oy), w_line)

            if pr.kind == "suiton":
                # Dalgalanan Su Ejderhası gövdesi
                pts = []
                dir_sign = 1.0 if pr.vx >= 0 else -1.0
                for seg in range(14):
                    sx = px - dir_sign * seg * 16.0
                    sy = py + math.sin(pr.age * 14.0 - seg * 0.55) * (20.0 + seg * 1.1)
                    pts.append((int(sx), int(sy)))
                if len(pts) >= 2:
                    pygame.draw.lines(screen, (30, 130, 235), False, pts, 32)
                    pygame.draw.lines(screen, (115, 225, 255), False, pts, 14)
                    pygame.draw.lines(screen, (230, 250, 255), False, pts[:6], 5)
                # Ejderha başı + parlak göz
                pygame.draw.circle(screen, (55, 190, 255), (px, py), int(pr.radius * 0.95))
                pygame.draw.circle(screen, (220, 250, 255), (px + int(10 * dir_sign), py - 8), 6)
                continue

            if pr.kind == "kunai":
                # Keskin metalik kunai bıçağı
                dir_s = 1 if pr.vx >= 0 else -1
                tip = (px + dir_s * 24, py)
                p_top = (px - dir_s * 6, py - 8)
                p_bot = (px - dir_s * 6, py + 8)
                tail = (px - dir_s * 22, py)
                pygame.draw.polygon(screen, (220, 232, 245), [tip, p_top, tail, p_bot])
                pygame.draw.polygon(screen, (255, 70, 90) if not pr.reflected else (110, 240, 255), [tip, p_top, tail, p_bot], 2)
                pygame.draw.circle(screen, (210, 210, 220), (px - dir_s * 26, py), 5, 2)
                continue

            if pr.kind == "fuga_arrow":
                # Sukuna'nın Fuga Ateş Oku (devasa alev mızrağı!)
                dir_s = 1 if pr.vx >= 0 else -1
                pygame.draw.line(screen, (255, 75, 25), (px - dir_s * 125, py), (px + dir_s * 42, py), 24)
                pygame.draw.line(screen, (255, 195, 70), (px - dir_s * 110, py), (px + dir_s * 46, py), 12)
                pygame.draw.line(screen, (255, 252, 235), (px - dir_s * 90, py), (px + dir_s * 48, py), 5)
                if "katon" in self.assets.vfx:
                    sp = self.assets.vfx["katon"]
                    scaled = pygame.transform.smoothscale(sp, (140, 140))
                    screen.blit(scaled, (px - 70, py - 70), special_flags=pygame.BLEND_RGB_ADD)
                continue

            if pr.kind == "dismantle":
                # Sukuna'nın uçan kavisli Dismantle kesiği
                dir_s = 1 if pr.vx >= 0 else -1
                arc_pts = [
                    (px - dir_s * 16, py - 58),
                    (px + dir_s * 14, py - 24),
                    (px + dir_s * 24, py),
                    (px + dir_s * 14, py + 24),
                    (px - dir_s * 16, py + 58),
                ]
                col = (110, 240, 255) if pr.reflected else (255, 45, 70)
                pygame.draw.lines(screen, col, False, arc_pts, 11)
                pygame.draw.lines(screen, (255, 245, 250), False, arc_pts, 4)
                continue

            # Additive VFX dokusu olan mermiler (Katon, Rasengan, Hollow Purple, Chidori)
            if pr.sprite_key and pr.sprite_key in self.assets.vfx:
                base_surf = self.assets.vfx[pr.sprite_key]
                diameter = max(48, int(pr.radius * 3.1))
                ang = (pr.age * 360.0) % 360.0
                # Hızlı dönme ve ölçekleme
                rot = pygame.transform.rotozoom(base_surf, ang, diameter / base_surf.get_width())
                rect = rot.get_rect(center=(px, py))
                screen.blit(rot, rect, special_flags=pygame.BLEND_RGB_ADD)
                # Parlak enerji çekirdeği
                pygame.draw.circle(screen, (255, 255, 255), (px, py), max(6, int(pr.radius * 0.28)))
            else:
                # Özel Derece Lanet küresi vb.
                r = int(pr.radius)
                glow_s = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
                pygame.draw.circle(glow_s, (*pr.color, 95), (r * 2, r * 2), int(r * 1.8))
                pygame.draw.circle(glow_s, (*pr.color, 215), (r * 2, r * 2), r)
                pygame.draw.circle(glow_s, (250, 235, 255, 255), (r * 2, r * 2), max(4, int(r * 0.48)))
                screen.blit(glow_s, (px - r * 2, py - r * 2), special_flags=pygame.BLEND_RGBA_ADD)

    def draw_front_effects(self, screen: pygame.Surface, ox: int, oy: int) -> None:
        """Karakterlerin ÖNÜNDE çizilen tüm efektler (Parçacıklar, şimşekler, kesikler, kütük, Shinra halkası)."""
        # Özel ön sahne efektleri
        for ef in self.effects:
            p = ef.timer / max(0.01, ef.duration)
            cx, cy = int(ef.x) + ox, int(ef.y) + oy
            if ef.kind == "shinra_ring":
                for ring_i in range(3):
                    rp = max(0.0, p - ring_i * 0.14)
                    if rp <= 0.0:
                        continue
                    rad = int(35 + rp * 540)
                    alpha = int(max(0.0, (1.0 - rp) * 230))
                    w = max(2, int(14 * (1.0 - rp)))
                    ring_s = pygame.Surface((rad * 2 + 8, rad * 2 + 8), pygame.SRCALPHA)
                    pygame.draw.circle(ring_s, (175, 235, 255, alpha), (rad + 4, rad + 4), rad, w)
                    pygame.draw.circle(ring_s, (255, 255, 255, min(255, alpha + 30)), (rad + 4, rad + 4), max(2, rad - 6), max(1, w // 3))
                    screen.blit(ring_s, (cx - rad - 4, cy - rad - 4))

            elif ef.kind == "kawarimi_log":
                # Dönen ahşap Kawarimi kütüğü
                drop_y = cy - 45 + int(85 * min(1.0, p * 2.6))
                fade = 1.0 - max(0.0, (p - 0.65) / 0.35)
                log_s = pygame.Surface((74, 42), pygame.SRCALPHA)
                pygame.draw.rect(log_s, (132, 84, 44, int(255 * fade)), (6, 8, 62, 26), border_radius=8)
                pygame.draw.rect(log_s, (82, 48, 22, int(255 * fade)), (6, 8, 62, 26), 3, border_radius=8)
                pygame.draw.ellipse(log_s, (192, 145, 92, int(255 * fade)), (56, 9, 14, 24))
                pygame.draw.line(log_s, (92, 56, 28, int(255 * fade)), (18, 16), (48, 16), 2)
                pygame.draw.line(log_s, (92, 56, 28, int(255 * fade)), (24, 24), (52, 24), 2)
                rot = pygame.transform.rotate(log_s, p * 280.0)
                screen.blit(rot, rot.get_rect(center=(cx, drop_y)))

            elif ef.kind == "black_flash_crack":
                # Uzay çatlağı yıldızı
                fade = 1.0 - p
                rad = int(65 + p * 185)
                for k in range(8):
                    ang = k * (math.tau / 8) + 0.25
                    ex = cx + int(math.cos(ang) * rad)
                    ey = cy + int(math.sin(ang) * rad)
                    pygame.draw.line(screen, (12, 4, 14), (cx, cy), (ex, ey), max(2, int(10 * fade)))
                    pygame.draw.line(screen, (255, 35, 75), (cx, cy), (ex, ey), max(1, int(4 * fade)))

        # Parçacıklar
        for pt in self.particles:
            frac = pt.life / max(0.01, pt.max_life)
            px, py = int(pt.x) + ox, int(pt.y) + oy
            sz = max(1, int(pt.size * (0.35 + 0.65 * frac)))
            col = tuple(int(c * min(1.0, 0.35 + 0.85 * frac)) for c in pt.color)
            if pt.kind == "spark":
                ex = int(px - pt.vx * 0.032)
                ey = int(py - pt.vy * 0.032)
                pygame.draw.line(screen, col, (px, py), (ex, ey), max(2, sz // 2))
            elif pt.kind == "smoke":
                sm = pygame.Surface((sz * 2 + 2, sz * 2 + 2), pygame.SRCALPHA)
                pygame.draw.circle(sm, (*pt.color, int(145 * frac)), (sz + 1, sz + 1), sz)
                screen.blit(sm, (px - sz - 1, py - sz - 1))
            elif pt.kind == "shard":
                pts = [
                    (px + math.cos(pt.angle) * sz * 1.6, py + math.sin(pt.angle) * sz * 1.6),
                    (px + math.cos(pt.angle + 2.2) * sz, py + math.sin(pt.angle + 2.2) * sz),
                    (px + math.cos(pt.angle + 4.3) * sz * 1.2, py + math.sin(pt.angle + 4.3) * sz * 1.2),
                ]
                pygame.draw.polygon(screen, col, pts)
            else:
                pygame.draw.circle(screen, col, (px, py), sz)
                if pt.additive and sz >= 4:
                    pygame.draw.circle(screen, (255, 255, 255), (px, py), max(1, sz // 2))

        # Kesik çizgileri (Malevolent Shrine / Dismantle / Kılıç)
        for sl in self.slashes:
            frac = sl.life / max(0.01, sl.max_life)
            w = max(1, int(sl.width * frac))
            p1 = (int(sl.x1) + ox, int(sl.y1) + oy)
            p2 = (int(sl.x2) + ox, int(sl.y2) + oy)
            pygame.draw.line(screen, sl.color, p1, p2, w + 4)
            pygame.draw.line(screen, (255, 250, 255), p1, p2, max(1, w))

        # Elektrik / Black Flash şimşekleri
        for b in self.bolts:
            frac = b.life / max(0.01, b.max_life)
            pts = [(int(px) + ox, int(py) + oy) for px, py in b.points]
            if len(pts) >= 2:
                pygame.draw.lines(screen, b.color, False, pts, max(2, int((b.width + 4) * frac)))
                pygame.draw.lines(screen, b.core_color, False, pts, max(1, int(b.width * 0.55 * frac)))

        # Anime hız çizgileri (ekran kenarlarından merkeze!)
        if self.speed_lines_timer > 0.0:
            alpha = int(min(1.0, self.speed_lines_timer * 2.2) * 125)
            self._overlay.fill((0, 0, 0, 0))
            cx, cy = self.w // 2, self.h // 2
            for k in range(28):
                ang = k * (math.tau / 28) + self.speed_lines_timer * 2.5
                r0 = 420 + (k % 3) * 55
                r1 = 820
                p0 = (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
                p1 = (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
                pygame.draw.line(self._overlay, (*self.speed_lines_color, alpha), p0, p1, 3)
            screen.blit(self._overlay, (0, 0))

        # Black Flash 2-kare negatif/yüksek kontrast anime darbe filtresi!
        if self.black_flash_invert > 0.0:
            self._overlay.fill((12, 0, 18, 175))
            screen.blit(self._overlay, (0, 0))
            for b in self.bolts:
                pts = [(int(px) + ox, int(py) + oy) for px, py in b.points]
                if len(pts) >= 2:
                    pygame.draw.lines(screen, (255, 30, 75), False, pts, 9)
                    pygame.draw.lines(screen, (255, 255, 255), False, pts, 3)

        # Alan geçiş animasyonu (Infinite Void küresi / Malevolent Shrine perdesi / Cam Kırılması)
        if self.domain_transition is not None:
            dt_ef = self.domain_transition
            p = dt_ef.progress
            self._overlay.fill((0, 0, 0, 0))
            if dt_ef.kind == "void":
                rad = int(p * 960)
                alpha = int((1.0 - p) * 235)
                pygame.draw.circle(self._overlay, (140, 230, 255, alpha), (self.w // 2, self.h // 2), rad, 18)
                pygame.draw.circle(self._overlay, (255, 255, 255, alpha), (self.w // 2, self.h // 2), max(4, rad - 16), 5)
            elif dt_ef.kind == "shrine":
                wave_y = int(self.h * (1.0 - p))
                alpha = int((1.0 - p) * 210)
                pygame.draw.rect(self._overlay, (175, 12, 32, alpha), (0, wave_y, self.w, self.h - wave_y))
                pygame.draw.line(self._overlay, (255, 120, 140, 255), (0, wave_y), (self.w, wave_y), 6)
            else:
                # Shatter flash
                alpha = int((1.0 - p) * 220)
                self._overlay.fill((255, 245, 255, alpha))
            screen.blit(self._overlay, (0, 0))

        # Ekran flaşı
        if self.flash_alpha > 2.0:
            self._overlay.fill((*self.flash_color, int(min(220, self.flash_alpha))))
            screen.blit(self._overlay, (0, 0))

        # Yüzen hasar / COUNTER BREAK / CRIT yazıları (Cut-in yokken çiz, ekran sınırına kelepçele!)
        if self.cutin is None:
            for ft in self.texts:
                frac = ft.life / max(0.01, ft.max_life)
                font = self.assets.font(ft.size, bold=True)
                txt = font.render(ft.text, True, ft.color)
                out = font.render(ft.text, True, ft.outline)
                alpha = int(min(1.0, frac * 2.2) * 255)
                txt.set_alpha(alpha)
                out.set_alpha(alpha)
                tx = int(ft.x) + ox - txt.get_width() // 2
                tx = max(18, min(self.w - txt.get_width() - 18, tx))
                ty = max(18, int(ft.y) + oy - txt.get_height() // 2)
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):
                    screen.blit(out, (tx + dx, ty + dy))
                screen.blit(txt, (tx, ty))

        # Süper Cut-In Overlay (En üst katman!)
        if self.cutin is not None:
            self._draw_super_cutin(screen, self.cutin)

    def _draw_super_cutin(self, screen: pygame.Surface, ci: SuperCutIn) -> None:
        p = ci.progress
        # Giriş / bekleme / çıkış yumuşatması
        if p < 0.16:
            ease = 1.0 - (1.0 - p / 0.16) ** 3
            slide = ease
            alpha_f = ease
        elif p < 0.78:
            slide = 1.0
            alpha_f = 1.0
        else:
            out_t = (p - 0.78) / 0.22
            slide = 1.0 + out_t * 0.35
            alpha_f = 1.0 - out_t

        # Sinematik siyah üst/alt şeritler + hafif karartma
        self._overlay.fill((4, 6, 14, int(135 * alpha_f)))
        bar_h = int(68 * alpha_f)
        pygame.draw.rect(self._overlay, (0, 0, 0, 245), (0, 0, self.w, bar_h))
        pygame.draw.rect(self._overlay, (0, 0, 0, 245), (0, self.h - bar_h, self.w, bar_h))
        screen.blit(self._overlay, (0, 0))

        # Yatay eğimli göz portresi bandı
        band_y = self.h // 2 - 92
        ch_assets = self.assets.characters.get(ci.char_key)
        if ch_assets is not None:
            strip = ch_assets.cutin_strip
            if ci.from_right:
                sx = int(self.w - (self.w * 0.56) * slide)
            else:
                sx = int(-strip.get_width() + (strip.get_width() + 72) * slide)

            # Tam ekran ince enerji şeridi
            ribbon = pygame.Surface((self.w, 178), pygame.SRCALPHA)
            ribbon.fill((*ci.accent, int(72 * alpha_f)))
            pygame.draw.rect(ribbon, (*ci.accent, int(235 * alpha_f)), (0, 0, self.w, 4))
            pygame.draw.rect(ribbon, (*ci.accent, int(235 * alpha_f)), (0, 174, self.w, 4))
            screen.blit(ribbon, (0, band_y - 3))

            strip_copy = strip.copy()
            strip_copy.set_alpha(int(255 * alpha_f))
            screen.blit(strip_copy, (sx, band_y))

        # Dev Kanji + Teknik Başlığı (portrenin karşı tarafında)
        kanji_font = self.assets.font(52, bold=True)
        title_font = self.assets.font(26, bold=True)
        k_surf = kanji_font.render(ci.kanji, True, (255, 255, 255))
        k_glow = kanji_font.render(ci.kanji, True, ci.accent)
        t_surf = title_font.render(ci.title.upper(), True, ci.accent)
        t_shd = title_font.render(ci.title.upper(), True, (8, 8, 16))

        a255 = int(255 * alpha_f)
        for s in (k_surf, k_glow, t_surf, t_shd):
            s.set_alpha(a255)

        if ci.from_right:
            tx = 78
        else:
            tx = max(680, self.w - max(k_surf.get_width(), t_surf.get_width()) - 64)
        ty = band_y + 26

        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            screen.blit(k_glow, (tx + dx, ty + dy))
        screen.blit(k_surf, (tx, ty))
        screen.blit(t_shd, (tx + 2, ty + 78))
        screen.blit(t_surf, (tx, ty + 76))
