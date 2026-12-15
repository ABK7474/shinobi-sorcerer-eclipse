"""SHINOBI & SORCERER: ECLIPSE — Ana 60 FPS 2D Anime Dövüş Oyunu Motoru."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
import pygame

from shinobi.config import DEFAULT_CAMERA_INDEX, MODEL_PATH, SEALS

SEAL_BY_ID = {s.id: s for s in SEALS}
from shinobi.game.assets import AssetManager
from shinobi.game.audio import GameAudio
from shinobi.game.story import (
    CHAPTERS,
    TECHNIQUE_BY_NAME,
    TECHNIQUE_CATALOG,
    ChapterSpec,
    DialogueLine,
)
from shinobi.game.vfx import (
    Projectile,
    ShadowClone,
    StyleRankTracker,
    VFXSystem,
)
from shinobi.game_vision import JutsuEvent, VisionBridge, VisionSnapshot

SCREEN_W = 1280
SCREEN_H = 720
GROUND_Y = 648
FPS = 60

HOTKEY_TO_JUTSU: dict[int, str] = {
    pygame.K_1: "Kage Bunshin no Jutsu",
    pygame.K_2: "Katon: Housenka",
    pygame.K_3: "Chidori",
    pygame.K_4: "Rasengan",
    pygame.K_5: "Katon: Goukakyuu no Jutsu",
    pygame.K_6: "Infinite Void",
    pygame.K_7: "Malevolent Shrine",
    pygame.K_8: "Hollow Purple",
    pygame.K_9: "Black Flash",
    pygame.K_0: "Shinra Tensei",
    pygame.K_q: "Kage Mane no Jutsu",
    pygame.K_w: "Kawarimi no Jutsu",
    pygame.K_e: "Suiton: Suiryuudan no Jutsu",
    pygame.K_r: "Kuchiyose no Jutsu",
}


def _draw_text_shadow(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    pos: Tuple[int, int],
    color: Tuple[int, int, int],
    shadow: Tuple[int, int, int] = (8, 8, 16),
    center: bool = False,
    right: bool = False,
    offset: int = 2,
) -> pygame.Rect:
    txt = font.render(text, True, color)
    shd = font.render(text, True, shadow)
    x, y = pos
    if center:
        x -= txt.get_width() // 2
        y -= txt.get_height() // 2
    elif right:
        x -= txt.get_width()
    surface.blit(shd, (x + offset, y + offset))
    surface.blit(txt, (x, y))
    return pygame.Rect(x, y, txt.get_width(), txt.get_height())


def _draw_skewed_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    frac: float,
    fill_color: Tuple[int, int, int],
    bg_color: Tuple[int, int, int] = (16, 18, 30),
    border_color: Tuple[int, int, int] = (145, 165, 200),
    trail_frac: float | None = None,
    trail_color: Tuple[int, int, int] = (230, 85, 95),
    skew: int = 12,
    flip_fill: bool = False,
) -> None:
    x, y, w, h = rect
    frac = max(0.0, min(1.0, frac))

    def _poly(px: int, pw: int) -> list[Tuple[int, int]]:
        return [
            (px + skew, y),
            (px + pw + skew, y),
            (px + pw, y + h),
            (px, y + h),
        ]

    # Arka plan
    pygame.draw.polygon(surface, bg_color, _poly(x, w))

    # Gecikmeli hasar barı (anime fighting game trailing health bar!)
    if trail_frac is not None and trail_frac > frac:
        tw = int(w * max(0.0, min(1.0, trail_frac)))
        if tw > 1:
            tx = x + (w - tw) if flip_fill else x
            pygame.draw.polygon(surface, trail_color, _poly(tx, tw))

    # Ana dolgu
    fw = int(w * frac)
    if fw > 1:
        fx = x + (w - fw) if flip_fill else x
        pygame.draw.polygon(surface, fill_color, _poly(fx, fw))
        # Üst parlaklık şeridi
        hi_h = max(2, h // 3)
        hi_col = tuple(min(255, c + 55) for c in fill_color)
        hi_poly = [
            (fx + skew, y + 1),
            (fx + fw + skew - 2, y + 1),
            (fx + fw + skew - 4, y + hi_h),
            (fx + skew - 2, y + hi_h),
        ]
        pygame.draw.polygon(surface, hi_col, hi_poly)

    pygame.draw.polygon(surface, border_color, _poly(x, w), 2)


@dataclass
class FighterState:
    sprite_key: str
    name: str
    x: float
    y: float
    home_x: float
    facing_right: bool
    hp: float
    max_hp: float
    display_hp: float
    chakra: float = 100.0
    max_chakra: float = 100.0
    ultimate: float = 0.0
    max_ultimate: float = 100.0

    vx: float = 0.0
    vy: float = 0.0
    anim_t: float = 0.0
    hit_flash: float = 0.0
    invuln_timer: float = 0.0
    stun_timer: float = 0.0
    bind_timer: float = 0.0
    attack_pose_timer: float = 0.0
    dash_timer: float = 0.0
    dash_target_x: float = 0.0
    dash_kind: str = ""
    dash_hit_done: bool = False
    hand_orb: str | None = None
    hand_orb_timer: float = 0.0
    aura_color: Tuple[int, int, int] | None = None
    aura_timer: float = 0.0

    # Boss AI durumları
    ai_timer: float = 1.6
    charge_timer: float = 0.0
    charge_max: float = 1.5
    charge_attack: str = ""
    domain_clash_used: bool = False


class ShinobiSorcererGame:
    """Ana oyun sınıfı: Menü, Hikaye, Savaş, Alan Çarpışması, Antrenman ve Teknik Kitabı."""

    def __init__(
        self,
        enable_camera: bool = True,
        enable_audio: bool = True,
        start_mode: str = "title",
        camera_index: int = DEFAULT_CAMERA_INDEX,
    ) -> None:
        pygame.init()
        pygame.display.set_caption("SHINOBI & SORCERER: ECLIPSE — El Mührü Anime Dövüş Oyunu")
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()

        self.assets = AssetManager(SCREEN_W, SCREEN_H, overscan=36)
        self.audio = GameAudio(enabled=enable_audio)
        self.vfx = VFXSystem(self.assets, SCREEN_W, SCREEN_H)
        self.style = StyleRankTracker()

        self.enable_camera = enable_camera
        self.vision: VisionBridge | None = None
        if enable_camera:
            self.vision = VisionBridge(
                model_path=MODEL_PATH,
                camera_index=camera_index,
                pip_size=(184, 126),
            )
            self.vision.start()

        self.snapshot = VisionSnapshot(None, None, 0.0, [], 0.0, False, False, 0.0)
        self._last_seen_seal: str | None = None

        # Oyun durum makinesi
        # "TITLE" | "CUTSCENE" | "FIGHTING" | "DOMAIN_CLASH" | "STAGE_CLEAR" | "VICTORY" | "GAME_OVER" | "GRIMOIRE"
        self.state: str = "TITLE"
        self.prev_state_for_grimoire: str = "TITLE"
        self.is_training: bool = False
        self.chapter_idx: int = 0
        self.training_boss_idx: int = 0
        self.active_chapter: ChapterSpec = CHAPTERS[0]

        # Menü
        self.menu_items = [
            ("HİKAYE MODU", "3 Bölüm • Gölge Vadisi'nden Sukuna'ya"),
            ("ANTRENMAN ARENASI", "Sınırsız Çakra • Tüm 14 Mührü Dene"),
            ("TEKNİK KİTABI", "14 Naruto & JJK Jutsu Rehberi"),
            ("ÇIKIŞ", "Oyundan Ayrıl"),
        ]
        self.menu_idx: int = 0
        self.menu_rects: List[pygame.Rect] = []
        self.global_t: float = 0.0
        self.show_quick_moves: bool = False

        # Diyalog sahnesi
        self.cutscene_lines: tuple[DialogueLine, ...] = ()
        self.cutscene_idx: int = 0
        self.cutscene_char_progress: float = 0.0
        self.cutscene_after_state: str = "FIGHTING"
        self.cutscene_chapter: ChapterSpec = CHAPTERS[0]
        self._blip_acc: float = 0.0

        # Savaş varlıkları
        self.hero: FighterState = self._make_hero()
        self.boss: FighterState = self._make_boss(CHAPTERS[0])
        self.projectiles: List[Projectile] = []
        self.clones: List[ShadowClone] = []
        self.active_domain: str | None = None       # "void" | "shrine" | None
        self.domain_timer: float = 0.0
        self.shrine_tick: float = 0.0
        self.katon_breath_window: float = 0.0
        self.katon_supercharged: bool = False
        self.hitstop_timer: float = 0.0
        self.fight_elapsed: float = 0.0

        # İstatistikler
        self.stat_counter_breaks: int = 0
        self.stat_reflections: int = 0
        self.stat_jutsus_cast: int = 0
        self.stat_peak_sps: float = 0.0
        self.stat_max_combo: int = 0

        # Alan Çarpışması (Domain Clash)
        self.clash_meter: float = 0.48
        self.clash_timer: float = 0.0
        self.clash_max_time: float = 7.0
        self.clash_pulse: float = 0.0

        # Menü ortam parçacıkları
        self.ambient_embers: List[List[float]] = [
            [random.uniform(0, SCREEN_W), random.uniform(0, SCREEN_H), random.uniform(-18, 18), random.uniform(-45, -14), random.uniform(2, 5), random.choice([0, 1])]
            for _ in range(44)
        ]

        self.running: bool = True
        self.audio.play_bgm("menu")

        if start_mode == "story":
            self.start_story()
        elif start_mode == "training":
            self.start_training()

    def _make_hero(self) -> FighterState:
        return FighterState(
            sprite_key="hero",
            name="RENJI",
            x=285.0,
            y=float(GROUND_Y),
            home_x=285.0,
            facing_right=True,
            hp=100.0,
            max_hp=100.0,
            display_hp=100.0,
            chakra=100.0,
            max_chakra=100.0,
            ultimate=35.0 if not self.is_training else 100.0,
            max_ultimate=100.0,
        )

    def _make_boss(self, ch: ChapterSpec) -> FighterState:
        return FighterState(
            sprite_key=ch.boss_key,
            name=ch.boss_name,
            x=995.0,
            y=float(GROUND_Y),
            home_x=995.0,
            facing_right=False,
            hp=float(ch.boss_hp),
            max_hp=float(ch.boss_hp),
            display_hp=float(ch.boss_hp),
            ai_timer=1.8,
        )

    def current_chapter(self) -> ChapterSpec:
        return self.active_chapter

    # ------------------------------------------------------------------ Akış geçişleri
    def start_story(self) -> None:
        self.is_training = False
        self.chapter_idx = 0
        self.stat_counter_breaks = 0
        self.stat_reflections = 0
        self.stat_jutsus_cast = 0
        self.stat_peak_sps = 0.0
        self.stat_max_combo = 0
        self._start_chapter_intro(0)

    def start_training(self) -> None:
        self.is_training = True
        self.training_boss_idx = 0
        self._begin_fight(CHAPTERS[0])

    def _start_chapter_intro(self, idx: int) -> None:
        self.chapter_idx = idx
        ch = CHAPTERS[idx]
        self.cutscene_chapter = ch
        self.cutscene_lines = ch.intro_dialogue
        self.cutscene_idx = 0
        self.cutscene_char_progress = 0.0
        self.cutscene_after_state = "FIGHTING"
        self.state = "CUTSCENE"
        self.vfx.clear()
        self.audio.play_bgm("menu")

    def _start_chapter_outro(self) -> None:
        ch = self.current_chapter()
        self.cutscene_chapter = ch
        self.cutscene_lines = ch.outro_dialogue
        self.cutscene_idx = 0
        self.cutscene_char_progress = 0.0
        self.cutscene_after_state = "VICTORY" if self.chapter_idx >= len(CHAPTERS) - 1 else "STAGE_CLEAR"
        self.state = "CUTSCENE"
        self.audio.play_bgm("menu")

    def _begin_fight(self, ch: ChapterSpec) -> None:
        self.active_chapter = ch
        self.state = "FIGHTING"
        self.hero = self._make_hero()
        self.boss = self._make_boss(ch)
        self.projectiles.clear()
        self.clones.clear()
        self.vfx.clear()
        self.style.reset()
        self.active_domain = None
        self.domain_timer = 0.0
        self.katon_breath_window = 0.0
        self.katon_supercharged = False
        self.hitstop_timer = 0.0
        self.fight_elapsed = 0.0
        self.audio.play_bgm(ch.bgm_key)
        self.vfx.add_text(SCREEN_W // 2, 260, "BAŞLA!  戦闘開始", (255, 225, 95), size=44, life=1.2)
        self.audio.play("cutin_boom", 0.7)

    def start_domain_clash(self) -> None:
        """Final Boss Sukuna %55 HP altına düştüğünde başlar!"""
        self.boss.domain_clash_used = True
        self.boss.charge_timer = 0.0
        self.boss.charge_attack = ""
        self.projectiles.clear()
        self.vfx.texts.clear()
        self.state = "DOMAIN_CLASH"
        self.clash_meter = 0.48
        self.clash_timer = 0.0
        self.clash_pulse = 1.0
        self.vfx.trigger_cutin("boss_sukuna", "Malevolent Shrine!", "領域展開・伏魔御廚子", (255, 40, 75), from_right=True)
        self.audio.play("shrine_open", 0.95)
        self.vfx.trigger_shake(20.0)
        if self.vision is not None:
            self.vision.set_breath_listening(True)

    # ------------------------------------------------------------------ Teknik Uygulama (14 Jutsu)
    def trigger_jutsu(self, name: str, sps: float = 1.6) -> None:
        spec = TECHNIQUE_BY_NAME.get(name)
        if spec is None:
            return
        if self.state == "DOMAIN_CLASH":
            # Alan çarpışmasında herhangi bir teknik/mühür çarpışma barını ileri iter!
            boost = 0.24 if spec.is_domain else 0.14
            self.clash_meter = min(1.0, self.clash_meter + boost)
            self.clash_pulse = 1.0
            self.audio.play("seal_snap", 0.9)
            self.vfx.trigger_shake(9.0)
            self.vfx.add_text(SCREEN_W // 2 - 140, 290, f"+{int(boost * 100)}% ALAN GÜCÜ!", spec.accent, size=26, life=0.65)
            return

        if self.state != "FIGHTING":
            return

        # Çakra ve Ultimate kontrolü (Antrenman modunda sınırsız!)
        if not self.is_training:
            if spec.is_domain and self.hero.ultimate < 99.5:
                self.vfx.add_text(self.hero.x, self.hero.y - 250, "ALAN BARI %100 OLMALI!", (255, 110, 110), size=22, life=0.9)
                self.audio.play("block", 0.6)
                return
            if self.hero.chakra < spec.chakra_cost:
                self.vfx.add_text(self.hero.x, self.hero.y - 250, "YETERSİZ ÇAKRA! (Kage Bunshin / Kawarimi yap)", (255, 165, 85), size=20, life=0.95)
                self.audio.play("block", 0.6)
                return
            self.hero.chakra = max(0.0, self.hero.chakra - spec.chakra_cost)
            if spec.is_domain:
                self.hero.ultimate = 0.0

        self.stat_jutsus_cast += 1
        self.stat_peak_sps = max(self.stat_peak_sps, sps)
        speed_mult = 1.0 + min(0.45, max(0.0, (sps - 1.4) * 0.16))
        domain_mult = 1.50 if self.active_domain == "void" else 1.0
        dmg_mult = speed_mult * domain_mult

        self.hero.attack_pose_timer = 0.42
        self.hero.aura_color = spec.accent
        self.hero.aura_timer = 0.55
        self.audio.play("seal_snap", 0.65)

        hx, hy = self.hero.x + 68, self.hero.y - 155
        bx, by = self.boss.x, self.boss.y - 145

        # ---- 1. Kage Bunshin no Jutsu ----
        if name == "Kage Bunshin no Jutsu":
            self.audio.play("poof", 0.85)
            self.hero.chakra = min(self.hero.max_chakra, self.hero.chakra + 16.0)
            self.hero.ultimate = min(100.0, self.hero.ultimate + 8.0)
            self.clones.clear()
            for idx, off in enumerate((75, 138)):
                cx = self.hero.x + off
                self.clones.append(ShadowClone(x=cx, y=float(GROUND_Y), vx=260.0 + idx * 45.0, life=5.5, max_life=5.5))
                self.vfx.emit_burst(cx, GROUND_Y - 120, (220, 235, 250), count=16, speed_range=(60, 210), size_range=(10, 22), life_range=(0.25, 0.55), gravity=-30, kind="smoke", additive=False)
            self.vfx.add_text(self.hero.x + 40, self.hero.y - 265, "KAGE BUNSHIN! +16 ÇAKRA", spec.accent, size=24)
            self.style.register_action(name, 10.0, hits=1)

        # ---- 2. Katon: Housenka ----
        elif name == "Katon: Housenka":
            self.audio.play("fire_whoosh", 0.72)
            for vy_off, delay_x in ((-85.0, 0), (0.0, 28), (70.0, 12)):
                self.projectiles.append(
                    Projectile(
                        owner="player", kind="katon_small", x=hx + delay_x, y=hy + vy_off * 0.12,
                        vx=680.0, vy=vy_off * 0.45, radius=24.0, damage=20.0 * dmg_mult,
                        color=(255, 125, 40), sprite_key="katon",
                    )
                )
            self.vfx.emit_burst(hx, hy, (255, 145, 50), count=16, speed_range=(100, 320), size_range=(3, 7))
            self.style.register_action(name, 12.0, hits=1)

        # ---- 3. Chidori ----
        elif name == "Chidori":
            self.audio.play("chidori", 0.90)
            self.audio.play("cutin_boom", 0.65)
            self.vfx.trigger_cutin("hero", "Chidori!", spec.kanji, spec.accent, from_right=False)
            self.hero.dash_timer = 0.42
            self.hero.dash_target_x = max(self.hero.home_x + 120, self.boss.x - 115)
            self.hero.dash_kind = "chidori"
            self.hero.dash_hit_done = False
            self.hero.hand_orb = "chidori"
            self.hero.hand_orb_timer = 0.55
            self.hero.invuln_timer = max(self.hero.invuln_timer, 0.55)
            self.vfx.emit_lightning(hx, hy, bx, by, color=(80, 220, 255), width=5, life=0.22)
            self.style.register_action(name, 20.0, hits=1)

        # ---- 4. Rasengan ----
        elif name == "Rasengan":
            self.audio.play("rasengan_boom", 0.88)
            self.vfx.trigger_cutin("hero", "Rasengan!", spec.kanji, spec.accent, from_right=False)
            self.hero.hand_orb = "rasengan"
            self.hero.hand_orb_timer = 0.38
            self.projectiles.append(
                Projectile(
                    owner="player", kind="rasengan", x=hx + 22, y=hy,
                    vx=640.0, vy=0.0, radius=44.0, damage=68.0 * dmg_mult,
                    color=(75, 205, 255), sprite_key="rasengan",
                    stun_sec=1.25, knockback=115.0,
                )
            )
            self.vfx.emit_burst(hx, hy, (90, 215, 255), count=22, speed_range=(120, 360), size_range=(3, 8))
            self.style.register_action(name, 18.0, hits=1)

        # ---- 5. Katon: Goukakyuu no Jutsu ----
        elif name == "Katon: Goukakyuu no Jutsu":
            self.audio.play("fire_whoosh", 0.95)
            self.audio.play("cutin_boom", 0.72)
            self.vfx.trigger_cutin("hero", "Katon: Goukakyuu!", spec.kanji, spec.accent, from_right=False)
            self.katon_breath_window = 1.6
            self.katon_supercharged = self.snapshot.breath_blowing
            bonus = 1.65 if self.katon_supercharged else 1.0
            rad = 78.0 if self.katon_supercharged else 58.0
            self.projectiles.append(
                Projectile(
                    owner="player", kind="katon_big", x=hx + 34, y=hy - 8,
                    vx=530.0, vy=0.0, radius=rad, damage=96.0 * dmg_mult * bonus,
                    color=(255, 95, 25), sprite_key="katon_big",
                    knockback=95.0,
                )
            )
            if self.katon_supercharged:
                self.vfx.add_text(hx + 70, hy - 80, "ÜFLEME SÜPER ATEŞ x1.65!", (255, 215, 70), size=28)
            else:
                self.vfx.add_text(hx + 70, hy - 80, "MİKROFONA ÜFLE = SÜPER ATEŞ!", (255, 180, 95), size=20)
            self.vfx.emit_burst(hx, hy, (255, 110, 35), count=32, speed_range=(120, 440), size_range=(5, 12))
            self.style.register_action(name, 26.0, hits=1)

        # ---- 6. Infinite Void ----
        elif name == "Infinite Void":
            self.audio.play("void_open", 0.95)
            self.audio.play("cutin_boom", 0.85)
            self.vfx.trigger_cutin("hero", "Infinite Void", spec.kanji, spec.accent, from_right=False)
            self.vfx.trigger_domain_transition("void")
            self.active_domain = "void"
            self.domain_timer = 6.2
            self.boss.stun_timer = max(self.boss.stun_timer, 6.2)
            self.boss.charge_timer = 0.0
            self.boss.charge_attack = ""
            self.projectiles = [p for p in self.projectiles if p.owner == "player"]
            self.vfx.add_text(SCREEN_W // 2, 235, "ALAN AÇILIMI: SONSUZ BOŞLUK!", (145, 235, 255), size=34, life=1.5)
            self.style.register_action(name, 34.0, hits=1)

        # ---- 7. Malevolent Shrine ----
        elif name == "Malevolent Shrine":
            self.audio.play("shrine_open", 0.95)
            self.audio.play("cutin_boom", 0.85)
            self.vfx.trigger_cutin("hero", "Malevolent Shrine", spec.kanji, spec.accent, from_right=False)
            self.vfx.trigger_domain_transition("shrine")
            self.active_domain = "shrine"
            self.domain_timer = 6.2
            self.shrine_tick = 0.08
            self.vfx.add_text(SCREEN_W // 2, 235, "ALAN AÇILIMI: KÖTÜCÜL TAPINAK!", (255, 65, 90), size=34, life=1.5)
            self.style.register_action(name, 34.0, hits=1)

        # ---- 8. Hollow Purple ----
        elif name == "Hollow Purple":
            self.audio.play("hollow_purple", 0.95)
            self.audio.play("cutin_boom", 0.80)
            self.vfx.trigger_cutin("hero", "Hollow Purple!", spec.kanji, spec.accent, from_right=False)
            self.projectiles.append(
                Projectile(
                    owner="player", kind="hollow_purple", x=hx + 40, y=hy - 12,
                    vx=590.0, vy=0.0, radius=74.0, damage=125.0 * dmg_mult,
                    color=(205, 80, 255), sprite_key="hollow_purple",
                    piercing=True, knockback=145.0, stun_sec=1.0,
                )
            )
            self.vfx.trigger_shake(16.0)
            self.vfx.emit_burst(hx, hy, (205, 85, 255), count=34, speed_range=(110, 420), size_range=(4, 10))
            self.style.register_action(name, 28.0, hits=1)

        # ---- 9. Black Flash ----
        elif name == "Black Flash":
            self.audio.play("black_flash", 0.95)
            self.vfx.trigger_cutin("hero", "Black Flash!", spec.kanji, spec.accent, from_right=False)
            self.hero.dash_timer = 0.34
            self.hero.dash_target_x = max(self.hero.home_x + 140, self.boss.x - 108)
            self.hero.dash_kind = "black_flash"
            self.hero.dash_hit_done = False
            self.hero.invuln_timer = max(self.hero.invuln_timer, 0.55)
            self.style.register_action(name, 26.0, hits=1)

        # ---- 10. Shinra Tensei ----
        elif name == "Shinra Tensei":
            self.audio.play("shinra", 0.95)
            self.vfx.trigger_shake(15.0)
            self.vfx.trigger_flash((185, 235, 255), 115.0)
            self.vfx.add_effect("shinra_ring", self.hero.x + 20, self.hero.y - 145, bx, by, 0.52, spec.accent)
            reflected = 0
            for pr in self.projectiles:
                if pr.owner == "boss":
                    pr.owner = "player"
                    pr.vx = abs(pr.vx) * 1.65 + 220.0
                    pr.vy *= -0.5
                    pr.damage = max(46.0, pr.damage * 2.5)
                    pr.color = (115, 240, 255)
                    pr.reflected = True
                    pr.hit_targets.clear()
                    reflected += 1
                    self.vfx.emit_burst(pr.x, pr.y, (130, 245, 255), count=14, speed_range=(120, 360))
            if reflected > 0:
                self.stat_reflections += reflected
                self.hero.ultimate = min(100.0, self.hero.ultimate + 18.0 * reflected)
                self.vfx.add_text(self.hero.x + 110, self.hero.y - 255, f"YANSITMA x{reflected}! (2.5x HASAR)", (130, 245, 255), size=30)
                self.style.register_action(name, 24.0 + reflected * 8.0, hits=reflected)
            else:
                # Yakındaki boss'u iter ve hafif hasar verir
                self._damage_boss(34.0 * dmg_mult, knockback=155.0, stun=0.75, label="SHINRA TENSEI!", color=spec.accent)
                self.style.register_action(name, 14.0, hits=1)

        # ---- 11. Kage Mane no Jutsu ----
        elif name == "Kage Mane no Jutsu":
            self.audio.play("kage_mane", 0.85)
            self.boss.bind_timer = 3.6
            self.boss.charge_timer = 0.0
            self.boss.charge_attack = ""
            self.vfx.add_effect("kage_mane", self.hero.x + 40, GROUND_Y - 10, self.boss.x, GROUND_Y - 10, 3.6, spec.accent)
            self.vfx.add_text(self.boss.x, self.boss.y - 280, "GÖLGE BAĞI! (3.6 sn)", (185, 145, 255), size=28)
            self.hero.ultimate = min(100.0, self.hero.ultimate + 12.0)
            self.style.register_action(name, 16.0, hits=1)

        # ---- 12. Kawarimi no Jutsu ----
        elif name == "Kawarimi no Jutsu":
            self.audio.play("kawarimi", 0.85)
            self.audio.play("poof", 0.7)
            self.vfx.add_effect("kawarimi_log", self.hero.x, self.hero.y - 95, self.hero.x, self.hero.y, 1.15, spec.accent)
            self.vfx.emit_burst(self.hero.x, self.hero.y - 120, (235, 238, 245), count=22, speed_range=(70, 240), size_range=(12, 24), life_range=(0.25, 0.6), gravity=-20, kind="smoke", additive=False)
            self.hero.invuln_timer = 2.6
            self.hero.vy = -340.0
            self.hero.x = max(165.0, self.hero.x - 55.0)
            self.hero.chakra = min(self.hero.max_chakra, self.hero.chakra + 22.0)
            self.hero.ultimate = min(100.0, self.hero.ultimate + 10.0)
            self.vfx.add_text(self.hero.x, self.hero.y - 260, "KAWARIMI! DOKUNULMAZ +22 ÇAKRA", (245, 215, 130), size=24)
            self.style.register_action(name, 14.0, hits=1)

        # ---- 13. Suiton: Suiryuudan no Jutsu ----
        elif name == "Suiton: Suiryuudan no Jutsu":
            self.audio.play("suiton", 0.90)
            self.projectiles.append(
                Projectile(
                    owner="player", kind="suiton", x=hx + 25, y=hy + 12,
                    vx=610.0, vy=0.0, radius=46.0, damage=78.0 * dmg_mult,
                    color=(55, 185, 255), extinguishes_fire=True,
                    knockback=135.0, stun_sec=0.85,
                )
            )
            self.vfx.emit_burst(hx, hy, (85, 210, 255), count=26, speed_range=(100, 360), size_range=(4, 9), gravity=260)
            self.style.register_action(name, 20.0, hits=1)

        # ---- 14. Kuchiyose: Gamabunta ----
        elif name == "Kuchiyose no Jutsu":
            self.audio.play("gamabunta", 0.95)
            self.vfx.trigger_cutin("hero", "Kuchiyose: Gamabunta!", spec.kanji, spec.accent, from_right=False)
            self.vfx.trigger_shake(20.0)
            self.vfx.add_effect("gamabunta", self.boss.x - 40, GROUND_Y - 8, self.boss.x, GROUND_Y - 8, 1.35, spec.accent)
            self.hero.hp = min(self.hero.max_hp, self.hero.hp + 26.0)
            self.hero.chakra = min(self.hero.max_chakra, self.hero.chakra + 30.0)
            self._damage_boss(82.0 * dmg_mult, knockback=120.0, stun=1.5, label="GAMABUNTA ŞOKU!", color=(255, 205, 80))
            self.vfx.add_text(self.hero.x, self.hero.y - 260, "+26 CAN  +30 ÇAKRA!", (115, 255, 165), size=26)
            self.vfx.emit_burst(self.boss.x, GROUND_Y - 40, (255, 195, 75), count=34, speed_range=(140, 480), size_range=(5, 12), gravity=240)
            self.style.register_action(name, 24.0, hits=1)

    def _damage_boss(
        self,
        amount: float,
        knockback: float = 0.0,
        stun: float = 0.0,
        label: str | None = None,
        color: Tuple[int, int, int] = (255, 225, 110),
        can_counter_break: bool = False,
    ) -> None:
        is_counter = False
        if can_counter_break and self.boss.charge_timer > 0.0:
            is_counter = True
            amount += 65.0
            stun = max(stun, 2.3)
            knockback = max(knockback, 140.0)
            self.boss.charge_timer = 0.0
            self.boss.charge_attack = ""
            self.stat_counter_breaks += 1
            self.hero.ultimate = min(100.0, self.hero.ultimate + 34.0)
            self.audio.play("counter_break", 0.95)
            self.vfx.trigger_flash((255, 235, 120), 175.0)
            self.vfx.trigger_shake(22.0)
            self.hitstop_timer = 0.095
            self.vfx.add_text(self.boss.x, self.boss.y - 315, "COUNTER BREAK!!", (255, 235, 80), size=38, life=1.25)
            self.style.register_action("COUNTER_BREAK", 32.0, hits=1)

        dmg = max(1.0, amount)
        self.boss.hp = max(0.0, self.boss.hp - dmg)
        self.boss.hit_flash = 0.14
        if stun > 0.0:
            self.boss.stun_timer = max(self.boss.stun_timer, stun)
        if knockback > 0.0 and self.boss.bind_timer <= 0.0:
            self.boss.vx = max(self.boss.vx, knockback * 3.2)

        self.hero.ultimate = min(100.0, self.hero.ultimate + min(18.0, dmg * 0.16))
        self.stat_max_combo = max(self.stat_max_combo, self.style.combo_hits)

        if not is_counter:
            self.audio.play("hit_heavy" if dmg >= 55 else "hit_light", 0.85)
            self.vfx.trigger_shake(min(18.0, 5.0 + dmg * 0.12))
            self.hitstop_timer = max(self.hitstop_timer, 0.055 if dmg >= 65 else 0.025)

        txt = f"-{int(round(dmg))}" if label is None else f"{label} -{int(round(dmg))}"
        self.vfx.add_text(self.boss.x + random.uniform(-35, 35), self.boss.y - 230 + random.uniform(-22, 22), txt, color, size=32 if dmg >= 70 else 26)
        self.vfx.emit_burst(self.boss.x - 15, self.boss.y - 150, color, count=18 if dmg >= 55 else 10, speed_range=(110, 400), size_range=(3, 8), kind="spark")

        # Antrenman modunda boss ölmez, otomatik yenilenir
        if self.is_training and self.boss.hp <= 1.0:
            self.boss.hp = self.boss.max_hp
            self.vfx.add_text(self.boss.x, self.boss.y - 295, "ANTRENMAN CANI YENİLENDİ!", (115, 255, 175), size=24)
            return

        # Final Boss Sukuna %55 altında ALAN ÇARPIŞMASI tetikler!
        ch = self.current_chapter()
        if (
            not self.is_training
            and ch.has_domain_clash
            and not self.boss.domain_clash_used
            and 0.0 < self.boss.hp <= self.boss.max_hp * 0.56
        ):
            self.start_domain_clash()
            return

        if self.boss.hp <= 0.0 and not self.is_training:
            self.audio.play("victory", 0.9)
            self.vfx.trigger_flash((255, 255, 255), 210.0)
            self.vfx.emit_burst(self.boss.x, self.boss.y - 150, (255, 210, 95), count=55, speed_range=(140, 560), size_range=(4, 12))
            self._start_chapter_outro()

    def _damage_hero(self, amount: float, label: str = "HASAR!") -> None:
        if self.hero.invuln_timer > 0.0:
            self.vfx.add_text(self.hero.x, self.hero.y - 245, "SIYRILDI!", (120, 245, 255), size=26)
            self.audio.play("block", 0.7)
            return
        if self.is_training:
            amount *= 0.25
        self.hero.hp = max(1.0 if self.is_training else 0.0, self.hero.hp - amount)
        self.hero.hit_flash = 0.16
        self.hero.vx = -220.0
        self.style.register_hurt()
        self.audio.play("hit_heavy", 0.85)
        self.vfx.trigger_shake(13.0)
        self.vfx.trigger_flash((255, 45, 65), 110.0)
        self.vfx.add_text(self.hero.x, self.hero.y - 245, f"{label} -{int(round(amount))}", (255, 80, 95), size=28)
        self.vfx.emit_burst(self.hero.x + 15, self.hero.y - 145, (255, 60, 80), count=16, speed_range=(100, 340), kind="spark")

        if self.hero.hp <= 0.0 and not self.is_training:
            self.audio.play("defeat", 0.9)
            self.state = "GAME_OVER"

    # ------------------------------------------------------------------ Boss Yapay Zekası
    def _update_boss_ai(self, dt: float) -> None:
        ch = self.current_chapter()
        if self.boss.stun_timer > 0.0 or self.boss.bind_timer > 0.0 or self.active_domain == "void":
            return

        # Şarj halinde ise bekle, dolunca güçlü saldırı bırak
        if self.boss.charge_timer > 0.0:
            self.boss.charge_timer -= dt
            # Şarj kıvılcımları
            if random.random() < 0.45:
                ang = random.uniform(0, math.tau)
                self.vfx.emit_burst(
                    self.boss.x - 20 + math.cos(ang) * 70,
                    self.boss.y - 150 + math.sin(ang) * 70,
                    (255, 60, 90), count=1, speed_range=(20, 60), size_range=(3, 6), life_range=(0.15, 0.3), gravity=0,
                )
            if self.boss.charge_timer <= 0.0:
                atk = self.boss.charge_attack
                self.boss.charge_attack = ""
                self._execute_boss_heavy(atk)
                self.boss.ai_timer = max(1.3, 2.5 / ch.boss_aggression)
            return

        self.boss.ai_timer -= dt
        if self.boss.ai_timer > 0.0:
            return

        # Yeni boss saldırısı seç
        self.boss.attack_pose_timer = 0.45
        bx, by = self.boss.x - 75, self.boss.y - 155
        roll = random.random()

        if ch.boss_key == "boss_rogue":
            if roll < 0.40:
                # 3'lü Kunai Yağmuru (Shinra Tensei ile yansıtılabilir!)
                self.audio.play("slash", 0.75)
                for vy_off in (-75.0, 0.0, 75.0):
                    self.projectiles.append(
                        Projectile(
                            owner="boss", kind="kunai", x=bx, y=by + vy_off * 0.25,
                            vx=-540.0, vy=vy_off * 0.32, radius=18.0, damage=11.0,
                            color=(255, 80, 95),
                        )
                    )
            elif roll < 0.72:
                # Kızıl Ateş Topu (Suiton ile söndürülür veya Shinra ile yansıtılır!)
                self.audio.play("fire_whoosh", 0.75)
                self.projectiles.append(
                    Projectile(
                        owner="boss", kind="katon_small", x=bx, y=by,
                        vx=-460.0, vy=0.0, radius=38.0, damage=17.0,
                        color=(255, 95, 35), sprite_key="katon",
                    )
                )
            else:
                # Şarjlı Gölge Kesik Atılımı (COUNTER BREAK fırsatı!)
                self._start_boss_charge("rogue_slash", 1.75)
                return

        elif ch.boss_key == "boss_curse":
            if roll < 0.42:
                # Özel Derece Lanet Küreleri (3'lü mor küre)
                self.audio.play("hollow_purple", 0.55)
                for vy_off in (-95.0, 0.0, 95.0):
                    self.projectiles.append(
                        Projectile(
                            owner="boss", kind="curse_orb", x=bx, y=by + vy_off * 0.2,
                            vx=-500.0, vy=vy_off * 0.26, radius=24.0, damage=14.0,
                            color=(195, 75, 255),
                        )
                    )
            elif roll < 0.72:
                # Kükreyen Lanet Dalga Topu
                self.audio.play("rasengan_boom", 0.65)
                self.projectiles.append(
                    Projectile(
                        owner="boss", kind="curse_orb", x=bx, y=by + 18,
                        vx=-430.0, vy=0.0, radius=42.0, damage=22.0,
                        color=(165, 55, 255),
                    )
                )
            else:
                self._start_boss_charge("curse_beam", 1.65)
                return

        else:  # Ryomen Sukuna
            if roll < 0.42:
                # Dismantle uçan kesikleri (2'li dalga)
                self.audio.play("slash", 0.85)
                for dy, spd in ((-25, -620.0), (22, -550.0)):
                    self.projectiles.append(
                        Projectile(
                            owner="boss", kind="dismantle", x=bx, y=by + dy,
                            vx=spd, vy=0.0, radius=34.0, damage=16.0,
                            color=(255, 45, 75),
                        )
                    )
            elif roll < 0.72:
                # FUGA ATEŞ OKU!
                self.audio.play("fire_whoosh", 0.90)
                self.projectiles.append(
                    Projectile(
                        owner="boss", kind="fuga_arrow", x=bx, y=by,
                        vx=-590.0, vy=0.0, radius=42.0, damage=24.0,
                        color=(255, 115, 35),
                    )
                )
            else:
                self._start_boss_charge("sukuna_cleave", 1.55)
                return

        self.boss.ai_timer = max(1.15, (2.25 + random.uniform(-0.35, 0.45)) / ch.boss_aggression)

    def _start_boss_charge(self, atk_name: str, dur: float) -> None:
        self.boss.charge_attack = atk_name
        self.boss.charge_max = dur
        self.boss.charge_timer = dur
        self.boss.aura_color = (255, 45, 75)
        self.boss.aura_timer = dur
        self.audio.play("boss_charge", 0.85)

    def _execute_boss_heavy(self, atk_name: str) -> None:
        bx, by = self.boss.x - 75, self.boss.y - 150
        if atk_name == "rogue_slash":
            self.audio.play("slash", 0.95)
            self.vfx.emit_slash(self.hero.x, self.hero.y - 140, radius=130, color=(255, 50, 75), width=8)
            self._damage_hero(22.0, label="GÖLGE KESİĞİ")
        elif atk_name == "curse_beam":
            self.audio.play("hollow_purple", 0.90)
            self.projectiles.append(
                Projectile(
                    owner="boss", kind="curse_orb", x=bx, y=by,
                    vx=-680.0, vy=0.0, radius=54.0, damage=26.0,
                    color=(215, 65, 255),
                )
            )
        else:
            self.audio.play("slash", 1.0)
            for _ in range(4):
                self.vfx.emit_slash(self.hero.x + random.uniform(-50, 50), self.hero.y - 140 + random.uniform(-50, 50), radius=120, color=(255, 40, 75), width=7)
            self._damage_hero(26.0, label="CLEAVE!")

    # ------------------------------------------------------------------ Ana Güncelleme
    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.global_t += dt

        # Vision köprüsünden güncel kare ve olayları çek
        if self.vision is not None:
            want_breath = (self.state == "FIGHTING" and self.katon_breath_window > 0.0) or (self.state == "DOMAIN_CLASH")
            self.vision.set_breath_listening(want_breath)
            self.snapshot = self.vision.get_snapshot()

            # Yeni mühür yakalandığında tık sesi + Domain Clash itişi
            if self.snapshot.current_seal and self.snapshot.current_seal != self._last_seen_seal:
                if self.state == "DOMAIN_CLASH":
                    self.clash_meter = min(1.0, self.clash_meter + 0.11)
                    self.clash_pulse = 1.0
                    self.audio.play("seal_snap", 0.8)
            self._last_seen_seal = self.snapshot.current_seal

            for ev in self.vision.poll_events():
                self.trigger_jutsu(ev.name, sps=ev.sps)

        # Ortam kıvılcımları
        for emb in self.ambient_embers:
            emb[0] += emb[2] * dt
            emb[1] += emb[3] * dt
            if emb[1] < -10:
                emb[0] = random.uniform(0, SCREEN_W)
                emb[1] = SCREEN_H + 10
            if emb[0] < -10:
                emb[0] = SCREEN_W + 10
            elif emb[0] > SCREEN_W + 10:
                emb[0] = -10

        self.vfx.update(dt)

        if self.state == "CUTSCENE":
            self._update_cutscene(dt)
        elif self.state == "FIGHTING":
            self._update_fighting(dt)
        elif self.state == "DOMAIN_CLASH":
            self._update_domain_clash(dt)

    def _update_cutscene(self, dt: float) -> None:
        if not self.cutscene_lines:
            self._finish_cutscene()
            return
        line = self.cutscene_lines[self.cutscene_idx]
        if self.cutscene_char_progress < len(line.text):
            self.cutscene_char_progress = min(float(len(line.text)), self.cutscene_char_progress + dt * 48.0)
            self._blip_acc += dt
            if self._blip_acc >= 0.075:
                self._blip_acc = 0.0
                self.audio.play("dialogue_blip", 0.4)

    def _advance_cutscene(self) -> None:
        if not self.cutscene_lines:
            self._finish_cutscene()
            return
        line = self.cutscene_lines[self.cutscene_idx]
        if self.cutscene_char_progress < len(line.text) - 1:
            self.cutscene_char_progress = float(len(line.text))
            return
        self.audio.play("menu_move", 0.5)
        self.cutscene_idx += 1
        self.cutscene_char_progress = 0.0
        if self.cutscene_idx >= len(self.cutscene_lines):
            self._finish_cutscene()

    def _finish_cutscene(self) -> None:
        if self.cutscene_after_state == "FIGHTING":
            self._begin_fight(self.cutscene_chapter)
        elif self.cutscene_after_state == "STAGE_CLEAR":
            self.state = "STAGE_CLEAR"
        elif self.cutscene_after_state == "VICTORY":
            self.state = "VICTORY"

    def _update_domain_clash(self, dt: float) -> None:
        self.clash_timer += dt
        self.clash_pulse = max(0.0, self.clash_pulse - dt * 3.5)

        # Cut-in biter bitmez aktif çarpışma başlar
        if self.vfx.cutin is not None:
            return

        # Oyuncu eşiği geçtiyse Sukuna geri itmeden anında kır!
        if self.clash_meter < 0.98:
            sukuna_push = 0.145 + 0.025 * math.sin(self.clash_timer * 4.0)
            self.clash_meter -= sukuna_push * dt
            if self.snapshot.breath_blowing:
                self.clash_meter += 0.34 * dt
                self.clash_pulse = 0.8

        # Çarpışma çizgisinde şimşek kıvılcımları
        seam_x = int(SCREEN_W * max(0.05, min(0.95, self.clash_meter)))
        if random.random() < 0.65:
            self.vfx.emit_burst(seam_x, random.uniform(140, 580), random.choice([(95, 225, 255), (255, 45, 75)]), count=3, speed_range=(120, 420), size_range=(3, 7), kind="spark")

        if self.clash_meter >= 0.98 or (self.clash_timer >= self.clash_max_time and self.clash_meter >= 0.50):
            # OYUNCU ALAN ÇARPIŞMASINI KAZANDI!
            self.audio.play("domain_shatter", 1.0)
            self.vfx.trigger_domain_transition("shatter")
            self.vfx.trigger_shake(26.0)
            self.vfx.emit_burst(SCREEN_W // 2, SCREEN_H // 2, (165, 235, 255), count=65, speed_range=(180, 620), size_range=(6, 14), kind="shard")
            self.state = "FIGHTING"
            self.active_domain = "void"
            self.domain_timer = 5.5
            self.style.register_action("DOMAIN_CLASH_WIN", 45.0, hits=1)
            self._damage_boss(165.0, knockback=160.0, stun=4.5, label="ALAN KIRILDI!!", color=(130, 240, 255))
        elif self.clash_meter <= 0.0 or self.clash_timer >= self.clash_max_time:
            # SUKUNA ALAN ÇARPIŞMASINI KAZANDI
            self.audio.play("domain_shatter", 0.9)
            self.vfx.trigger_shake(22.0)
            self.state = "FIGHTING"
            for _ in range(7):
                self.vfx.emit_slash(self.hero.x + random.uniform(-60, 60), self.hero.y - 140 + random.uniform(-60, 60), radius=135, color=(255, 40, 75), width=8)
            # Öldürücü olmasın, en az 15 HP kalsın ki savaş heyecanı sürsün
            dmg = min(38.0, max(0.0, self.hero.hp - 15.0))
            if dmg > 0:
                self._damage_hero(dmg, label="TAPINAK BASKINI")

    def _update_fighting(self, dt: float) -> None:
        self.fight_elapsed += dt
        if self.vfx.cutin is not None:
            # Cut-in sırasında dramatik ağır çekim!
            dt *= 0.14

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            return

        self.style.update(dt)

        # Çakra doğal dolumu (Antrenman modunda daima 100)
        if self.is_training:
            self.hero.chakra = 100.0
            self.hero.ultimate = 100.0
        else:
            self.hero.chakra = min(self.hero.max_chakra, self.hero.chakra + 7.5 * dt)

        # Katon üfleme süper şarj penceresi
        if self.katon_breath_window > 0.0:
            self.katon_breath_window = max(0.0, self.katon_breath_window - dt)
            if self.snapshot.breath_blowing and not self.katon_supercharged:
                self.katon_supercharged = True
                for pr in self.projectiles:
                    if pr.owner == "player" and pr.kind == "katon_big":
                        pr.radius = 84.0
                        pr.damage *= 1.65
                        self.vfx.add_text(pr.x, pr.y - 75, "ÜFLEME SÜPER ATEŞ x1.65!", (255, 225, 70), size=28)
                        self.audio.play("fire_whoosh", 0.9)
                        self.vfx.trigger_shake(12.0)

        # Aktif Alan (Infinite Void / Malevolent Shrine)
        if self.active_domain is not None:
            self.domain_timer -= dt
            if self.active_domain == "shrine":
                self.shrine_tick -= dt
                if self.shrine_tick <= 0.0:
                    self.shrine_tick = 0.24
                    self.audio.play("slash", 0.55)
                    self.vfx.emit_slash(self.boss.x + random.uniform(-65, 65), self.boss.y - 150 + random.uniform(-85, 65), radius=115, color=(255, 40, 75), width=7)
                    self._damage_boss(18.0, label="CLEAVE", color=(255, 70, 95))
            if self.domain_timer <= 0.0:
                self.active_domain = None
                self.vfx.trigger_domain_transition("shatter")
                self.audio.play("domain_shatter", 0.55)

        # Savaşçı fiziği ve zamanlayıcılar
        for f in (self.hero, self.boss):
            f.anim_t += dt
            f.hit_flash = max(0.0, f.hit_flash - dt)
            f.invuln_timer = max(0.0, f.invuln_timer - dt)
            f.stun_timer = max(0.0, f.stun_timer - dt)
            f.bind_timer = max(0.0, f.bind_timer - dt)
            f.attack_pose_timer = max(0.0, f.attack_pose_timer - dt)
            f.hand_orb_timer = max(0.0, f.hand_orb_timer - dt)
            if f.hand_orb_timer == 0.0:
                f.hand_orb = None
            f.aura_timer = max(0.0, f.aura_timer - dt)
            if f.aura_timer == 0.0:
                f.aura_color = None

            # Gecikmeli can barı takibi
            if f.display_hp > f.hp:
                f.display_hp = max(f.hp, f.display_hp - (f.max_hp * 0.42) * dt)
            else:
                f.display_hp = f.hp

            # Dikey zıplama / yerçekimi
            f.y += f.vy * dt
            if f.y < GROUND_Y:
                f.vy += 1150.0 * dt
            else:
                f.y = float(GROUND_Y)
                f.vy = 0.0

            # Yatay atılım veya geri itme / eve dönüş
            if f.dash_timer > 0.0:
                f.dash_timer -= dt
                # Ardıl görüntü bırak
                ch_art = self.assets.characters.get(f.sprite_key)
                if ch_art is not None and random.random() < 0.72:
                    col = (255, 40, 85) if f.dash_kind == "black_flash" else (70, 220, 255)
                    tinted = ch_art.get_tinted(col)
                    self.vfx.add_afterimage(tinted, f.x - tinted.get_width() // 2, f.y - tinted.get_height(), life=0.22)

                f.x += (f.dash_target_x - f.x) * min(1.0, dt * 18.0)
                if not f.dash_hit_done and abs(f.x - f.dash_target_x) < 42.0:
                    f.dash_hit_done = True
                    domain_mult = 1.50 if self.active_domain == "void" else 1.0
                    if f.dash_kind == "chidori":
                        for _ in range(4):
                            self.vfx.emit_lightning(f.x + 25, f.y - 145, self.boss.x, self.boss.y - 145, color=(80, 225, 255), width=6, life=0.24)
                        self._damage_boss(78.0 * domain_mult, knockback=120.0, stun=1.1, label="CHIDORI!", color=(90, 230, 255), can_counter_break=True)
                    elif f.dash_kind == "black_flash":
                        self.vfx.emit_black_flash_impact(self.boss.x - 10, self.boss.y - 155)
                        self.hero.ultimate = min(100.0, self.hero.ultimate + 28.0)
                        self._damage_boss(112.0 * domain_mult, knockback=160.0, stun=1.5, label="黒閃 BLACK FLASH!!", color=(255, 50, 95), can_counter_break=True)
            else:
                f.x += f.vx * dt
                f.vx *= math.exp(-dt * 9.0)
                # Doğal konumuna yumuşak dönüş
                if f.bind_timer <= 0.0:
                    f.x += (f.home_x - f.x) * min(1.0, dt * 3.2)
                f.x = max(130.0, min(SCREEN_W - 130.0, f.x))

        # Gölge Klonları (Kage Bunshin)
        alive_clones: List[ShadowClone] = []
        for cl in self.clones:
            cl.life -= dt
            if cl.life <= 0.0 or cl.hp <= 0:
                self.vfx.emit_burst(cl.x, cl.y - 110, (220, 235, 250), count=10, speed_range=(50, 170), size_range=(10, 18), life_range=(0.2, 0.45), kind="smoke", additive=False)
                continue
            target_x = self.boss.x - 105
            if cl.x < target_x:
                cl.x += cl.vx * dt
            else:
                cl.attack_cd -= dt
                if cl.attack_cd <= 0.0:
                    cl.attack_cd = 0.72
                    self.vfx.emit_slash(self.boss.x - 20, self.boss.y - 140, radius=70, color=(120, 230, 255), width=4)
                    self._damage_boss(16.0, label="KLON", color=(125, 230, 255))
            alive_clones.append(cl)
        self.clones = alive_clones

        # Mermiler & Çarpışma
        self._update_projectiles(dt)

        # Boss AI
        self._update_boss_ai(dt)

    def _update_projectiles(self, dt: float) -> None:
        # Mermi-mermi etkileşimi (Hollow Purple her şeyi siler; Suiton ateşi söndürür!)
        to_remove: set[int] = set()
        for i, p1 in enumerate(self.projectiles):
            if i in to_remove or p1.owner != "player":
                continue
            for j, p2 in enumerate(self.projectiles):
                if j in to_remove or p2.owner != "boss":
                    continue
                if math.hypot(p1.x - p2.x, p1.y - p2.y) < (p1.radius + p2.radius):
                    if p1.piercing:
                        to_remove.add(j)
                        self.vfx.emit_burst(p2.x, p2.y, (210, 90, 255), count=14)
                    elif p1.extinguishes_fire and p2.kind in ("katon_small", "fuga_arrow"):
                        to_remove.add(j)
                        self.vfx.emit_burst(p2.x, p2.y, (215, 240, 255), count=18, kind="smoke", additive=False)
                        self.vfx.add_text(p2.x, p2.y - 45, "ATEŞ SÖNDÜRÜLDÜ!", (115, 225, 255), size=22)

        alive: List[Projectile] = []
        for idx, pr in enumerate(self.projectiles):
            if idx in to_remove:
                continue
            pr.age += dt
            if pr.age > pr.max_age or pr.x < -160 or pr.x > SCREEN_W + 160:
                continue
            pr.x += pr.vx * dt
            pr.y += pr.vy * dt
            pr.trail.append((pr.x, pr.y))
            if len(pr.trail) > 9:
                pr.trail.pop(0)

            # Kuyruk kıvılcımları
            if random.random() < 0.55:
                self.vfx.emit_burst(pr.x, pr.y, pr.color, count=1, speed_range=(20, 80), size_range=(3, 6), life_range=(0.14, 0.30), gravity=0)

            hit_done = False
            if pr.owner == "player":
                if "boss" not in pr.hit_targets and abs(pr.x - self.boss.x) < (pr.radius + 64) and abs(pr.y - (self.boss.y - 145)) < (pr.radius + 125):
                    pr.hit_targets.add("boss")
                    lbl = "YANSITMA!" if pr.reflected else None
                    self._damage_boss(pr.damage, knockback=pr.knockback, stun=pr.stun_sec, label=lbl, color=pr.color)
                    if not pr.piercing:
                        hit_done = True
            else:
                # Önce Kage Bunshin klonlarına çarpabilir (kalkan!)
                blocked_by_clone = False
                for cl in self.clones:
                    if cl.hp > 0 and abs(pr.x - cl.x) < (pr.radius + 42):
                        cl.hp = 0
                        blocked_by_clone = True
                        self.audio.play("poof", 0.7)
                        self.vfx.add_text(cl.x, cl.y - 210, "KLON KORUDU!", (125, 235, 255), size=22)
                        break
                if blocked_by_clone:
                    hit_done = True
                elif abs(pr.x - self.hero.x) < (pr.radius + 54) and abs(pr.y - (self.hero.y - 140)) < (pr.radius + 115):
                    self._damage_hero(pr.damage)
                    hit_done = True

            if not hit_done:
                alive.append(pr)
        self.projectiles = alive

    # ------------------------------------------------------------------ Girdi (Klavye + Fare)
    def handle_events(self) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
                return

            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_m:
                    on = self.audio.toggle_bgm()
                    self.vfx.add_text(SCREEN_W - 140, 130, "MÜZİK: AÇIK" if on else "MÜZİK: KAPALI", (215, 235, 255), size=18, life=0.8)
                    continue

                if self.state == "TITLE":
                    if ev.key in (pygame.K_UP, pygame.K_w):
                        self.menu_idx = (self.menu_idx - 1) % len(self.menu_items)
                        self.audio.play("menu_move", 0.6)
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        self.menu_idx = (self.menu_idx + 1) % len(self.menu_items)
                        self.audio.play("menu_move", 0.6)
                    elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self._activate_menu_item(self.menu_idx)
                    elif ev.key == pygame.K_ESCAPE:
                        self.running = False

                elif self.state == "GRIMOIRE":
                    if ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE, pygame.K_TAB):
                        self.audio.play("menu_move", 0.6)
                        self.state = self.prev_state_for_grimoire

                elif self.state == "CUTSCENE":
                    if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self._advance_cutscene()
                    elif ev.key == pygame.K_ESCAPE:
                        self._finish_cutscene()

                elif self.state == "FIGHTING":
                    if ev.key == pygame.K_ESCAPE:
                        self.audio.play("menu_move", 0.6)
                        self.state = "TITLE"
                        self.audio.play_bgm("menu")
                    elif ev.key == pygame.K_TAB:
                        self.show_quick_moves = not self.show_quick_moves
                        self.audio.play("menu_move", 0.5)
                    elif ev.key == pygame.K_g:
                        self.prev_state_for_grimoire = "FIGHTING"
                        self.state = "GRIMOIRE"
                    elif ev.key == pygame.K_b and self.is_training:
                        self.training_boss_idx = (self.training_boss_idx + 1) % len(CHAPTERS)
                        self._begin_fight(CHAPTERS[self.training_boss_idx])
                    elif ev.key in HOTKEY_TO_JUTSU:
                        self.trigger_jutsu(HOTKEY_TO_JUTSU[ev.key], sps=2.4)

                elif self.state == "DOMAIN_CLASH":
                    if ev.key == pygame.K_SPACE:
                        self.clash_meter = min(1.0, self.clash_meter + 0.085)
                        self.clash_pulse = 0.85
                        self.audio.play("seal_snap", 0.65)
                        self.vfx.trigger_shake(6.0)
                    elif ev.key in HOTKEY_TO_JUTSU:
                        self.trigger_jutsu(HOTKEY_TO_JUTSU[ev.key], sps=2.6)

                elif self.state == "STAGE_CLEAR":
                    if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.audio.play("menu_select", 0.7)
                        self._start_chapter_intro(self.chapter_idx + 1)
                    elif ev.key == pygame.K_ESCAPE:
                        self.state = "TITLE"
                        self.audio.play_bgm("menu")

                elif self.state in ("VICTORY", "GAME_OVER"):
                    if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.audio.play("menu_select", 0.7)
                        if self.state == "GAME_OVER":
                            self._begin_fight(self.current_chapter())
                        else:
                            self.state = "TITLE"
                            self.audio.play_bgm("menu")
                    elif ev.key == pygame.K_ESCAPE:
                        self.state = "TITLE"
                        self.audio.play_bgm("menu")

            elif ev.type == pygame.MOUSEMOTION and self.state == "TITLE":
                for idx, r in enumerate(self.menu_rects):
                    if r.collidepoint(ev.pos) and idx != self.menu_idx:
                        self.menu_idx = idx
                        self.audio.play("menu_move", 0.5)

            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if self.state == "TITLE":
                    for idx, r in enumerate(self.menu_rects):
                        if r.collidepoint(ev.pos):
                            self._activate_menu_item(idx)
                            break
                elif self.state == "CUTSCENE":
                    self._advance_cutscene()
                elif self.state == "GRIMOIRE":
                    self.state = self.prev_state_for_grimoire

    def _activate_menu_item(self, idx: int) -> None:
        self.audio.play("menu_select", 0.8)
        if idx == 0:
            self.start_story()
        elif idx == 1:
            self.start_training()
        elif idx == 2:
            self.prev_state_for_grimoire = "TITLE"
            self.state = "GRIMOIRE"
        elif idx == 3:
            self.running = False

    # ------------------------------------------------------------------ Çizim (Render)
    def render(self) -> None:
        if self.state == "TITLE":
            self._render_title()
        elif self.state == "GRIMOIRE":
            self._render_grimoire()
        elif self.state == "CUTSCENE":
            self._render_cutscene()
        elif self.state == "DOMAIN_CLASH":
            self._render_domain_clash()
        else:
            self._render_combat_scene()
            if self.state in ("STAGE_CLEAR", "VICTORY", "GAME_OVER"):
                self._render_result_overlay()
        pygame.display.flip()

    def _draw_stage_bg(self, stage_key: str, ox: int = 0, oy: int = 0, dim: int = 0) -> None:
        bg = self.assets.stages.get(stage_key) or next(iter(self.assets.stages.values()), None)
        if bg is not None:
            drift_x = int(math.sin(self.global_t * 0.45) * 8)
            drift_y = int(math.cos(self.global_t * 0.35) * 4)
            self.screen.blit(bg, (-self.assets.overscan + ox + drift_x, -self.assets.overscan + oy + drift_y))
        else:
            self.screen.fill((14, 16, 28))
        if dim > 0:
            shade = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            shade.fill((6, 8, 16, dim))
            self.screen.blit(shade, (0, 0))

    def _draw_ambient_embers(self) -> None:
        for emb in self.ambient_embers:
            col = (85, 220, 255) if emb[5] == 0 else (255, 75, 95)
            pygame.draw.circle(self.screen, col, (int(emb[0]), int(emb[1])), int(emb[4]))

    def _draw_fighter(self, f: FighterState, ox: int, oy: int, alpha: int = 255, scale_override: float = 1.0) -> None:
        ch_art = self.assets.characters.get(f.sprite_key)
        if ch_art is None:
            return

        # Yumuşak zemin gölgesi
        shadow_s = pygame.Surface((210, 44), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_s, (0, 0, 0, int(145 * (alpha / 255.0))), (0, 0, 210, 44))
        self.screen.blit(shadow_s, (int(f.x) - 105 + ox, GROUND_Y - 22 + oy))

        # İnce zarif çok-halkalı çakra enerji aurası (şeffaf halka, zemin dokusu görünür!)
        if f.aura_color is not None or f.charge_timer > 0.0:
            ac = (255, 45, 80) if f.charge_timer > 0.0 else (f.aura_color or (80, 220, 255))
            pulse = 1.0 + 0.12 * math.sin(self.global_t * 12.0)
            rw, rh = int(186 * pulse), int(42 * pulse)
            aura_s = pygame.Surface((rw + 24, rh + 24), pygame.SRCALPHA)
            pygame.draw.ellipse(aura_s, (*ac, 145), (12, 12, rw, rh), 4)
            pygame.draw.ellipse(aura_s, (255, 255, 255, 110), (26, 17, max(4, rw - 28), max(4, rh - 10)), 2)
            self.screen.blit(aura_s, (int(f.x) - rw // 2 - 12 + ox, GROUND_Y - rh // 2 - 12 + oy))

        # Canlı nefes alma (squash & stretch) + saldırı eğilimi
        breath = math.sin(f.anim_t * 3.4) * 0.024
        sx = scale_override * (1.0 - breath * 0.65)
        sy = scale_override * (1.0 + breath)
        if f.attack_pose_timer > 0.0:
            sx *= 1.05
            sy *= 0.97

        base_surf = ch_art.hit_white if f.hit_flash > 0.0 else ch_art.sprite
        bw, bh = base_surf.get_size()
        nw, nh = max(2, int(bw * sx)), max(2, int(bh * sy))
        surf = pygame.transform.smoothscale(base_surf, (nw, nh))

        if f.invuln_timer > 0.0 and int(self.global_t * 18) % 2 == 0:
            surf.set_alpha(min(alpha, 145))
        elif alpha < 255:
            surf.set_alpha(alpha)

        # Sersemleme veya donma titremesi
        jx = random.randint(-4, 4) if f.hit_flash > 0.0 else 0
        draw_x = int(f.x) - nw // 2 + ox + jx
        draw_y = int(f.y) - nh + oy
        self.screen.blit(surf, (draw_x, draw_y))

        # Elde tutulan teknik küresi (Chidori / Rasengan)
        if f.hand_orb and f.hand_orb in self.assets.vfx:
            orb_tex = self.assets.vfx[f.hand_orb]
            orb_sz = 126
            rot = pygame.transform.rotozoom(orb_tex, (self.global_t * 420.0) % 360.0, orb_sz / orb_tex.get_width())
            hand_x = int(f.x + (72 if f.facing_right else -72)) + ox
            hand_y = int(f.y - 175) + oy
            self.screen.blit(rot, rot.get_rect(center=(hand_x, hand_y)), special_flags=pygame.BLEND_RGB_ADD)

        # Infinite Void donma kozmik halkaları
        if f is self.boss and (self.active_domain == "void" or f.stun_timer > 0.0):
            ring_col = (120, 235, 255) if self.active_domain == "void" else (255, 225, 90)
            cy = int(f.y - nh * 0.55) + oy
            pygame.draw.ellipse(self.screen, ring_col, (int(f.x) - 85 + ox, cy - 22, 170, 44), 3)

        # Boss şarj uyarı halkası + barı
        if f is self.boss and f.charge_timer > 0.0:
            prog = 1.0 - (f.charge_timer / max(0.01, f.charge_max))
            bar_w = 180
            bx = int(f.x) - bar_w // 2 + ox
            by = int(f.y) - nh - 38 + oy
            pygame.draw.rect(self.screen, (20, 10, 18), (bx - 2, by - 2, bar_w + 4, 18), border_radius=6)
            pygame.draw.rect(self.screen, (255, 45, 75), (bx, by, int(bar_w * prog), 14), border_radius=5)
            pygame.draw.rect(self.screen, (255, 225, 110), (bx - 2, by - 2, bar_w + 4, 18), 2, border_radius=6)
            _draw_text_shadow(self.screen, self.assets.font(16), "⚠ ŞARJ! CHIDORI / BLACK FLASH AT!", (int(f.x) + ox, by - 16), (255, 225, 95), center=True)

    # ------------------------------------------------------------------ 1. TITLE SCREEN
    def _render_title(self) -> None:
        self._draw_stage_bg("shibuya", dim=88)
        self._draw_ambient_embers()

        # Sol ve sağ dramatic karakter silüet/sprite vitrini
        hero_art = self.assets.characters.get("hero")
        sukuna_art = self.assets.characters.get("boss_sukuna")
        if hero_art is not None:
            hs = pygame.transform.smoothscale(hero_art.sprite, (int(hero_art.sprite.get_width() * 1.28), int(hero_art.sprite.get_height() * 1.28)))
            bob = int(math.sin(self.global_t * 2.2) * 6)
            self.screen.blit(hs, (24, SCREEN_H - hs.get_height() + 22 + bob))
        if sukuna_art is not None:
            ss = pygame.transform.smoothscale(sukuna_art.sprite, (int(sukuna_art.sprite.get_width() * 1.28), int(sukuna_art.sprite.get_height() * 1.28)))
            bob2 = int(math.sin(self.global_t * 2.2 + 1.5) * 6)
            self.screen.blit(ss, (SCREEN_W - ss.get_width() - 18, SCREEN_H - ss.get_height() + 26 + bob2))

        # Orta koyu okunaklılık vinyeti
        center_panel = pygame.Surface((620, SCREEN_H), pygame.SRCALPHA)
        for x in range(620):
            dist = abs(x - 310) / 310.0
            a = int(175 * max(0.0, 1.0 - dist * dist))
            pygame.draw.line(center_panel, (6, 8, 18, a), (x, 0), (x, SCREEN_H))
        self.screen.blit(center_panel, (SCREEN_W // 2 - 310, 0))

        # Oyun Logosu
        _draw_text_shadow(self.screen, self.assets.font(24), "忍と呪術師  •  NARUTO × JUJUTSU KAISEN", (SCREEN_W // 2, 82), (110, 225, 255), center=True)
        _draw_text_shadow(self.screen, self.assets.font(54), "SHINOBI & SORCERER", (SCREEN_W // 2, 140), (255, 252, 245), shadow=(22, 10, 34), center=True, offset=4)
        _draw_text_shadow(self.screen, self.assets.font(34), "E C L I P S E", (SCREEN_W // 2, 198), (255, 70, 95), shadow=(25, 5, 12), center=True, offset=3)
        pygame.draw.line(self.screen, (255, 75, 95), (SCREEN_W // 2 - 210, 232), (SCREEN_W // 2 + 210, 232), 2)
        _draw_text_shadow(self.screen, self.assets.font(17, bold=False), "Gerçek El Mühürlerinle 2D Anime Dövüş Arenası", (SCREEN_W // 2, 256), (205, 220, 240), center=True)

        # Menü Kartları
        self.menu_rects.clear()
        start_y = 315
        for idx, (label, sub) in enumerate(self.menu_items):
            selected = idx == self.menu_idx
            w, h = 430, 68
            rx = SCREEN_W // 2 - w // 2
            ry = start_y + idx * 82
            rect = pygame.Rect(rx, ry, w, h)
            self.menu_rects.append(rect)

            card = pygame.Surface((w, h), pygame.SRCALPHA)
            if selected:
                card.fill((28, 36, 62, 230))
                pygame.draw.rect(card, (90, 225, 255, 255), (0, 0, w, h), 3, border_radius=12)
                pygame.draw.rect(card, (255, 75, 95, 255), (0, 10, 8, h - 20), border_radius=4)
            else:
                card.fill((14, 18, 32, 195))
                pygame.draw.rect(card, (75, 90, 125, 165), (0, 0, w, h), 2, border_radius=12)
            self.screen.blit(card, (rx, ry))

            title_col = (255, 255, 255) if selected else (190, 205, 225)
            sub_col = (120, 230, 255) if selected else (130, 145, 170)
            _draw_text_shadow(self.screen, self.assets.font(22), f"▶  {label}" if selected else label, (rx + 26, ry + 11), title_col)
            _draw_text_shadow(self.screen, self.assets.font(14, bold=False), sub, (rx + 26, ry + 41), sub_col)

        # Alt donanım / kontrol çubuğu
        cam_status = f"KAMERA + RTX GPU AKTİF ({self.snapshot.cam_fps:.0f} FPS)" if self.snapshot.camera_ok else ("KAMERA BAŞLATILIYOR..." if self.enable_camera else "KLAVYE MODU (1-0 / Q-R)")
        cam_col = (105, 250, 165) if self.snapshot.camera_ok else (255, 210, 105)
        bgm_txt = "MÜZİK: AÇIK [M]" if not self.audio.bgm_muted else "MÜZİK: KAPALI [M]"
        _draw_text_shadow(self.screen, self.assets.font(15), f"● {cam_status}    |    {bgm_txt}    |    [↑/↓ + ENTER veya TIKLA]", (SCREEN_W // 2, SCREEN_H - 28), cam_col, center=True)

    # ------------------------------------------------------------------ 2. GRIMOIRE (14 TEKNİK KİTABI)
    def _render_grimoire(self) -> None:
        self._draw_stage_bg("valley", dim=175)
        _draw_text_shadow(self.screen, self.assets.font(34), "TEKNİK KİTABI  •  忍術・呪術図鑑 (14 TEKNİK)", (SCREEN_W // 2, 40), (255, 235, 140), center=True)
        _draw_text_shadow(self.screen, self.assets.font(15, bold=False), "Kamera karşısında el mühürlerini yap veya test için klavye tuşlarını kullan  •  [ESC / ENTER] Geri Dön", (SCREEN_W // 2, 74), (190, 215, 240), center=True)

        col_w = 590
        card_h = 74
        gap_x = 28
        gap_y = 10
        start_x = (SCREEN_W - (col_w * 2 + gap_x)) // 2
        start_y = 102

        for idx, spec in enumerate(TECHNIQUE_CATALOG):
            col = idx // 7
            row = idx % 7
            x = start_x + col * (col_w + gap_x)
            y = start_y + row * (card_h + gap_y)

            card = pygame.Surface((col_w, card_h), pygame.SRCALPHA)
            card.fill((14, 18, 32, 220))
            pygame.draw.rect(card, (*spec.accent, 210), (0, 0, col_w, card_h), 2, border_radius=10)
            pygame.draw.rect(card, (*spec.accent, 255), (0, 0, 7, card_h), border_radius=3)
            self.screen.blit(card, (x, y))

            # Evren + Rol rozeti
            u_col = (255, 140, 45) if spec.universe == "NARUTO" else (195, 95, 255)
            pygame.draw.rect(self.screen, u_col, (x + 16, y + 9, 64, 19), border_radius=5)
            _draw_text_shadow(self.screen, self.assets.font(11), spec.universe, (x + 48, y + 18), (15, 12, 20), shadow=(0, 0, 0), center=True, offset=0)

            _draw_text_shadow(self.screen, self.assets.font(16), f"{spec.display_name}  {spec.kanji}", (x + 88, y + 7), (255, 255, 255))
            cost_str = "ALAN %100" if spec.is_domain else (f"{spec.chakra_cost} ÇK" if spec.chakra_cost > 0 else "+ÇAKRA")
            _draw_text_shadow(self.screen, self.assets.font(13), f"[{spec.hotkey_label}] • {cost_str}", (x + col_w - 14, y + 9), spec.accent, right=True)

            _draw_text_shadow(self.screen, self.assets.font(13), f"Mühür: {spec.seals_text}", (x + 16, y + 32), (140, 230, 255))
            _draw_text_shadow(self.screen, self.assets.font(12, bold=False), spec.tip, (x + 16, y + 51), (205, 215, 230))

    # ------------------------------------------------------------------ 3. CUTSCENE (HİKAYE DİYALOĞU)
    def _render_cutscene(self) -> None:
        ch = self.cutscene_chapter
        self._draw_stage_bg(ch.stage_key, dim=52)
        self._draw_ambient_embers()

        line = self.cutscene_lines[self.cutscene_idx] if self.cutscene_lines else None
        hero_speaking = line is not None and line.side == "left"
        boss_speaking = line is not None and line.side == "right"

        # Sahnedeki karakterler (konuşan öne çıkar, diğeri hafif kararır)
        hero_dummy = self._make_hero()
        hero_dummy.x = 300.0 + (22.0 if hero_speaking else 0.0)
        hero_dummy.anim_t = self.global_t
        boss_dummy = self._make_boss(ch)
        boss_dummy.x = 980.0 - (22.0 if boss_speaking else 0.0)
        boss_dummy.anim_t = self.global_t

        self._draw_fighter(hero_dummy, 0, 0, alpha=255 if hero_speaking else 150, scale_override=1.06 if hero_speaking else 0.96)
        self._draw_fighter(boss_dummy, 0, 0, alpha=255 if boss_speaking else 150, scale_override=1.06 if boss_speaking else 0.96)

        # Üst sinematik bölüm şeridi
        top_bar = pygame.Surface((SCREEN_W, 74), pygame.SRCALPHA)
        top_bar.fill((6, 8, 16, 225))
        pygame.draw.line(top_bar, (255, 75, 95, 220), (0, 72), (SCREEN_W, 72), 2)
        self.screen.blit(top_bar, (0, 0))
        _draw_text_shadow(self.screen, self.assets.font(26), ch.chapter_title, (36, 12), (255, 230, 120))
        _draw_text_shadow(self.screen, self.assets.font(16, bold=False), f"{ch.chapter_subtitle}  •  {ch.boss_kanji}", (36, 44), (195, 215, 240))
        _draw_text_shadow(self.screen, self.assets.font(15), "[ESC] Diyaloğu Geç", (SCREEN_W - 32, 26), (170, 185, 210), right=True)

        # Alt Visual-Novel Diyalog Kutusu
        if line is not None:
            box_h = 196
            box_y = SCREEN_H - box_h - 20
            box_w = SCREEN_W - 80
            box_x = 40

            panel = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
            panel.fill((10, 13, 24, 232))
            accent = self.assets.characters[line.speaker_key].accent if line.speaker_key in self.assets.characters else (95, 220, 255)
            pygame.draw.rect(panel, (*accent, 240), (0, 0, box_w, box_h), 3, border_radius=14)
            self.screen.blit(panel, (box_x, box_y))

            # Portre çerçevesi
            p_size = 156
            px = box_x + 20 if line.side == "left" else box_x + box_w - p_size - 20
            py = box_y + 20
            if line.speaker_key in self.assets.characters:
                self.screen.blit(self.assets.characters[line.speaker_key].portrait, (px, py))
                pygame.draw.rect(self.screen, accent, (px, py, p_size, p_size), 3, border_radius=4)

            # Konuşmacı adı & daktilo metni
            text_x = (box_x + p_size + 46) if line.side == "left" else (box_x + 34)
            text_max_w = box_w - p_size - 90
            _draw_text_shadow(self.screen, self.assets.font(24), line.speaker_name, (text_x, box_y + 20), accent)
            _draw_text_shadow(self.screen, self.assets.font(15, bold=False), line.speaker_title, (text_x + 250, box_y + 26), (170, 190, 215))

            visible = line.text[: int(self.cutscene_char_progress)]
            self._draw_wrapped_text(visible, self.assets.font(22, bold=False), (245, 248, 255), text_x, box_y + 68, text_max_w, line_height=34)

            # Devam göstergesi
            blink = (math.sin(self.global_t * 6.0) + 1.0) * 0.5
            hint_col = (int(150 + 105 * blink), int(210 + 45 * blink), 255)
            _draw_text_shadow(
                self.screen, self.assets.font(15),
                f"({self.cutscene_idx + 1}/{len(self.cutscene_lines)})  [SPACE / ENTER] Devam ▶",
                (box_x + box_w - (p_size + 42 if line.side == "right" else 28), box_y + box_h - 32),
                hint_col, right=True,
            )

    def _draw_wrapped_text(self, text: str, font: pygame.font.Font, color: Tuple[int, int, int], x: int, y: int, max_w: int, line_height: int = 32) -> None:
        words = text.split(" ")
        lines: List[str] = []
        cur = ""
        for w in words:
            test = f"{cur} {w}".strip()
            if font.size(test)[0] <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        for i, ln in enumerate(lines[:3]):
            _draw_text_shadow(self.screen, font, ln, (x, y + i * line_height), color)

    # ------------------------------------------------------------------ 4. DOMAIN CLASH (ALAN ÇARPIŞMASI!)
    def _render_domain_clash(self) -> None:
        ox, oy = self.vfx.shake_x, self.vfx.shake_y
        seam_x = int(max(120, min(SCREEN_W - 120, SCREEN_W * self.clash_meter)))

        # Sol yarı: Infinite Void
        void_bg = self.assets.stages.get("void")
        shrine_bg = self.assets.stages.get("shrine")
        if void_bg is not None:
            self.screen.blit(void_bg, (-self.assets.overscan + ox, -self.assets.overscan + oy), area=pygame.Rect(0, 0, seam_x + self.assets.overscan, SCREEN_H + self.assets.overscan * 2))
        if shrine_bg is not None:
            self.screen.blit(shrine_bg, (seam_x + ox, -self.assets.overscan + oy), area=pygame.Rect(seam_x + self.assets.overscan, 0, SCREEN_W - seam_x + self.assets.overscan, SCREEN_H + self.assets.overscan * 2))

        # İki karakter çarpışma pozunda
        self._draw_fighter(self.hero, ox, oy)
        self._draw_fighter(self.boss, ox, oy)

        # Ortadaki çatlayan enerji sınırı (mavi vs kızıl şimşek hattı!)
        pts = []
        for y in range(0, SCREEN_H + 30, 36):
            jx = int(math.sin(self.global_t * 24.0 + y * 0.05) * 14) + random.randint(-6, 6)
            pts.append((seam_x + jx, y))
        pygame.draw.lines(self.screen, (95, 225, 255), False, [(p[0] - 8, p[1]) for p in pts], 10)
        pygame.draw.lines(self.screen, (255, 45, 75), False, [(p[0] + 8, p[1]) for p in pts], 10)
        pygame.draw.lines(self.screen, (255, 255, 255), False, pts, 5)

        # Ön efektler & Cut-in
        self.vfx.draw_front_effects(self.screen, ox, oy)

        # Üst Başlık ve Çarpışma Çubuğu
        header = pygame.Surface((SCREEN_W, 136), pygame.SRCALPHA)
        header.fill((8, 6, 16, 200))
        self.screen.blit(header, (0, 0))
        _draw_text_shadow(self.screen, self.assets.font(34), "領域の押し合い  •  ALAN ÇARPIŞMASI!", (SCREEN_W // 2, 34), (255, 240, 125), center=True)

        bar_rect = pygame.Rect(190, 68, SCREEN_W - 380, 32)
        pygame.draw.rect(self.screen, (20, 10, 22), bar_rect, border_radius=8)
        left_w = int(bar_rect.w * max(0.0, min(1.0, self.clash_meter)))
        pygame.draw.rect(self.screen, (75, 210, 255), (bar_rect.x, bar_rect.y, left_w, bar_rect.h), border_radius=8)
        pygame.draw.rect(self.screen, (245, 45, 75), (bar_rect.x + left_w, bar_rect.y, bar_rect.w - left_w, bar_rect.h), border_radius=8)
        pygame.draw.rect(self.screen, (255, 255, 255), bar_rect, 3, border_radius=8)
        pygame.draw.circle(self.screen, (255, 255, 255), (bar_rect.x + left_w, bar_rect.centery), 18)
        pygame.draw.circle(self.screen, (255, 210, 70), (bar_rect.x + left_w, bar_rect.centery), 11)

        _draw_text_shadow(self.screen, self.assets.font(17), "RENJI (SONSUZ BOŞLUK)", (bar_rect.x, bar_rect.y + 38), (110, 230, 255))
        _draw_text_shadow(self.screen, self.assets.font(17), "SUKUNA (KÖTÜCÜL TAPINAK)", (bar_rect.right, bar_rect.y + 38), (255, 80, 100), right=True)

        # Alt acil eylem çağrısı
        pulse_sz = 24 + int(self.clash_pulse * 4)
        _draw_text_shadow(
            self.screen, self.assets.font(pulse_sz),
            "HIZLI MÜHÜR ÖR  •  MİKROFONA ÜFLE  •  VEYA [SPACE] SPAMLA!",
            (SCREEN_W // 2, SCREEN_H - 42), (255, 235, 110), center=True,
        )

    # ------------------------------------------------------------------ 5. COMBAT SCENE & HUD
    def _render_combat_scene(self) -> None:
        ox, oy = self.vfx.shake_x, self.vfx.shake_y
        ch = self.current_chapter()

        stage_key = self.active_domain if self.active_domain in ("void", "shrine") else ch.stage_key
        self._draw_stage_bg(stage_key, ox=ox, oy=oy, dim=24 if self.active_domain else 12)

        # Alan aktifken atmosferik renk perdesi
        if self.active_domain == "void":
            tint = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            tint.fill((25, 95, 165, 28))
            self.screen.blit(tint, (0, 0))
        elif self.active_domain == "shrine":
            tint = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            tint.fill((145, 12, 28, 34))
            self.screen.blit(tint, (0, 0))

        # Arka VFX (Gölge bağı, Gamabunta mührü, ardıl görüntüler)
        self.vfx.draw_back_effects(self.screen, ox, oy)

        # Kage Bunshin Gölge Klonları
        hero_art = self.assets.characters.get("hero")
        if hero_art is not None:
            for cl in self.clones:
                tinted = hero_art.get_tinted((130, 235, 255))
                tinted.set_alpha(190)
                w, h = tinted.get_size()
                self.screen.blit(tinted, (int(cl.x) - w // 2 + ox, int(cl.y) - h + oy))

        # Ana Savaşçılar
        self._draw_fighter(self.hero, ox, oy)
        self._draw_fighter(self.boss, ox, oy)

        # Mermiler & Ön VFX + Cut-In
        self.vfx.draw_projectiles(self.screen, self.projectiles, ox, oy)
        self.vfx.draw_front_effects(self.screen, ox, oy)

        # Fighting Game HUD (Cut-in yokken tam netlikte çiz)
        if self.vfx.cutin is None:
            self._render_hud(ch)

    def _render_hud(self, ch: ChapterSpec) -> None:
        # ---- SOL ÜST: HERO PANEL ----
        hero_art = self.assets.characters.get("hero")
        if hero_art is not None:
            mini_p = pygame.transform.smoothscale(hero_art.portrait, (78, 78))
            self.screen.blit(mini_p, (22, 18))
            pygame.draw.rect(self.screen, (85, 225, 255), (22, 18, 78, 78), 3, border_radius=4)

        _draw_text_shadow(self.screen, self.assets.font(20), "RENJI", (112, 14), (255, 255, 255))
        _draw_text_shadow(self.screen, self.assets.font(13), f"HP {int(math.ceil(self.hero.hp))}/{int(self.hero.max_hp)}", (454, 18), (165, 255, 195), right=True)
        _draw_skewed_bar(
            self.screen, pygame.Rect(110, 40, 344, 22),
            self.hero.hp / self.hero.max_hp,
            fill_color=(52, 230, 145) if self.hero.hp > 30 else (255, 65, 80),
            trail_frac=self.hero.display_hp / self.hero.max_hp,
        )
        # Çakra Barı
        _draw_skewed_bar(
            self.screen, pygame.Rect(110, 67, 255, 13),
            self.hero.chakra / self.hero.max_chakra,
            fill_color=(65, 195, 255),
            border_color=(110, 195, 235),
            skew=8,
        )
        # Ultimate (Alan Açılımı) Barı
        ult_ready = self.hero.ultimate >= 99.5
        ult_col = (255, 215, 75) if not ult_ready else (255, int(185 + 70 * math.sin(self.global_t * 10)), 80)
        _draw_skewed_bar(
            self.screen, pygame.Rect(110, 85, 255, 12),
            self.hero.ultimate / 100.0,
            fill_color=ult_col,
            border_color=(255, 215, 110) if ult_ready else (150, 130, 90),
            skew=8,
        )
        ult_lbl = "ALAN HAZIR! (6/7)" if ult_ready else f"ALAN %{int(self.hero.ultimate)}"
        _draw_text_shadow(self.screen, self.assets.font(12), ult_lbl, (378, 83), (255, 235, 120) if ult_ready else (195, 200, 220))

        # Aktif durum rozetleri
        pill_x = 112
        if self.hero.invuln_timer > 0.0:
            _draw_text_shadow(self.screen, self.assets.font(13), f"★ DOKUNULMAZ {self.hero.invuln_timer:.1f}s", (pill_x, 104), (255, 225, 115))
            pill_x += 155
        if len(self.clones) > 0:
            _draw_text_shadow(self.screen, self.assets.font(13), f"★ {len(self.clones)}x GÖLGE KLONU", (pill_x, 104), (120, 235, 255))

        # ---- SAĞ ÜST: BOSS PANEL ----
        boss_art = self.assets.characters.get(ch.boss_key)
        if boss_art is not None:
            mini_b = pygame.transform.smoothscale(boss_art.portrait, (78, 78))
            self.screen.blit(mini_b, (SCREEN_W - 100, 18))
            pygame.draw.rect(self.screen, boss_art.accent, (SCREEN_W - 100, 18, 78, 78), 3, border_radius=4)

        _draw_text_shadow(self.screen, self.assets.font(20), f"{ch.boss_name}", (SCREEN_W - 114, 14), (255, 240, 240), right=True)
        _draw_text_shadow(self.screen, self.assets.font(13), f"HP {int(math.ceil(self.boss.hp))}/{int(self.boss.max_hp)}", (SCREEN_W - 458, 18), (255, 165, 175))
        _draw_skewed_bar(
            self.screen, pygame.Rect(SCREEN_W - 462, 40, 344, 22),
            self.boss.hp / self.boss.max_hp,
            fill_color=(235, 52, 78),
            trail_frac=self.boss.display_hp / self.boss.max_hp,
            trail_color=(255, 195, 85),
            flip_fill=True,
        )
        _draw_text_shadow(self.screen, self.assets.font(14), f"{ch.boss_kanji}  •  {ch.boss_title}", (SCREEN_W - 114, 68), (225, 190, 205), right=True)
        if self.active_domain is not None:
            d_name = "SONSUZ BOŞLUK" if self.active_domain == "void" else "KÖTÜCÜL TAPINAK"
            d_col = (120, 235, 255) if self.active_domain == "void" else (255, 65, 95)
            _draw_text_shadow(self.screen, self.assets.font(14), f"◆ ALAN AKTİF: {d_name} ({self.domain_timer:.1f}s)", (SCREEN_W - 114, 90), d_col, right=True)
        elif self.boss.bind_timer > 0.0:
            _draw_text_shadow(self.screen, self.assets.font(14), f"◆ GÖLGE BAĞI ({self.boss.bind_timer:.1f}s)", (SCREEN_W - 114, 90), (190, 145, 255), right=True)
        elif self.boss.stun_timer > 0.0:
            _draw_text_shadow(self.screen, self.assets.font(14), f"◆ SERSEMLEDİ ({self.boss.stun_timer:.1f}s)", (SCREEN_W - 114, 90), (255, 225, 95), right=True)

        # ---- ÜST ORTA: CANLI PiP KAMERA + EL MÜHRÜ SENSÖRÜ ----
        pip_w, pip_h = 184, 126
        pip_x = SCREEN_W // 2 - pip_w // 2
        pip_y = 12
        frame_rect = pygame.Rect(pip_x - 4, pip_y - 4, pip_w + 8, pip_h + 30)
        pip_bg = pygame.Surface((frame_rect.w, frame_rect.h), pygame.SRCALPHA)
        pip_bg.fill((10, 14, 24, 215))
        border_c = (105, 245, 175) if self.snapshot.current_seal else (110, 145, 195)
        pygame.draw.rect(pip_bg, (*border_c, 230), (0, 0, frame_rect.w, frame_rect.h), 2, border_radius=8)
        self.screen.blit(pip_bg, frame_rect.topleft)

        if self.snapshot.pip_rgb is not None:
            cam_surf = pygame.image.frombuffer(self.snapshot.pip_rgb.tobytes(), (pip_w, pip_h), "RGB")
            self.screen.blit(cam_surf, (pip_x, pip_y))
        else:
            # Kamera yok / kapalı iken şık teknik sensör göstergesi
            pygame.draw.rect(self.screen, (18, 24, 42), (pip_x, pip_y, pip_w, pip_h), border_radius=4)
            _draw_text_shadow(self.screen, self.assets.font(14), "EL MÜHRÜ SENSÖRÜ", (pip_x + pip_w // 2, pip_y + 46), (110, 220, 255), center=True)
            _draw_text_shadow(self.screen, self.assets.font(12, bold=False), "Klavye Test: 1-0 / Q-R", (pip_x + pip_w // 2, pip_y + 72), (185, 200, 225), center=True)
            if self.is_training:
                _draw_text_shadow(self.screen, self.assets.font(12), "[B] Boss Değiştir", (pip_x + pip_w // 2, pip_y + 94), (255, 210, 95), center=True)

        # Anlık mühür / kombo etiketi (PiP altında)
        if self.snapshot.combo:
            combo_txt = "→".join(SEAL_BY_ID[s].display_tr.split()[0] if s in SEAL_BY_ID else s for s in self.snapshot.combo[-4:])
            _draw_text_shadow(self.screen, self.assets.font(13), combo_txt, (SCREEN_W // 2, pip_y + pip_h + 12), (255, 225, 105), center=True)
        elif self.snapshot.current_seal:
            disp = SEAL_BY_ID[self.snapshot.current_seal].display_tr if self.snapshot.current_seal in SEAL_BY_ID else self.snapshot.current_seal
            _draw_text_shadow(self.screen, self.assets.font(13), f"{disp} ({int(self.snapshot.confidence * 100)}%)", (SCREEN_W // 2, pip_y + pip_h + 12), (110, 250, 175), center=True)
        else:
            mode_lbl = "ANTRENMAN MODU" if self.is_training else f"BÖLÜM {ch.chapter_num} / 3"
            _draw_text_shadow(self.screen, self.assets.font(13), mode_lbl, (SCREEN_W // 2, pip_y + pip_h + 12), (185, 205, 235), center=True)

        # ---- SOL ORTA: ANİME STİL DERECESİ (D → S++) ----
        rank, rank_sub, rank_col, rank_frac = self.style.current_rank()
        if self.style.score > 2.0 or self.style.combo_hits > 0:
            sx, sy = 26, 134
            r_sz = int(48 + self.style.pulse * 12)
            _draw_text_shadow(self.screen, self.assets.font(r_sz), rank, (sx, sy), rank_col, offset=3)
            _draw_text_shadow(self.screen, self.assets.font(13), rank_sub, (sx + 2, sy + 56), rank_col)
            pygame.draw.rect(self.screen, (20, 22, 36), (sx, sy + 76, 108, 6), border_radius=3)
            pygame.draw.rect(self.screen, rank_col, (sx, sy + 76, int(108 * rank_frac), 6), border_radius=3)
            if self.style.combo_hits > 1:
                _draw_text_shadow(self.screen, self.assets.font(20), f"{self.style.combo_hits} HIT!", (sx, sy + 88), (255, 240, 135))

        # ---- OPSİYONEL [TAB] HIZLI TEKNİK ÇEKMECESİ ----
        if self.show_quick_moves:
            drawer = pygame.Surface((410, 446), pygame.SRCALPHA)
            drawer.fill((10, 14, 26, 228))
            pygame.draw.rect(drawer, (95, 220, 255, 210), (0, 0, 410, 446), 2, border_radius=10)
            self.screen.blit(drawer, (18, 132))
            _draw_text_shadow(self.screen, self.assets.font(16), "HIZLI TEKNİK LİSTESİ ([TAB] Kapat)", (32, 142), (255, 230, 115))
            for i, sp in enumerate(TECHNIQUE_CATALOG):
                yy = 170 + i * 28
                _draw_text_shadow(self.screen, self.assets.font(13), f"[{sp.hotkey_label}] {sp.display_name}", (32, yy), sp.accent)
                _draw_text_shadow(self.screen, self.assets.font(12, bold=False), sp.seals_text[:34], (182, yy + 1), (205, 218, 235))

        # ---- ALT İNCE KONTROL ŞERİDİ ----
        bot = pygame.Surface((SCREEN_W, 34), pygame.SRCALPHA)
        bot.fill((6, 8, 16, 185))
        self.screen.blit(bot, (0, SCREEN_H - 34))
        extra = "  •  [B] Boss Değiştir" if self.is_training else ""
        _draw_text_shadow(
            self.screen, self.assets.font(14, bold=False),
            f"[TAB] Hızlı Mühür Listesi  •  [G] Teknik Kitabı  •  [1-0 / Q-R] Klavye Test  •  [M] Müzik  •  [ESC] Menü{extra}",
            (SCREEN_W // 2, SCREEN_H - 17), (195, 212, 235), center=True,
        )

    # ------------------------------------------------------------------ 6. SONUÇ EKRANLARI
    def _render_result_overlay(self) -> None:
        shade = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        shade.fill((6, 8, 18, 195))
        self.screen.blit(shade, (0, 0))

        card_w, card_h = 660, 430
        cx, cy = SCREEN_W // 2 - card_w // 2, SCREEN_H // 2 - card_h // 2
        card = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        card.fill((14, 18, 32, 240))

        if self.state == "GAME_OVER":
            accent = (255, 65, 85)
            title = "YENİLGİ  •  敗北"
            sub = "Mühürlerini hızlandır, Shinra Tensei ve Kawarimi ile savun!"
            btn_txt = "[ENTER / SPACE] TEKRAR DENE    •    [ESC] ANA MENÜ"
        elif self.state == "STAGE_CLEAR":
            accent = (95, 230, 255)
            title = f"BÖLÜM {self.chapter_idx + 1} TAMAMLANDI!"
            sub = f"Sıradaki Bölüm: {CHAPTERS[self.chapter_idx + 1].chapter_title}"
            btn_txt = "[ENTER / SPACE] SONRAKİ BÖLÜM ▶    •    [ESC] ANA MENÜ"
        else:
            accent = (255, 215, 85)
            title = "ZAFER!  •  完全勝利"
            sub = "Lanetlerin Kralı Sukuna yenildi! İki dünya kurtarıldı!"
            btn_txt = "[ENTER / SPACE] ANA MENÜYE DÖN"

        pygame.draw.rect(card, (*accent, 245), (0, 0, card_w, card_h), 3, border_radius=16)
        self.screen.blit(card, (cx, cy))

        _draw_text_shadow(self.screen, self.assets.font(40), title, (SCREEN_W // 2, cy + 54), accent, center=True)
        _draw_text_shadow(self.screen, self.assets.font(17, bold=False), sub, (SCREEN_W // 2, cy + 102), (215, 228, 245), center=True)

        grade, g_col = self.style.final_grade()
        _draw_text_shadow(self.screen, self.assets.font(20), "STİL DERECESİ", (cx + 150, cy + 165), (185, 200, 225), center=True)
        _draw_text_shadow(self.screen, self.assets.font(88), grade, (cx + 150, cy + 245), g_col, center=True, offset=4)

        stats = [
            ("Kullanılan Teknik", f"{self.stat_jutsus_cast}"),
            ("En Yüksek Kombo", f"{self.stat_max_combo} HIT"),
            ("Counter Break", f"{self.stat_counter_breaks}"),
            ("Shinra Yansıtma", f"{self.stat_reflections}"),
            ("En Hızlı Mühür", f"{self.stat_peak_sps:.1f} / sn"),
        ]
        for i, (k, v) in enumerate(stats):
            yy = cy + 152 + i * 38
            _draw_text_shadow(self.screen, self.assets.font(17, bold=False), k, (cx + 305, yy), (185, 205, 230))
            _draw_text_shadow(self.screen, self.assets.font(19), v, (cx + card_w - 48, yy), (255, 245, 185), right=True)

        _draw_text_shadow(self.screen, self.assets.font(17), btn_txt, (SCREEN_W // 2, cy + card_h - 38), accent, center=True)

    # ------------------------------------------------------------------ Ana Döngü
    def run(self) -> None:
        try:
            while self.running:
                dt = self.clock.tick(FPS) / 1000.0
                self.handle_events()
                self.update(dt)
                self.render()
        finally:
            self.close()

    def close(self) -> None:
        if self.vision is not None:
            self.vision.close()
        self.audio.close()
        pygame.quit()
