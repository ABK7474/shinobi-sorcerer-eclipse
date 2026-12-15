"""Godot 4 3D oyunu için RTX 3060 GPU El Mührü + Üfleme + PiP Kamera UDP Sunucusu.

Protokol (localhost UDP, <2 ms gecikme):
  - Port 17777 (JSON): {"seal": str|null, "conf": float, "combo": [...], "fps": float,
                        "camera_ok": bool, "breath": bool, "breath_power": float,
                        "events": [{"name": str, "sps": float}, ...]}
  - Port 17778 (Ham JPEG): 184x126 el iskeletli PiP kamera karesi (~6 KB/kare)
"""

from __future__ import annotations

import argparse
import json
import signal
import socket
import time

from shinobi.gpu import configure_runtime_env

configure_runtime_env(prefer_gpu=True)

import cv2  # noqa: E402
from shinobi.config import DEFAULT_CAMERA_INDEX, MODEL_PATH  # noqa: E402
from shinobi.game_vision import VisionBridge  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Shinobi 3D Godot UDP Vision Server")
    parser.add_argument("--camera", type=int, default=DEFAULT_CAMERA_INDEX)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--event-port", type=int, default=17777)
    parser.add_argument("--pip-port", type=int, default=17778)
    args = parser.parse_args()

    running = True

    def _stop(_sig, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    bridge = VisionBridge(model_path=MODEL_PATH, camera_index=args.camera, pip_size=(184, 126))
    bridge.start()
    bridge.set_breath_listening(True)
    print(f"[VisionServer] RTX GPU el mührü sunucusu başlatıldı -> UDP {args.host}:{args.event_port}/{args.pip_port}")

    last_pip_t = 0.0
    try:
        while running:
            snap = bridge.get_snapshot()
            events = bridge.poll_events()
            payload = {
                "seal": snap.current_seal,
                "conf": round(float(snap.confidence), 3),
                "combo": list(snap.combo),
                "fps": round(float(snap.cam_fps), 1),
                "camera_ok": bool(snap.camera_ok),
                "breath": bool(snap.breath_blowing),
                "breath_power": round(float(snap.breath_power), 3),
                "events": [{"name": e.name, "sps": round(float(e.sps), 2)} for e in events],
            }
            try:
                sock.sendto(json.dumps(payload, ensure_ascii=False).encode("utf-8"), (args.host, args.event_port))
            except OSError:
                pass

            now = time.monotonic()
            if snap.pip_rgb is not None and (now - last_pip_t) >= 0.05:
                last_pip_t = now
                bgr = cv2.cvtColor(snap.pip_rgb, cv2.COLOR_RGB2BGR)
                ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
                if ok and len(buf) < 60000:
                    try:
                        sock.sendto(buf.tobytes(), (args.host, args.pip_port))
                    except OSError:
                        pass

            time.sleep(0.016)
    finally:
        bridge.close()
        sock.close()
        print("[VisionServer] Durduruldu.")


if __name__ == "__main__":
    main()
