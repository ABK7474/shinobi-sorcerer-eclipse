"""20 el hareketinin tamamını efektsiz, saf tanıma modunda canlı doğrulama aracı.

Sağ panelde modeldeki tüm sınıfların canlı kontrol listesini gösterir; her bir hareketi
kamerada kararlı şekilde (~6 kare, >= %75 güven) yaptığında yeşil [OK] olarak işaretler.
Sol tarafta en yüksek 5 tahmin çubuğunu göstererek hangi iki hareketin karıştığını anında
yakalamanı sağlar.

Kullanım:
    python test_seals.py
Kontroller:
    R : Kontrol listesini sıfırla
    Q : Çıkış (terminalde geçen / geçmeyen özetini yazar)
"""

from __future__ import annotations

import argparse
import time
from collections import deque
from pathlib import Path

from shinobi.gpu import configure_runtime_env

configure_runtime_env(prefer_gpu=True)

import cv2
import joblib
import numpy as np

from shinobi.config import DEFAULT_CAMERA_INDEX, MODEL_PATH
from shinobi.features import extract_features
from shinobi.hand_tracker import HandTracker


def main() -> None:
    parser = argparse.ArgumentParser(description="Tüm eğitilmiş el hareketlerini tek tek canlı test eder.")
    parser.add_argument("--camera", type=int, default=DEFAULT_CAMERA_INDEX)
    parser.add_argument("--model", type=Path, default=MODEL_PATH)
    parser.add_argument("--threshold", type=float, default=0.75, help="[OK] için gereken minimum güven (varsayılan: 0.75)")
    parser.add_argument("--stable", type=int, default=6, help="[OK] için gereken kararlı kare sayısı (varsayılan: 6)")
    args = parser.parse_args()

    bundle = joblib.load(args.model)
    model = bundle["model"]
    if hasattr(model, "n_jobs"):
        model.n_jobs = 1
    classes: list[str] = [str(c) for c in bundle["classes"]]

    print(f"Model: {bundle['model_name'].upper()} | {len(classes)} sınıf | Test Acc: {bundle['test_accuracy']:.2%}")
    print("Her hareketi kamerada yap -> sağ listede yeşil [OK] olacak. Çıkmak için Q.")

    passed: dict[str, float] = {}  # seal_id -> peak confidence
    prob_window: deque[np.ndarray] = deque(maxlen=5)
    cand_seal: str | None = None
    cand_streak = 0

    cap = cv2.VideoCapture(args.camera, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f"Kamera açılamadı (index={args.camera})")
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    prev_t = time.monotonic()
    fps = 0.0

    with HandTracker() as tracker:
        while True:
            ok, raw = cap.read()
            if not ok:
                break
            frame = cv2.flip(raw, 1)
            obs = tracker.process(frame)
            tracker.draw(frame, obs)

            now = time.monotonic()
            fps = 0.85 * fps + 0.15 * (1.0 / max(now - prev_t, 1e-6))
            prev_t = now

            top5: list[tuple[str, float]] = []
            best_seal: str | None = None
            best_conf = 0.0

            if obs.num_hands > 0:
                feat = extract_features(obs.left_lm, obs.right_lm).reshape(1, -1)
                probs = model.predict_proba(feat)[0]
                prob_window.append(probs)
                avg_p = np.mean(prob_window, axis=0)
                order = np.argsort(avg_p)[::-1]
                top5 = [(classes[int(i)], float(avg_p[int(i)])) for i in order[:5]]
                best_seal, best_conf = top5[0]

                if best_conf >= args.threshold:
                    if best_seal == cand_seal:
                        cand_streak += 1
                    else:
                        cand_seal = best_seal
                        cand_streak = 1
                    if cand_streak >= args.stable:
                        prev_best = passed.get(best_seal, 0.0)
                        if best_seal not in passed:
                            print(f"  ✅ [OK] {best_seal:<18} ({best_conf:.0%})")
                        passed[best_seal] = max(prev_best, best_conf)
                else:
                    cand_streak = 0
            else:
                prob_window.clear()
                cand_seal = None
                cand_streak = 0

            # --- HUD ÇİZİMİ ---
            h, w = frame.shape[:2]
            sidebar_w = 245
            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (w - sidebar_w, 175), (16, 18, 24), -1)
            cv2.rectangle(overlay, (w - sidebar_w, 0), (w, h), (14, 16, 22), -1)
            cv2.rectangle(overlay, (0, h - 36), (w - sidebar_w, h), (16, 18, 24), -1)
            cv2.addWeighted(overlay, 0.80, frame, 0.20, 0, frame)

            # Sol üst: aktif tahmin & ilk 5 olasılık çubuğu
            lbl = f"{best_seal.upper()} ({best_conf:.0%})" if best_seal else "EL BEKLENIYOR..."
            lbl_col = (90, 245, 130) if (best_seal and best_conf >= args.threshold) else (180, 195, 215)
            cv2.putText(frame, lbl, (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.92, lbl_col, 2, cv2.LINE_AA)
            cv2.putText(
                frame,
                f"Eller: {obs.num_hands}  |  FPS: {fps:.1f}  |  Model: {bundle['model_name'].upper()}",
                (16, 62),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.50,
                (180, 195, 210),
                1,
                cv2.LINE_AA,
            )

            for idx, (cname, prob) in enumerate(top5):
                y = 88 + idx * 18
                cv2.putText(frame, f"{cname[:16]:<16}", (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (220, 225, 235), 1, cv2.LINE_AA)
                bx, bw = 160, 170
                cv2.rectangle(frame, (bx, y - 10), (bx + bw, y), (50, 55, 68), -1)
                fill = int(bw * np.clip(prob, 0.0, 1.0))
                bcol = (80, 235, 125) if prob >= args.threshold else (75, 175, 245)
                cv2.rectangle(frame, (bx, y - 10), (bx + fill, y), bcol, -1)
                cv2.putText(frame, f"{prob:>4.0%}", (bx + bw + 8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (210, 215, 225), 1, cv2.LINE_AA)

            # Sağ panel: 20 hareket kontrol listesi
            cv2.putText(
                frame,
                f"TEST LISTESI: {len(passed)}/{len(classes)}",
                (w - sidebar_w + 12, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.58,
                (100, 220, 255),
                2,
                cv2.LINE_AA,
            )
            row_h = min(24, max(16, (h - 50) // max(len(classes), 1)))
            for i, cid in enumerate(classes):
                y = 54 + i * row_h
                is_ok = cid in passed
                is_now = cid == best_seal and best_conf >= args.threshold
                if is_now:
                    cv2.rectangle(frame, (w - sidebar_w + 6, y - 14), (w - 6, y + 4), (45, 75, 125), -1)
                mark = "[OK]" if is_ok else "[  ]"
                col = (90, 240, 130) if is_ok else (175, 185, 200)
                pct = f"{passed[cid]:>3.0%}" if is_ok else "   "
                cv2.putText(frame, f"{mark} {cid[:14]:<14} {pct}", (w - sidebar_w + 10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.43, col, 1, cv2.LINE_AA)

            cv2.putText(
                frame,
                "[R] Listeyi Sifirla   [Q] Cikis & Ozet",
                (16, h - 12),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (200, 210, 220),
                1,
                cv2.LINE_AA,
            )

            cv2.imshow("Shinobi Seals - 20 Hareket Canli Dogrulama", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            elif key in (ord("r"), ord("R")):
                passed.clear()
                print("--- Kontrol listesi sıfırlandı ---")

    cap.release()
    cv2.destroyAllWindows()

    missing = [c for c in classes if c not in passed]
    print("\n=== CANLI DOĞRULAMA ÖZETİ ===")
    print(f"Geçen ({len(passed)}/{len(classes)}): {', '.join(sorted(passed.keys())) or '-'}")
    print(f"Eksik/Zorlanan ({len(missing)}): {', '.join(missing) or 'HİÇBİRİ — 20/20 KUSURSUZ!'}")


if __name__ == "__main__":
    main()
