"""Eğitilmiş model ile kameradan canlı el mührü algılama ve kombo takibi.

Kullanım:
    python live.py
    python live.py --threshold 0.72 --stable 5
"""

from __future__ import annotations

import argparse
import time
from collections import deque
from pathlib import Path

from shinobi.gpu import configure_runtime_env

# MediaPipe / EGL yüklenmeden önce NVIDIA GPU ortamını hazırla
configure_runtime_env(prefer_gpu=True)

import cv2
import joblib
import numpy as np

from shinobi.actions import ActionDispatcher
from shinobi.anime_vfx import AnimeDirector
from shinobi.config import (
    DEFAULT_CAMERA_INDEX,
    DEFAULT_COMBO_TIMEOUT_SEC,
    DEFAULT_CONFIDENCE_THRESHOLD,
    DEFAULT_MAX_COMBO_LEN,
    DEFAULT_SMOOTHING_WINDOW,
    DEFAULT_STABLE_FRAMES,
    MODEL_PATH,
    SEAL_MAP,
)
from shinobi.domains import DomainExpansionManager
from shinobi.effects import ChidoriEffect, KageBunshinEffect, KatonEffect
from shinobi.extra_jutsus import ExtraJutsuEffects
from shinobi.face_mesh import FaceMeshTracker
from shinobi.rasengan import RasenganEffect
from shinobi.features import extract_features
from shinobi.hand_tracker import HandTracker


class SealRecognizerEngine:
    """Kare bazlı tahminleri yumuşatır, kararlı mühürleri kilitler ve komboları takip eder."""

    def __init__(
        self,
        bundle: dict,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        stable_frames: int = DEFAULT_STABLE_FRAMES,
        smoothing_window: int = DEFAULT_SMOOTHING_WINDOW,
        combo_timeout_sec: float = DEFAULT_COMBO_TIMEOUT_SEC,
        max_combo_len: int = DEFAULT_MAX_COMBO_LEN,
        dispatcher: ActionDispatcher | None = None,
    ) -> None:
        self.model = bundle["model"]
        self.classes: list[str] = list(bundle["classes"])
        self.confidence_threshold = confidence_threshold
        self.stable_frames = stable_frames
        self.combo_timeout_sec = combo_timeout_sec
        self.max_combo_len = max_combo_len
        self.dispatcher = dispatcher or ActionDispatcher()

        self._prob_window: deque[np.ndarray] = deque(maxlen=max(1, smoothing_window))
        self._candidate_seal: str | None = None
        self._candidate_streak: int = 0
        self._active_locked: str | None = None

        self.combo: list[str] = []
        self._last_combo_time: float = 0.0
        self.banner_text: str = ""
        self.banner_until: float = 0.0

    def reset_combo(self) -> None:
        self.combo.clear()
        self._active_locked = None

    def update(
        self,
        left_lm: np.ndarray | None,
        right_lm: np.ndarray | None,
        now: float | None = None,
    ) -> dict:
        now = time.monotonic() if now is None else now

        # Zaman aşımında komboyu temizle
        if self.combo and (now - self._last_combo_time) > self.combo_timeout_sec:
            self.combo.clear()
            self._active_locked = None

        if left_lm is None and right_lm is None:
            self._prob_window.clear()
            self._candidate_seal = None
            self._candidate_streak = 0
            self._active_locked = None
            return {
                "seal": None,
                "confidence": 0.0,
                "top3": [],
                "locked": None,
                "combo": list(self.combo),
                "jutsu": None,
            }

        feat = extract_features(left_lm, right_lm).reshape(1, -1)
        probs = self.model.predict_proba(feat)[0]
        self._prob_window.append(probs)
        avg_probs = np.mean(self._prob_window, axis=0)

        order = np.argsort(avg_probs)[::-1]
        best_idx = int(order[0])
        best_seal = self.classes[best_idx]
        best_conf = float(avg_probs[best_idx])
        top3 = [(self.classes[int(i)], float(avg_probs[int(i)])) for i in order[:3]]

        triggered_jutsu = None

        if best_conf >= self.confidence_threshold:
            if best_seal == self._candidate_seal:
                self._candidate_streak += 1
            else:
                self._candidate_seal = best_seal
                self._candidate_streak = 1

            if self._candidate_streak >= self.stable_frames:
                if best_seal == "idle":
                    self._active_locked = "idle"
                elif best_seal != self._active_locked:
                    self._active_locked = best_seal
                    self.dispatcher.on_seal(best_seal, best_conf)
                    self.combo.append(best_seal)
                    if len(self.combo) > self.max_combo_len:
                        self.combo = self.combo[-self.max_combo_len :]
                    self._last_combo_time = now

                    jutsu = self.dispatcher.check_combo(self.combo)
                    if jutsu is not None:
                        triggered_jutsu = jutsu.name
                        self.banner_text = f"JUTSU: {jutsu.name}"
                        self.banner_until = now + 3.0
                        self.combo.clear()
        else:
            self._candidate_streak = 0

        return {
            "seal": best_seal if best_conf >= self.confidence_threshold else None,
            "confidence": best_conf,
            "top3": top3,
            "locked": self._active_locked,
            "combo": list(self.combo),
            "jutsu": triggered_jutsu,
        }


