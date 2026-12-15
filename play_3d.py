"""SHINOBI & SORCERER: ECLIPSE 3D — Tek Komutla Başlatıcı (RTX GPU Vision + Godot 4 Vulkan 3D).

Kullanım:
  .venv/bin/python play_3d.py              # Tam 3D oyun (Kamera + RTX GPU + Mikrofon + Godot 4 Vulkan)
  .venv/bin/python play_3d.py --no-camera  # Sadece klavye (1-0 / Q-R) ile 3D oyun
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GODOT_PROJECT = ROOT / "godot3d"
GODOT_CANDIDATES = [
    Path("/home/abk/.local/bin/godot"),
    Path("/home/abk/.local/opt/godot/Godot_v4.8-stable_linux.x86_64"),
]


def find_godot() -> str:
    for p in GODOT_CANDIDATES:
        if p.exists():
            return str(p)
    found = shutil.which("godot") or shutil.which("godot4")
    if found:
        return found
    raise FileNotFoundError("Godot 4 ikili dosyası bulunamadı (~/.local/bin/godot).")


def main() -> None:
    parser = argparse.ArgumentParser(description="SHINOBI & SORCERER: ECLIPSE 3D Başlatıcı")
    parser.add_argument("--camera", type=int, default=0, help="Kamera indeksi")
    parser.add_argument("--no-camera", action="store_true", help="Kamera/el mührü sunucusunu başlatma")
    args = parser.parse_args()

    godot_bin = find_godot()
    vision_proc: subprocess.Popen | None = None

    try:
        if not args.no_camera:
            print("[PLAY 3D] RTX 3060 GPU El Mührü & Mikrofon UDP Sunucusu başlatılıyor...")
            vision_proc = subprocess.Popen(
                [sys.executable, str(ROOT / "vision_server.py"), "--camera", str(args.camera)],
                cwd=str(ROOT),
            )
            time.sleep(0.8)

        print(f"[PLAY 3D] Godot 4 Vulkan 3D motoru açılıyor ({godot_bin})...")
        env = os.environ.copy()
        env.setdefault("DISPLAY", ":0")
        subprocess.run([godot_bin, "--path", str(GODOT_PROJECT)], env=env, check=False)
    finally:
        if vision_proc is not None and vision_proc.poll() is None:
            print("[PLAY 3D] El mührü sunucusu kapatılıyor...")
            vision_proc.terminate()
            try:
                vision_proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                vision_proc.kill()


if __name__ == "__main__":
    main()
