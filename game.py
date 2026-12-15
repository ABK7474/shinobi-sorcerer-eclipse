"""SHINOBI & SORCERER: ECLIPSE — 2D Anime El Mührü Dövüş Oyunu Başlatıcısı.

Kullanım:
  python game.py                  # Tam oyun (Kamera + RTX GPU + Mikrofon + Japon BGM)
  python game.py --no-camera      # Sadece klavye (1-0 / Q-R) ile hızlı test
  python game.py --mode training  # Doğrudan Antrenman Arenası ile başlat
"""

from __future__ import annotations

import argparse

from shinobi.gpu import configure_runtime_env

configure_runtime_env(prefer_gpu=True)

from shinobi.config import DEFAULT_CAMERA_INDEX  # noqa: E402
from shinobi.game.engine import ShinobiSorcererGame  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="SHINOBI & SORCERER: ECLIPSE — 2D Anime Dövüş Oyunu")
    parser.add_argument("--camera", type=int, default=DEFAULT_CAMERA_INDEX, help="Kamera indeksi")
    parser.add_argument("--no-camera", action="store_true", help="Kamerasız klavye modu")
    parser.add_argument("--no-audio", action="store_true", help="Sessiz mod")
    parser.add_argument(
        "--mode",
        choices=("title", "story", "training"),
        default="title",
        help="Başlangıç ekranı",
    )
    args = parser.parse_args()

    game = ShinobiSorcererGame(
        enable_camera=not args.no_camera,
        enable_audio=not args.no_audio,
        start_mode=args.mode,
        camera_index=args.camera,
    )
    game.run()


if __name__ == "__main__":
    main()