def draw_hud(
    frame: np.ndarray,
    state: dict,
    fps: float,
    engine: SealRecognizerEngine,
    chidori: ChidoriEffect,
    rasengan: RasenganEffect,
    katon: KatonEffect,
    director: AnimeDirector,
    now: float,
) -> None:
    h, w = frame.shape[:2]

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 92), (16, 18, 24), -1)
    cv2.rectangle(overlay, (0, h - 54), (w, h), (16, 18, 24), -1)
    cv2.addWeighted(overlay, 0.78, frame, 0.22, 0, frame)

    seal = state["seal"]
    conf = state["confidence"]

    if seal and seal != "idle":
        spec = SEAL_MAP.get(seal)
        label = f"{seal.upper()} ({spec.japanese})" if spec else seal.upper()
        color = (80, 240, 130)
    elif seal == "idle":
        label = "IDLE (Serbest)"
        color = (180, 190, 200)
    else:
        label = "Algilaniyor..."
        color = (120, 150, 180)

    cv2.putText(frame, label, (18, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2, cv2.LINE_AA)
    cv2.putText(frame, f"Guven: {conf:.0%}   FPS: {fps:.1f}", (18, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (210, 220, 230), 1, cv2.LINE_AA)

    # Sağ üst: Top-3 olasılık çubukları
    bar_x = w - 235
    for idx, (cls_name, prob) in enumerate(state["top3"]):
        y = 20 + idx * 24
        cv2.putText(frame, f"{cls_name[:12]:<12}", (bar_x, y + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (220, 225, 235), 1, cv2.LINE_AA)
        bx = bar_x + 112
        bw = 105
        cv2.rectangle(frame, (bx, y - 6), (bx + bw, y + 6), (55, 60, 70), -1)
        fill = int(bw * np.clip(prob, 0.0, 1.0))
        bar_col = (70, 230, 120) if prob >= engine.confidence_threshold else (70, 175, 240)
        cv2.rectangle(frame, (bx, y - 6), (bx + fill, y + 6), bar_col, -1)

    # Sol alt köşede durum etiketi (AnimeDirector Kanji kartı ekrandayken çakışmaması için gizlenir)
    kanji_visible = director._active_card is not None and now < director._card_until
    badge_text = ""
    badge_bg = (25, 35, 170)
    badge_border = (90, 200, 255)
    show_breath_bar = False
    if katon.is_armed:
        badge_text = "KATON HAZIR: Agzindan ufle!"
        badge_bg = (20, 65, 175)
        badge_border = (90, 210, 255)
        show_breath_bar = True
    elif chidori.is_armed:
        badge_text = "CHIDORI HAZIR: Sag elini kapat!"
        badge_bg = (140, 75, 20)
        badge_border = (255, 220, 120)
    elif not kanji_visible and chidori.is_active:
        badge_text = "CHIDORI AKTIF (Bitirmek icin sag elini ac)"
        badge_bg = (165, 85, 15)
        badge_border = (255, 235, 140)
    elif not kanji_visible and rasengan.is_active:
        badge_text = "RASENGAN AKTIF (Patlatmak icin yumruk yap)"
        badge_bg = (180, 110, 20)
        badge_border = (255, 240, 160)
    elif not kanji_visible and katon.is_firing:
        badge_text = "KATON: GOUKAKYUU NO JUTSU!"
        badge_bg = (15, 55, 185)
        badge_border = (80, 205, 255)
    elif not kanji_visible and engine.banner_text and now < engine.banner_until:
        badge_text = engine.banner_text

    if badge_text:
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.62
        thickness = 2
        (tw, th), _ = cv2.getTextSize(badge_text, font, font_scale, thickness)
        pad_x, pad_y = 14, 10
        extra_w = 96 if show_breath_bar else 0
        x1, y2 = 16, h - 64
        x2, y1 = x1 + tw + 2 * pad_x + extra_w, y2 - th - 2 * pad_y

        badge_overlay = frame.copy()
        cv2.rectangle(badge_overlay, (x1, y1), (x2, y2), badge_bg, -1)
        cv2.addWeighted(badge_overlay, 0.80, frame, 0.20, 0, frame)
        cv2.rectangle(frame, (x1, y1), (x2, y2), badge_border, 1, cv2.LINE_AA)
        cv2.putText(
            frame,
            badge_text,
            (x1 + pad_x, y2 - pad_y),
            font,
            font_scale,
            (255, 255, 255),
            thickness,
            cv2.LINE_AA,
        )
        if show_breath_bar:
            bx = x1 + tw + 2 * pad_x + 4
            by1, by2 = y1 + 10, y2 - 10
            bw = 80
            cv2.rectangle(frame, (bx, by1), (bx + bw, by2), (40, 45, 60), -1)
            fill = int(bw * katon.breath_level)
            cv2.rectangle(frame, (bx, by1), (bx + fill, by2), (50, 175, 255), -1)

    # Alt şerit: Kombo zinciri
    combo_str = " -> ".join(c.upper() for c in state["combo"]) if state["combo"] else "(Kombo bos)"
    cv2.putText(frame, f"KOMBO: {combo_str}", (16, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (90, 215, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, "[K]Klon [L]Chidori [R]Rasengan [F]Katon [V]Void [S]Shrine [H]HUD", (w - 472, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (190, 200, 210), 1, cv2.LINE_AA)


def main() -> None:
    parser = argparse.ArgumentParser(description="Canlı kameradan Naruto el mührü algılama.")
    parser.add_argument("--camera", type=int, default=DEFAULT_CAMERA_INDEX, help="Kamera indeksi (varsayılan: 0)")
    parser.add_argument("--width", type=int, default=640, help="Kamera genişliği (varsayılan: 640)")
    parser.add_argument("--height", type=int, default=480, help="Kamera yüksekliği (varsayılan: 480)")
    parser.add_argument("--model", type=Path, default=MODEL_PATH, help="Eğitilmiş model yolu")
    parser.add_argument("--threshold", type=float, default=DEFAULT_CONFIDENCE_THRESHOLD, help="Minimum güven eşiği")
    parser.add_argument("--stable", type=int, default=DEFAULT_STABLE_FRAMES, help="Kilitlenme için kararlı kare sayısı")
    args = parser.parse_args()

    if not args.model.exists():
        raise FileNotFoundError(
            f"Model bulunamadı: {args.model}\n"
            "Önce sırasıyla:\n"
            "  1) python collect.py\n"
            "  2) python train.py\n"
            "komutlarını çalıştırmalısın."
        )

    bundle = joblib.load(args.model)
    print(f"Model yüklendi: {bundle['model_name'].upper()} | Sınıflar: {bundle['classes']}")

    engine = SealRecognizerEngine(
        bundle=bundle,
        confidence_threshold=args.threshold,
        stable_frames=args.stable,
    )

    cap = cv2.VideoCapture(args.camera, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f"Kamera açılamadı (index={args.camera}).")
    # Linux V4L2'de MJPG + 1 kare tampon ile yüksek FPS ve düşük gecikme
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    prev_t = time.monotonic()
    fps = 0.0
    face_mesh = FaceMeshTracker()
    kage_bunshin = KageBunshinEffect()
    domains = DomainExpansionManager(shared_face_mesh=face_mesh)
    chidori = ChidoriEffect()
    rasengan = RasenganEffect()
    katon = KatonEffect(shared_face_mesh=face_mesh)
    extras = ExtraJutsuEffects()
    director = AnimeDirector()
    prev_chidori_active = False
    prev_katon_firing = False
    show_hud = True

    def _activate_rasengan(now_ts: float, force: bool = False) -> None:
        was_active = rasengan.is_active
        now_active = rasengan.trigger(now=now_ts, force_toggle=force)
        if now_active and not was_active:
            director.trigger_callout(
                "rasengan",
                duration=2.8,
                shake_amp=9.5,
                shake_dur=0.38,
                speed_dur=0.68,
                speed_color=(255, 230, 140),
                focus=rasengan.focus_norm,
                now=now_ts,
            )
        elif was_active and not now_active:
            director.trigger_callout(
                "rasengan",
                duration=1.2,
                shake_amp=14.0,
                shake_dur=0.40,
                speed_dur=0.55,
                speed_color=(255, 240, 175),
                focus=rasengan.focus_norm,
                now=now_ts,
            )

    def _activate_domain(name: str, now_ts: float, force: bool = False) -> None:
        # Tek GPU PersonSegmenter örneğini KageBunshin ile güvenli şekilde paylaş
        if domains._segmenter is None:
            domains.set_shared_segmenter(kage_bunshin.get_segmenter())
        opened = domains.trigger(name, now=now_ts, force_toggle=force)
        if opened == "infinite_void":
            director.trigger_callout(
                "infinite_void",
                duration=3.2,
                shake_amp=12.0,
                shake_dur=0.45,
                speed_dur=0.80,
                speed_color=(255, 225, 130),
                focus=(0.5, 0.38),
                now=now_ts,
            )
        elif opened == "malevolent_shrine":
            director.trigger_callout(
                "malevolent_shrine",
                duration=3.2,
                shake_amp=15.0,
                shake_dur=0.55,
                speed_dur=0.85,
                speed_color=(45, 55, 255),
                focus=(0.5, 0.48),
                now=now_ts,
            )

    with HandTracker() as tracker:
        try:
            while True:
                ok, raw_frame = cap.read()
                if not ok:
                    break
                clean_frame = cv2.flip(raw_frame, 1)
                obs = tracker.process(clean_frame)

                now = time.monotonic()
                dt = max(now - prev_t, 1e-6)
                fps = 0.85 * fps + 0.15 * (1.0 / dt)
                prev_t = now

                # Chidori veya Rasengan aktifken tek elin yanlışlıkla başka mühür tetiklemesini önle
                if chidori.is_active or rasengan.is_active:
                    active_lbl = "chidori" if chidori.is_active else "rasengan"
                    state = {
                        "seal": active_lbl,
                        "confidence": 1.0,
                        "top3": [],
                        "locked": active_lbl,
                        "combo": [],
                        "jutsu": None,
                    }
                else:
                    state = engine.update(obs.left_lm, obs.right_lm, now=now)

                # Tetiklenen jutsuları efektlere bağla
                if state["jutsu"] == "Kage Bunshin no Jutsu":
                    if kage_bunshin.trigger(clean_frame.shape, now=now):
                        director.trigger_callout(
                            "kage_bunshin",
                            duration=2.4,
                            shake_amp=9.0,
                            shake_dur=0.32,
                            speed_dur=0.50,
                            speed_color=(225, 238, 255),
                            now=now,
                        )
                elif state["jutsu"] == "Chidori":
                    chidori.arm(now=now)
                elif state["jutsu"] == "Rasengan":
                    _activate_rasengan(now, force=False)
                elif state["jutsu"] == "Katon: Goukakyuu no Jutsu":
                    katon.arm(now=now)
                elif state["jutsu"] == "Infinite Void":
                    _activate_domain("infinite_void", now, force=False)
                elif state["jutsu"] == "Malevolent Shrine":
                    _activate_domain("malevolent_shrine", now, force=False)
                elif state["jutsu"] == "Hollow Purple":
                    if extras.trigger("hollow_purple", obs.left_lm, obs.right_lm, now=now):
                        director.trigger_callout("hollow_purple", duration=2.8, shake_amp=14.0, shake_dur=0.55, speed_dur=0.80, speed_color=(245, 95, 220), now=now)
                elif state["jutsu"] == "Black Flash":
                    if extras.trigger("black_flash", obs.left_lm, obs.right_lm, now=now):
                        director.trigger_callout("black_flash", duration=2.0, shake_amp=16.0, shake_dur=0.35, speed_dur=0.55, speed_color=(45, 45, 255), now=now)
                elif state["jutsu"] == "Shinra Tensei":
                    if extras.trigger("shinra_tensei", obs.left_lm, obs.right_lm, now=now):
                        director.trigger_callout("shinra_tensei", duration=2.2, shake_amp=15.0, shake_dur=0.45, speed_dur=0.65, speed_color=(240, 240, 255), now=now)
                elif state["jutsu"] == "Suiton: Suiryuudan no Jutsu":
                    director.trigger_callout("suiton", duration=2.5, shake_amp=10.0, shake_dur=0.40, speed_dur=0.60, speed_color=(255, 195, 70), now=now)
                elif state["jutsu"] == "Kuchiyose no Jutsu":
                    director.trigger_callout("kuchiyose", duration=2.5, shake_amp=12.0, shake_dur=0.40, speed_dur=0.55, speed_color=(110, 200, 255), now=now)
                elif state["jutsu"] == "Kage Mane no Jutsu":
                    director.trigger_callout("kage_mane", duration=2.2, shake_amp=5.0, shake_dur=0.25, speed_dur=0.40, speed_color=(180, 190, 220), now=now)
                elif state["jutsu"] == "Kawarimi no Jutsu":
                    director.trigger_callout("kawarimi", duration=2.0, shake_amp=7.0, shake_dur=0.28, speed_dur=0.45, speed_color=(230, 235, 245), now=now)

                # Sağ el kapanınca Chidori başlar; Rasengan yumrukla patlar; üfleyince Katon çıkar!
                chidori.update(obs.left_lm, obs.right_lm, clean_frame.shape, now=now)
                rasengan_detonated = rasengan.update(obs.left_lm, obs.right_lm, clean_frame.shape, now=now)
                if rasengan_detonated:
                    director.trigger_callout(
                        "rasengan",
                        duration=1.2,
                        shake_amp=14.0,
                        shake_dur=0.40,
                        speed_dur=0.55,
                        speed_color=(255, 240, 175),
                        focus=rasengan.focus_norm,
                        now=now,
                    )
                katon.update(clean_frame, obs.left_lm, obs.right_lm, now=now)

                # Chidori veya Katon patladığı anda anime Kanji + kamera sarsıntısı + hız çizgileri!
                if chidori.is_active and not prev_chidori_active:
                    director.trigger_callout(
                        "chidori",
                        duration=2.8,
                        shake_amp=10.5,
                        shake_dur=0.36,
                        speed_dur=0.65,
                        speed_color=(255, 215, 110),
                        focus=chidori.focus_norm,
                        now=now,
                    )
                if katon.is_firing and not prev_katon_firing:
                    director.trigger_callout(
                        "katon",
                        duration=3.0,
                        shake_amp=13.5,
                        shake_dur=0.45,
                        speed_dur=0.75,
                        speed_color=(85, 195, 255),
                        focus=katon.mouth_norm,
                        now=now,
                    )
                prev_chidori_active = chidori.is_active
                prev_katon_firing = katon.is_firing

                # Önce Domain Expansion arka planı, sonra Kage Bunshin klonları, Chidori, Rasengan ve Katon!
                display, slash_hit = domains.apply(clean_frame, now=now)
                display = kage_bunshin.apply(display, now=now)
                display = chidori.apply(display, now=now)
                display = rasengan.apply(display, now=now)
                display = katon.apply(display, now=now)
                display = extras.apply(display, obs.left_lm, obs.right_lm, now=now)

                # Sürekli anime sinematik efektler (sarsıntı, hız çizgileri, renk tonu)
                grade = "none"
                grade_strength = 0.0
                if katon.is_rendering:
                    fp = katon.fire_power
                    grade = "fire"
                    grade_strength = min(1.0, fp * 0.9)
                    if katon.is_firing:
                        director.set_continuous_action(
                            shake_amp=3.5 + 5.0 * min(fp, 1.2),
                            speed_lines=min(0.95, 0.35 + 0.55 * fp),
                            speed_color=(90, 200, 255),
                            focus=katon.mouth_norm,
                        )
                elif chidori.is_active:
                    grade = "lightning"
                    grade_strength = 0.85
                    director.set_continuous_action(
                        shake_amp=2.6,
                        speed_lines=0.55,
                        speed_color=(255, 225, 130),
                        focus=chidori.focus_norm,
                    )
                elif rasengan.is_active:
                    grade = "lightning"
                    grade_strength = 0.72
                    director.set_continuous_action(
                        shake_amp=2.2,
                        speed_lines=0.48,
                        speed_color=(255, 235, 155),
                        focus=rasengan.focus_norm,
                    )
                elif domains.active_domain == "malevolent_shrine":
                    grade = "shrine"
                    grade_strength = 0.70
                    if slash_hit:
                        director.set_continuous_action(
                            shake_amp=6.5,
                            speed_lines=0.55,
                            speed_color=(45, 55, 255),
                            focus=(0.5, 0.48),
                        )
                elif domains.active_domain == "infinite_void":
                    grade = "void"
                    grade_strength = 0.65

                # Sinematik efekt aktifken el iskeleti çizgilerini gizle (temiz anime görüntüsü!)
                cinematic_busy = (
                    domains.is_active
                    or chidori.is_active
                    or rasengan.is_rendering
                    or katon.is_rendering
                    or extras.is_rendering
                )
                if show_hud and not cinematic_busy:
                    tracker.draw(display, obs)
                display = director.apply(display, grade=grade, grade_strength=grade_strength, now=now)
                if show_hud:
                    draw_hud(display, state, fps, engine, chidori, rasengan, katon, director, now)

                cv2.imshow("Shinobi Seals - Canli Algilama", display)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                elif key in (ord("h"), ord("H")):
                    show_hud = not show_hud
                elif key in (ord("c"), ord("C")):
                    engine.reset_combo()
                    chidori.cancel()
                    rasengan.cancel()
                    katon.cancel()
                    extras.cancel()
                    domains.cancel()
                elif key in (ord("p"), ord("P")):
                    if extras.trigger("hollow_purple", obs.left_lm, obs.right_lm, now=now):
                        director.trigger_callout("hollow_purple", duration=2.8, shake_amp=14.0, shake_dur=0.55, speed_dur=0.80, speed_color=(245, 95, 220), now=now)
                elif key in (ord("b"), ord("B")):
                    if extras.trigger("black_flash", obs.left_lm, obs.right_lm, now=now):
                        director.trigger_callout("black_flash", duration=2.0, shake_amp=16.0, shake_dur=0.35, speed_dur=0.55, speed_color=(45, 45, 255), now=now)
                elif key in (ord("t"), ord("T")):
                    if extras.trigger("shinra_tensei", obs.left_lm, obs.right_lm, now=now):
                        director.trigger_callout("shinra_tensei", duration=2.2, shake_amp=15.0, shake_dur=0.45, speed_dur=0.65, speed_color=(240, 240, 255), now=now)
                elif key in (ord("k"), ord("K")):
                    if kage_bunshin.trigger(clean_frame.shape, now=now, force_toggle=True):
                        director.trigger_callout(
                            "kage_bunshin",
                            duration=2.4,
                            shake_amp=9.0,
                            shake_dur=0.32,
                            speed_dur=0.50,
                            speed_color=(225, 238, 255),
                            now=now,
                        )
                elif key in (ord("l"), ord("L")):
                    if chidori.is_active or chidori.is_armed:
                        chidori.cancel()
                    else:
                        chidori.arm(now=now)
                elif key in (ord("r"), ord("R")):
                    _activate_rasengan(now, force=True)
                elif key in (ord("f"), ord("F")):
                    if katon.is_armed:
                        katon.ignite(obs.left_lm, obs.right_lm, now=now, forced=True)
                    elif katon.is_firing:
                        katon.cancel()
                    else:
                        katon.arm(now=now)
                elif key in (ord("v"), ord("V")):
                    _activate_domain("infinite_void", now, force=True)
                elif key in (ord("s"), ord("S")):
                    _activate_domain("malevolent_shrine", now, force=True)
        finally:
            domains.close()
            katon.close()
            rasengan.close()
            chidori.close()
            kage_bunshin.close()
            face_mesh.close()

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
