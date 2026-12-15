"""Çok kanallı Pygame ses motoru: Prosedürel Japon Taiko & Shamisen BGM + Anime SFX.

ÖNEMLİ: sounddevice.play() KULLANILMAZ — mikrofon (BreathDetector) ile çakışma olmaz!
Tüm sesler pygame.mixer stereo kanallarında sıfır bloklama ile mikslenir.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pygame

from shinobi.config import PROJECT_ROOT

SOUNDS_DIR = PROJECT_ROOT / "assets" / "sounds"
SR = 22050


def _to_stereo_sound(mono: np.ndarray, volume: float = 0.75, pan: float = 0.0) -> pygame.mixer.Sound:
    """Float32 [-1, 1] mono diziyi stereo int16 pygame.mixer.Sound nesnesine çevirir."""
    sig = np.clip(mono, -1.0, 1.0) * float(volume)
    left_gain = float(np.clip(1.0 - max(0.0, pan), 0.15, 1.0))
    right_gain = float(np.clip(1.0 - max(0.0, -pan), 0.15, 1.0))
    stereo = np.column_stack([sig * left_gain, sig * right_gain])
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)
    return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))


def _shamisen_pluck(freq: float, dur: float, sr: int = SR, bright: float = 1.0) -> np.ndarray:
    """Japon Shamisen / Koto tınılı keskin telli vurum sentezi."""
    n = max(1, int(dur * sr))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    # Keskin vurma tıkı + 3 harmonik + hafif pitch bend
    bend = 1.0 + 0.018 * np.exp(-t * 42.0)
    phase = 2.0 * np.pi * np.cumsum(freq * bend) / sr
    body = (
        0.58 * np.sin(phase)
        + 0.28 * bright * np.sin(2.0 * phase + 0.4) * np.exp(-t * 6.5)
        + 0.14 * bright * np.sin(3.0 * phase) * np.exp(-t * 11.0)
        + 0.08 * np.sin(4.0 * phase) * np.exp(-t * 18.0)
    )
    # Bachi (mızrap) vuruşu
    rng = np.random.default_rng(int(freq * 10) % 9999 + 7)
    pick = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 95.0) * 0.22
    env = (1.0 - np.exp(-t * 220.0)) * np.exp(-t * (4.8 / max(dur, 0.15)))
    return np.tanh((body + pick) * env * 1.4).astype(np.float32)


def _taiko_hit(dur: float = 0.36, pitch_start: float = 135.0, pitch_end: float = 48.0, rim: bool = False) -> np.ndarray:
    """O-daiko / Shime-daiko Japon savaş davulu vuruşu."""
    n = max(1, int(dur * SR))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(31 if rim else 17)
    if rim:
        # Keskin tahta/kenar vuruşu (Ka!)
        tone = np.sin(2.0 * np.pi * 680.0 * t) * 0.4 + np.sin(2.0 * np.pi * 1140.0 * t) * 0.3
        noise = rng.standard_normal(n).astype(np.float32) * 0.45
        env = np.exp(-t * 36.0)
        return np.tanh((tone + noise) * env * 1.5).astype(np.float32)
    freq = pitch_end + (pitch_start - pitch_end) * np.exp(-t * 22.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    sub = np.sin(phase) + 0.35 * np.sin(2.0 * phase) * np.exp(-t * 12.0)
    slap = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 75.0) * 0.35
    env = (1.0 - np.exp(-t * 260.0)) * np.exp(-t * 7.2)
    return np.tanh((sub + slap) * env * 1.35).astype(np.float32)


def _mix_into(buf: np.ndarray, clip: np.ndarray, start_idx: int, gain: float = 1.0) -> None:
    if start_idx >= len(buf):
        return
    end = min(len(buf), start_idx + len(clip))
    length = end - start_idx
    if length > 0:
        buf[start_idx:end] += clip[:length] * gain


def _synth_bgm_menu() -> pygame.mixer.Sound:
    """Atmosferik Japon In-Sen (D, Eb, G, A, C) menü & hikaye müziği (~7.6s kusursuz döngü)."""
    bpm = 94.0
    beat = 60.0 / bpm
    total_beats = 12
    dur = beat * total_beats
    n = int(dur * SR)
    buf = np.zeros(n, dtype=np.float32)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)

    # Sıcak Shakuhachi / rüzgar drone (D2 + A2)
    drone = (
        0.13 * np.sin(2.0 * np.pi * 73.42 * t)
        + 0.08 * np.sin(2.0 * np.pi * 110.0 * t)
        + 0.04 * np.sin(2.0 * np.pi * 220.0 * t + 0.5 * np.sin(2.0 * np.pi * 0.4 * t))
    ) * (0.78 + 0.22 * np.sin(2.0 * np.pi * t / dur))
    buf += drone.astype(np.float32)

    # In-Sen Koto/Shamisen arpeji
    melody = [
        (0.0, 293.66, 0.9),   # D4
        (0.75, 311.13, 0.7),  # Eb4
        (1.5, 392.00, 0.9),   # G4
        (2.5, 440.00, 1.1),   # A4
        (4.0, 523.25, 0.8),   # C5
        (4.75, 440.00, 0.8),  # A4
        (5.5, 392.00, 1.0),   # G4
        (6.5, 311.13, 1.1),   # Eb4
        (8.0, 293.66, 0.9),   # D4
        (9.0, 440.00, 0.8),   # A4
        (9.75, 392.00, 0.8),  # G4
        (10.5, 311.13, 1.0),  # Eb4
    ]
    for b_pos, freq, ndur in melody:
        _mix_into(buf, _shamisen_pluck(freq, ndur, bright=0.85), int(b_pos * beat * SR), gain=0.40)

    # Uzak derin Taiko kalp atışı
    big_drum = _taiko_hit(0.55, 110.0, 42.0)
    for b_pos in (0.0, 4.0, 8.0, 10.5):
        _mix_into(buf, big_drum, int(b_pos * beat * SR), gain=0.45)

    # Döngü dikişini yumuşat
    fade = int(0.025 * SR)
    buf[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    buf[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return _to_stereo_sound(np.tanh(buf * 0.85), volume=0.42)


def _synth_bgm_battle(bpm: float = 138.0, final_boss: bool = False) -> pygame.mixer.Sound:
    """Yüksek enerjili Japon Taiko + Shamisen anime dövüş müziği (16 vuruşluk 4 bar döngü)."""
    beat = 60.0 / bpm
    total_beats = 16
    dur = beat * total_beats
    n = int(dur * SR)
    buf = np.zeros(n, dtype=np.float32)

    odaiko = _taiko_hit(0.32, 138.0, 46.0, rim=False)
    shime = _taiko_hit(0.16, 210.0, 95.0, rim=False)
    rim = _taiko_hit(0.09, 680.0, 400.0, rim=True)

    # 4 barlık yoğun Taiko ritmi
    for bar in range(4):
        base = bar * 4.0
        for off, drum, g in [
            (0.0, odaiko, 0.65),
            (0.5, shime, 0.34),
            (1.0, rim, 0.32),
            (1.5, odaiko, 0.52),
            (2.0, odaiko, 0.62),
            (2.5, shime, 0.38),
            (2.75, shime, 0.30),
            (3.0, rim, 0.36),
            (3.5, odaiko, 0.56),
            (3.75, rim, 0.28),
        ]:
            _mix_into(buf, drum, int((base + off) * beat * SR), gain=g)

    # Bas ostinato (D2 / Eb2 / C2)
    bass_notes = [
        (0.0, 73.42), (1.0, 73.42), (2.0, 73.42), (3.0, 65.41),
        (4.0, 73.42), (5.0, 73.42), (6.0, 77.78), (7.0, 73.42),
        (8.0, 87.31 if final_boss else 98.00), (9.0, 98.00), (10.0, 110.0), (11.0, 98.00),
        (12.0, 77.78), (13.0, 73.42), (14.0, 65.41), (15.0, 73.42),
    ]
    for b_pos, f in bass_notes:
        b_len = int(beat * 0.9 * SR)
        tt = np.linspace(0.0, beat * 0.9, b_len, endpoint=False, dtype=np.float32)
        wave = (np.sin(2.0 * np.pi * f * tt) + 0.45 * np.sin(4.0 * np.pi * f * tt)) * np.exp(-tt * 3.8)
        _mix_into(buf, np.tanh(wave * 1.4).astype(np.float32), int(b_pos * beat * SR), gain=0.34)

    # Keskin Japon Shamisen dövüş rifi (In-Sen scale)
    if final_boss:
        riff = [
            (0.0, 293.66, 0.35), (0.5, 311.13, 0.3), (1.0, 440.00, 0.45), (1.5, 415.30, 0.35),
            (2.0, 392.00, 0.35), (2.5, 311.13, 0.35), (3.0, 293.66, 0.55),
            (4.0, 293.66, 0.30), (4.5, 440.00, 0.35), (5.0, 523.25, 0.45), (5.5, 587.33, 0.45),
            (6.0, 622.25, 0.55), (7.0, 587.33, 0.45), (7.5, 440.00, 0.35),
            (8.0, 587.33, 0.40), (8.5, 622.25, 0.35), (9.0, 587.33, 0.35), (9.5, 523.25, 0.35),
            (10.0, 440.00, 0.45), (10.5, 392.00, 0.35), (11.0, 440.00, 0.55),
            (12.0, 622.25, 0.35), (12.5, 587.33, 0.35), (13.0, 440.00, 0.35), (13.5, 392.00, 0.35),
            (14.0, 311.13, 0.45), (14.5, 293.66, 0.35), (15.0, 261.63, 0.45), (15.5, 293.66, 0.35),
        ]
    else:
        riff = [
            (0.0, 293.66, 0.38), (0.5, 392.00, 0.35), (1.0, 440.00, 0.48), (1.75, 392.00, 0.28),
            (2.0, 311.13, 0.38), (2.5, 293.66, 0.42), (3.25, 261.63, 0.45),
            (4.0, 293.66, 0.38), (4.5, 392.00, 0.35), (5.0, 440.00, 0.42), (5.5, 523.25, 0.42),
            (6.0, 587.33, 0.55), (7.0, 523.25, 0.38), (7.5, 440.00, 0.38),
            (8.0, 523.25, 0.42), (8.5, 587.33, 0.38), (9.0, 622.25, 0.48), (9.75, 587.33, 0.28),
            (10.0, 523.25, 0.38), (10.5, 440.00, 0.45), (11.25, 392.00, 0.45),
            (12.0, 440.00, 0.38), (12.5, 392.00, 0.38), (13.0, 311.13, 0.42), (13.5, 293.66, 0.38),
            (14.0, 392.00, 0.42), (14.5, 311.13, 0.38), (15.0, 293.66, 0.55),
        ]

    for b_pos, freq, ndur in riff:
        _mix_into(buf, _shamisen_pluck(freq, ndur, bright=1.25), int(b_pos * beat * SR), gain=0.44)

    fade = int(0.015 * SR)
    buf[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    buf[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return _to_stereo_sound(np.tanh(buf * 0.85), volume=0.38)


def _synth_sfx_library() -> Dict[str, pygame.mixer.Sound]:
    """Oyundaki tüm teknikler, vuruşlar, alan açılışları ve arayüz için çok katmanlı SFX sentezi."""
    sfx: Dict[str, pygame.mixer.Sound] = {}
    rng = np.random.default_rng(42)

    def _t(dur: float) -> np.ndarray:
        return np.linspace(0.0, dur, max(1, int(dur * SR)), endpoint=False, dtype=np.float32)

    # Menü hareket / seçim / diyalog tıkı
    t = _t(0.07)
    sfx["menu_move"] = _to_stereo_sound(_shamisen_pluck(587.33, 0.07, bright=0.9), volume=0.42)
    sfx["menu_select"] = _to_stereo_sound(
        _shamisen_pluck(440.0, 0.16) + 0.7 * np.pad(_shamisen_pluck(880.0, 0.12), (int(0.04 * SR), 0))[:int(0.16 * SR)],
        volume=0.55,
    )
    t = _t(0.035)
    sfx["dialogue_blip"] = _to_stereo_sound(np.sin(2 * np.pi * 620 * t) * np.exp(-t * 85), volume=0.18)

    # El mührü tıkı (keskin ninja çakra mühür sesi)
    t = _t(0.11)
    snap = (np.sin(2 * np.pi * (950 - 520 * t / 0.11) * t) * 0.55 + rng.standard_normal(len(t)).astype(np.float32) * 0.45) * np.exp(-t * 42)
    sfx["seal_snap"] = _to_stereo_sound(np.tanh(snap * 1.5), volume=0.52)

    # Süper Cut-In Boom (dramatik anime bas düşüşü + metalik kılıç çınlaması)
    t = _t(0.55)
    f_drop = 150.0 * np.exp(-t * 5.2) + 34.0
    sub = np.sin(2 * np.pi * np.cumsum(f_drop) / SR) * np.exp(-t * 3.2)
    ring = (np.sin(2 * np.pi * 1380 * t) + 0.6 * np.sin(2 * np.pi * 2070 * t)) * np.exp(-t * 8.5) * 0.35
    sfx["cutin_boom"] = _to_stereo_sound(np.tanh((sub * 0.95 + ring) * 1.35), volume=0.72)

    # Kage Bunshin duman puf
    t = _t(0.32)
    noise = rng.standard_normal(len(t)).astype(np.float32)
    k = np.ones(11, dtype=np.float32) / 11.0
    puff = np.convolve(noise, k, mode="same") * np.exp(-t * 10.5)
    pop = np.sin(2 * np.pi * 130 * np.exp(-t * 14) * t) * np.exp(-t * 18) * 0.8
    sfx["poof"] = _to_stereo_sound(np.tanh((puff * 1.1 + pop) * 1.2), volume=0.65)

    # Katon ateş gürlemesi
    t = _t(0.68)
    noise = rng.standard_normal(len(t)).astype(np.float32)
    k = np.ones(23, dtype=np.float32) / 23.0
    roar = np.convolve(noise, k, mode="same") * 2.2
    rumble = np.sin(2 * np.pi * 68 * t + 3.0 * np.sin(2 * np.pi * 14 * t)) * 0.45
    env = np.minimum(1.0, t / 0.06) * np.exp(-t * 3.1)
    sfx["fire_whoosh"] = _to_stereo_sound(np.tanh((roar + rumble) * env * 1.25), volume=0.72)

    # Chidori — bin kuşun çığlığı (yüksek frekans elektrik cızırtısı)
    t = _t(0.55)
    chirp = np.zeros_like(t)
    for f0, fm, amp in [(1480, 38, 0.32), (2210, 54, 0.26), (3120, 79, 0.22), (4100, 110, 0.14)]:
        chirp += amp * np.sin(2 * np.pi * (f0 + 260 * np.sin(2 * np.pi * fm * t)) * t)
    crackle = rng.standard_normal(len(t)).astype(np.float32) * (np.sin(2 * np.pi * 88 * t) > 0.2).astype(np.float32) * 0.45
    env = np.minimum(1.0, t / 0.03) * np.exp(-t * 3.6)
    sfx["chidori"] = _to_stereo_sound(np.tanh((chirp + crackle) * env * 1.2), volume=0.62)

    # Rasengan — dönen rüzgar türbini + şok patlaması
    t = _t(0.58)
    freq = 160 + 460 * np.sin(np.pi * t / 0.58)
    whirl = np.sin(2 * np.pi * np.cumsum(freq) / SR) * 0.42
    wind = np.convolve(rng.standard_normal(len(t)).astype(np.float32), np.ones(9) / 9.0, mode="same") * 0.75
    boom = np.sin(2 * np.pi * 72 * np.exp(-t * 7.5) * t) * 0.85
    env = np.minimum(1.0, t / 0.04) * np.exp(-t * 3.4)
    sfx["rasengan_boom"] = _to_stereo_sound(np.tanh((whirl + wind + boom) * env * 1.25), volume=0.72)

    # Hollow Purple — uzayı silen derin mor titreşim
    t = _t(0.78)
    f1 = 190 * np.exp(-t * 1.8) + 46
    w1 = np.sin(2 * np.pi * np.cumsum(f1) / SR)
    w2 = 0.55 * np.sin(2 * np.pi * (f1 * 1.505) * t)
    w3 = 0.35 * np.sin(2 * np.pi * 620 * t) * np.exp(-t * 4.5)
    env = np.minimum(1.0, t / 0.05) * np.exp(-t * 2.2)
    sfx["hollow_purple"] = _to_stereo_sound(np.tanh((w1 + w2 + w3) * env * 1.35), volume=0.76)

    # Black Flash — uzay kırılması (sessiz darbe + patlayan kırmızı-siyah şimşek!)
    t = _t(0.52)
    crack = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 35) * 0.9
    sub = np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t * 6.5) + 32) / SR) * np.exp(-t * 3.8)
    spark = np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 14) * 0.38
    sfx["black_flash"] = _to_stereo_sound(np.tanh((crack + sub * 1.15 + spark) * 1.4), volume=0.80)

    # Shinra Tensei — yerçekimi itme şoku
    t = _t(0.56)
    f_s = 280 * np.exp(-t * 7.2) + 36
    wave = np.sin(2 * np.pi * np.cumsum(f_s) / SR) * np.exp(-t * 3.4)
    air = np.convolve(rng.standard_normal(len(t)).astype(np.float32), np.ones(15) / 15.0, mode="same") * np.exp(-t * 6.5)
    sfx["shinra"] = _to_stereo_sound(np.tanh((wave * 1.2 + air) * 1.3), volume=0.78)

    # Suiton — su ejderhası dalgası
    t = _t(0.60)
    noise = rng.standard_normal(len(t)).astype(np.float32)
    wash = np.convolve(noise, np.ones(17) / 17.0, mode="same") * (0.7 + 0.3 * np.sin(2 * np.pi * 7 * t))
    tone = np.sin(2 * np.pi * (220 + 180 * np.sin(2 * np.pi * 2.5 * t)) * t) * 0.25
    env = np.minimum(1.0, t / 0.08) * np.exp(-t * 2.8)
    sfx["suiton"] = _to_stereo_sound(np.tanh((wash * 1.5 + tone) * env), volume=0.68)

    # Gamabunta çağrı / yer sarsıntısı
    t = _t(0.65)
    thud = _taiko_hit(0.65, 115.0, 32.0)
    croak = np.sin(2 * np.pi * (145 + 35 * np.sin(2 * np.pi * 18 * t)) * t) * np.exp(-t * 4.5) * 0.35
    sfx["gamabunta"] = _to_stereo_sound(np.tanh((thud * 1.2 + croak) * 1.25), volume=0.78)

    # Kage Mane gölge bağlama
    t = _t(0.42)
    slide = np.sin(2 * np.pi * (180 - 95 * t / 0.42) * t) * 0.6 + np.sin(2 * np.pi * 340 * t) * 0.25
    sfx["kage_mane"] = _to_stereo_sound(slide * np.exp(-t * 5.2), volume=0.58)

    # Kawarimi kütük sesi
    t = _t(0.24)
    wood = np.sin(2 * np.pi * 320 * t) * np.exp(-t * 26) + np.sin(2 * np.pi * 510 * t) * np.exp(-t * 34) * 0.6
    sfx["kawarimi"] = _to_stereo_sound(np.tanh(wood * 1.4), volume=0.62)

    # Infinite Void alan açılışı (kozmik kristal çınlama + derin vakum)
    t = _t(0.95)
    chime = (
        np.sin(2 * np.pi * 528 * t) * 0.30
        + np.sin(2 * np.pi * 792 * t) * 0.22
        + np.sin(2 * np.pi * 1056 * t) * 0.16
    ) * np.exp(-t * 2.1)
    vacuum = np.sin(2 * np.pi * (95 - 55 * t / 0.95) * t) * np.exp(-t * 1.8) * 0.72
    sfx["void_open"] = _to_stereo_sound(np.tanh((chime + vacuum) * 1.2), volume=0.75)

    # Malevolent Shrine alan açılışı (karanlık tapınak çanı + kesik fırtınası)
    t = _t(0.95)
    bell = (
        np.sin(2 * np.pi * 146.8 * t) * 0.50
        + np.sin(2 * np.pi * 293.6 * t) * 0.30
        + np.sin(2 * np.pi * 415.3 * t) * 0.22
    ) * np.exp(-t * 1.9)
    sub = np.sin(2 * np.pi * 55 * t) * np.exp(-t * 1.5) * 0.55
    sfx["shrine_open"] = _to_stereo_sound(np.tanh((bell + sub) * 1.35), volume=0.78)

    # Domain Shatter (cam kırılması + devasa şok)
    t = _t(0.68)
    glass = (
        np.sin(2 * np.pi * 2450 * t) * np.exp(-t * 14) * 0.3
        + np.sin(2 * np.pi * 3310 * t) * np.exp(-t * 18) * 0.25
        + rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 16) * 0.65
    )
    boom = _taiko_hit(0.68, 160.0, 34.0)
    sfx["domain_shatter"] = _to_stereo_sound(np.tanh((glass + boom * 1.1) * 1.3), volume=0.80)

    # Kesik / vuruş / Counter Break / Blok / Boss şarj
    t = _t(0.16)
    sl = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 24) * 0.55 + np.sin(2 * np.pi * (1900 - 1300 * t / 0.16) * t) * np.exp(-t * 20) * 0.45
    sfx["slash"] = _to_stereo_sound(np.tanh(sl * 1.4), volume=0.58)
    sfx["hit_heavy"] = _to_stereo_sound(_taiko_hit(0.24, 175.0, 44.0), volume=0.72)
    sfx["hit_light"] = _to_stereo_sound(_taiko_hit(0.12, 240.0, 88.0), volume=0.55)

    t = _t(0.38)
    cb = (
        np.sin(2 * np.pi * 880 * t) * 0.42
        + np.sin(2 * np.pi * 1320 * t) * 0.32
        + _taiko_hit(0.38, 160.0, 40.0) * 0.85
    ) * np.exp(-t * 4.5)
    sfx["counter_break"] = _to_stereo_sound(np.tanh(cb * 1.45), volume=0.78)

    t = _t(0.14)
    sfx["block"] = _to_stereo_sound(np.sin(2 * np.pi * 520 * t) * np.exp(-t * 32), volume=0.50)

    t = _t(0.45)
    charge = np.sin(2 * np.pi * np.cumsum(110 + 340 * (t / 0.45) ** 2) / SR) * np.minimum(1.0, t / 0.12)
    sfx["boss_charge"] = _to_stereo_sound(charge * 0.65, volume=0.58)

    # Zafer / Yenilgi fanfarları
    v_dur = 1.25
    v_buf = np.zeros(int(v_dur * SR), dtype=np.float32)
    for pos, f in [(0.0, 293.66), (0.18, 392.00), (0.36, 440.00), (0.56, 587.33)]:
        _mix_into(v_buf, _shamisen_pluck(f, 0.55, bright=1.2), int(pos * SR), gain=0.6)
    _mix_into(v_buf, _taiko_hit(0.6, 130.0, 45.0), int(0.56 * SR), gain=0.7)
    sfx["victory"] = _to_stereo_sound(np.tanh(v_buf * 1.1), volume=0.72)

    d_dur = 1.15
    d_buf = np.zeros(int(d_dur * SR), dtype=np.float32)
    for pos, f in [(0.0, 311.13), (0.28, 293.66), (0.56, 220.00)]:
        _mix_into(d_buf, _shamisen_pluck(f, 0.55, bright=0.7), int(pos * SR), gain=0.55)
    _mix_into(d_buf, _taiko_hit(0.6, 95.0, 34.0), int(0.56 * SR), gain=0.65)
    sfx["defeat"] = _to_stereo_sound(np.tanh(d_buf * 1.1), volume=0.68)

    return sfx


class GameAudio:
    """Çok kanallı müzik ve ses efekt yöneticisi."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = False
        self.bgm_muted = False
        self.current_bgm: str | None = None
        self._bgm_channel: pygame.mixer.Channel | None = None
        self._bgm_tracks: Dict[str, pygame.mixer.Sound] = {}
        self._sfx: Dict[str, pygame.mixer.Sound] = {}

        if not enabled:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)  # Kanal 0 sadece BGM için ayrılır
            self._bgm_channel = pygame.mixer.Channel(0)
            self._bgm_tracks["menu"] = _synth_bgm_menu()
            self._bgm_tracks["battle"] = _synth_bgm_battle(bpm=138.0, final_boss=False)
            self._bgm_tracks["final"] = _synth_bgm_battle(bpm=152.0, final_boss=True)
            self._sfx = _synth_sfx_library()
            self._load_user_overrides()
            self.enabled = True
        except Exception as exc:
            print(f"[GameAudio] Ses başlatılamadı (sessiz mod): {exc}")
            self.enabled = False

    def _load_user_overrides(self) -> None:
        """assets/sounds/*.wav veya *.mp3 varsa otomatik üzerine yazar."""
        if not SOUNDS_DIR.exists():
            return
        for ext in ("*.wav", "*.ogg", "*.mp3"):
            for p in SOUNDS_DIR.glob(ext):
                try:
                    self._sfx[p.stem] = pygame.mixer.Sound(str(p))
                except Exception:
                    pass

    def play_bgm(self, track: str) -> None:
        if not self.enabled or self._bgm_channel is None:
            return
        if self.current_bgm == track and self._bgm_channel.get_busy():
            return
        snd = self._bgm_tracks.get(track)
        if snd is None:
            return
        self.current_bgm = track
        if not self.bgm_muted:
            self._bgm_channel.play(snd, loops=-1, fade_ms=350)

    def toggle_bgm(self) -> bool:
        self.bgm_muted = not self.bgm_muted
        if self.enabled and self._bgm_channel is not None:
            if self.bgm_muted:
                self._bgm_channel.fadeout(200)
            elif self.current_bgm and self.current_bgm in self._bgm_tracks:
                self._bgm_channel.play(self._bgm_tracks[self.current_bgm], loops=-1, fade_ms=250)
        return not self.bgm_muted

    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.enabled:
            return
        snd = self._sfx.get(name)
        if snd is None:
            return
        ch = pygame.mixer.find_channel(True)
        if ch is not None:
            ch.set_volume(float(np.clip(volume, 0.0, 1.0)))
            ch.play(snd)

    def close(self) -> None:
        if self.enabled:
            try:
                pygame.mixer.fadeout(150)
            except Exception:
                pass
