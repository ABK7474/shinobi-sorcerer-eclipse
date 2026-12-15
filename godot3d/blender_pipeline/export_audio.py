"""Godot 4 3D projesi için sesleri (.wav), portre/cut-in görsellerini ve fontları dışa aktarır."""

from __future__ import annotations

import os
import shutil
import wave
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import numpy as np
import pygame

import sys
PROJECT_ROOT = Path("/home/abk/Masaüstü/shinobi-seals")
sys.path.insert(0, str(PROJECT_ROOT))

from shinobi.game.assets import AssetManager  # noqa: E402
from shinobi.game.audio import SR, _synth_bgm_battle, _synth_bgm_menu, _synth_sfx_library  # noqa: E402

GODOT_ASSETS = PROJECT_ROOT / "godot3d" / "assets"
AUDIO_OUT = GODOT_ASSETS / "audio"
UI_OUT = GODOT_ASSETS / "ui"
FONTS_OUT = GODOT_ASSETS / "fonts"


def save_sound_wav(sound: pygame.mixer.Sound, path: Path) -> None:
    arr = pygame.sndarray.array(sound)
    if arr.dtype != np.int16:
        arr = arr.astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2 if arr.ndim == 2 else 1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.ascontiguousarray(arr).tobytes())


def main() -> None:
    AUDIO_OUT.mkdir(parents=True, exist_ok=True)
    UI_OUT.mkdir(parents=True, exist_ok=True)
    FONTS_OUT.mkdir(parents=True, exist_ok=True)

    pygame.init()
    pygame.display.set_mode((16, 16))
    pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)

    # 1. Japon BGM & Tüm SFX'leri WAV olarak Godot'a aktar
    bgms = {
        "bgm_menu": _synth_bgm_menu(),
        "bgm_battle": _synth_bgm_battle(bpm=138.0, final_boss=False),
        "bgm_final": _synth_bgm_battle(bpm=152.0, final_boss=True),
    }
    for name, snd in bgms.items():
        save_sound_wav(snd, AUDIO_OUT / f"{name}.wav")

    for name, snd in _synth_sfx_library().items():
        save_sound_wav(snd, AUDIO_OUT / f"sfx_{name}.wav")
    print(f"[EXPORT] Exported {len(bgms)} BGM + SFX WAV files to {AUDIO_OUT}")

    # 2. Portreler & Eğimli Cut-In göz şeritlerini Godot UI klasörüne aktar
    am = AssetManager(1280, 720)
    for key, ch in am.characters.items():
        pygame.image.save(ch.portrait, str(UI_OUT / f"{key}_portrait.png"))
        pygame.image.save(ch.cutin_strip, str(UI_OUT / f"{key}_cutin.png"))
    print(f"[EXPORT] Exported 4 character portraits & cut-in strips to {UI_OUT}")

    # 3. Türkçe + Japonca + Sembol fontlarını Godot'a kopyala
    font_map = {
        "NotoSans-Bold.ttf": Path("/usr/share/fonts/google-noto/NotoSans-Bold.ttf"),
        "NotoSans-Regular.ttf": Path("/usr/share/fonts/google-noto/NotoSans-Regular.ttf"),
        "DejaVuSans-Bold.ttf": Path("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf"),
        "NotoSerifCJK-VF.ttc": Path("/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc"),
    }
    for dst_name, src in font_map.items():
        if src.exists():
            shutil.copy2(src, FONTS_OUT / dst_name)
    print(f"[EXPORT] Copied fonts to {FONTS_OUT}")
    pygame.quit()


if __name__ == "__main__":
    main()
