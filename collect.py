"""Kameradan el mührü verisi toplamak için interaktif araç.

İki elinle mühür yaparken klavyeye basmana gerek kalmaz:
- `SPACE` veya `R` tuşuna bas -> 3 saniye geri sayım başlar -> ellerini hazırlarsın ->
  otomatik olarak 120 karelik seri kayıt alır ve anında diske kaydeder!

Kontroller:
    N / P  (veya ] / [) : Sonraki / önceki mühür
    SPACE / R           : Geri sayımlı seri kayıt başlat / durdur
    X                   : Seçili mührün tüm kayıtlarını sil (yeniden çekmek için)
    Q / ESC             : Çıkış
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from shinobi.gpu import configure_runtime_env

configure_runtime_env(prefer_gpu=True)

import cv2
import numpy as np

from shinobi.config import DEFAULT_CAMERA_INDEX, SAMPLES_DIR, SEALS, SealSpec
from shinobi.features import pack_raw_sample
from shinobi.hand_tracker import HandTracker


def load_seal_samples(samples_dir: Path, seal_id: str) -> list[np.ndarray]:
    path = samples_dir / f"{seal_id}.npy"
    if not path.exists():
        return []
    arr = np.load(path)
    if arr.ndim != 2 or arr.shape[1] != 128:
        return []
    return [row.astype(np.float32) for row in arr]


def save_seal_samples(samples_dir: Path, seal_id: str, samples: list[np.ndarray]) -> None:
    samples_dir.mkdir(parents=True, exist_ok=True)
    path = samples_dir / f"{seal_id}.npy"
    if not samples:
        if path.exists():
            path.unlink()
        return
    arr = np.vstack(samples).astype(np.float32)
    np.save(path, arr)


def draw_panel(
    frame: np.ndarray,
    seal_list: list[SealSpec],
    seal_idx: int,
    counts: dict[str, int],
    num_hands: int,
    state: str,
    countdown_left: float,
    burst_captured: int,
    burst_target: int,
    status_msg: str,
) -> None:
    h, w = frame.shape[:2]
    seal = seal_list[seal_idx]
    sample_count = counts.get(seal.id, 0)
    sidebar_w = 225

    # Üst, alt ve sağ liste paneli
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 96), (18, 20, 26), -1)
    cv2.rectangle(overlay, (0, h - 40), (w, h), (18, 20, 26), -1)
    cv2.rectangle(overlay, (w - sidebar_w, 96), (w, h - 40), (16, 18, 24), -1)
    cv2.addWeighted(overlay, 0.78, frame, 0.22, 0, frame)

    title = f"[{seal_idx + 1}/{len(seal_list)}] {seal.id.upper()} ({seal.japanese})"
    cv2.putText(frame, title, (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, seal.hint, (16, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (190, 205, 220), 1, cv2.LINE_AA)

    # Sağ üst: örnek sayısı & el durumu
    count_color = (90, 230, 120) if sample_count >= 100 else (80, 200, 255)
    cv2.putText(
        frame,
        f"Kayitli: {sample_count}",
        (w - sidebar_w + 12, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.68,
        count_color,
        2,
        cv2.LINE_AA,
    )
    hand_text = {0: "EL YOK", 1: "1 EL", 2: "2 EL OK"}[num_hands]
    hand_color = {0: (70, 70, 240), 1: (60, 200, 255), 2: (90, 235, 110)}[num_hands]
    cv2.putText(frame, hand_text, (w - sidebar_w + 12, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.62, hand_color, 2, cv2.LINE_AA)

    if status_msg:
        cv2.putText(frame, status_msg, (16, 84), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (120, 235, 160), 1, cv2.LINE_AA)

    # Sağ kenar: tüm mühür listesi ve kayıt sayıları
    list_top = 116
    row_h = min(26, max(18, (h - 165) // max(len(seal_list), 1)))
    for i, sp in enumerate(seal_list):
        y = list_top + i * row_h
        cnt = counts.get(sp.id, 0)
        is_sel = i == seal_idx
        if is_sel:
            cv2.rectangle(frame, (w - sidebar_w + 4, y - 15), (w - 4, y + 6), (45, 70, 130), -1)
        marker = ">" if is_sel else " "
        txt_col = (255, 255, 255) if is_sel else ((100, 230, 130) if cnt >= 100 else (175, 185, 195))
        line = f"{marker} {sp.id:<13} {cnt:>4d}"
        cv2.putText(frame, line, (w - sidebar_w + 10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.48, txt_col, 1, cv2.LINE_AA)

    # Geri sayım / kayıt göstergesi (sol-orta ana alanda)
    usable_w = w - sidebar_w
    if state == "countdown":
        secs = max(1, int(np.ceil(countdown_left)))
        cv2.putText(
            frame,
            f"HAZIRLAN: {secs}",
            (usable_w // 2 - 140, h // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.5,
            (50, 210, 255),
            4,
            cv2.LINE_AA,
        )
    elif state == "recording":
        cv2.circle(frame, (30, 126), 10, (40, 40, 255), -1)
        cv2.putText(
            frame,
            f"KAYIT ({seal.id.upper()}): {burst_captured}/{burst_target}",
            (50, 133),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (80, 100, 255),
            2,
            cv2.LINE_AA,
        )
        bar_w = int((usable_w - 32) * (burst_captured / max(burst_target, 1)))
        cv2.rectangle(frame, (16, 146), (usable_w - 16, 158), (60, 60, 70), -1)
        cv2.rectangle(frame, (16, 146), (16 + bar_w, 158), (50, 80, 255), -1)

    # Alt kısayol çubuğu
    help_text = "[SPACE/R] Kayit   [N/P] Sonraki/Onceki Muhur   [X] Seciliyi Sil   [Q] Cikis"
    cv2.putText(frame, help_text, (14, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (210, 215, 225), 1, cv2.LINE_AA)


def main() -> None:
    parser = argparse.ArgumentParser(description="Kameradan Naruto el mührü verisi toplar.")
    parser.add_argument("--camera", type=int, default=DEFAULT_CAMERA_INDEX, help="Kamera indeksi (varsayılan: 0)")
    parser.add_argument("--burst", type=int, default=120, help="Her kayıtta alınacak örnek sayısı (varsayılan: 120)")
    parser.add_argument("--countdown", type=float, default=3.0, help="Kayıt öncesi geri sayım saniyesi (varsayılan: 3.0)")
    parser.add_argument(
        "--seals",
        type=str,
        default="",
        help="Sadece belirli mühürlerle çalış (virgülle ayır, ör: idle,kage_bunshin,tiger,snake,ram)",
    )
    args = parser.parse_args()

    if args.seals.strip():
        wanted = [s.strip() for s in args.seals.split(",") if s.strip()]
        seal_list = [s for s in SEALS if s.id in wanted]
        if not seal_list:
            raise ValueError(f"Geçerli mühür bulunamadı: {wanted}")
    else:
        seal_list = list(SEALS)

    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    dataset: dict[str, list[np.ndarray]] = {
        s.id: load_seal_samples(SAMPLES_DIR, s.id) for s in seal_list
    }

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f"Kamera açılamadı (index={args.camera}).")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    seal_idx = 0
    state = "idle"  # idle | countdown | recording
    countdown_end = 0.0
    burst_captured = 0
    status_msg = "SPACE/R ile kayit baslat. Kayit sirasinda ellerini hafifce cevirip oynat."
    status_until = time.monotonic() + 8.0

    print("=== Shinobi Veri Toplama Aracı ===")
    print("İpucu: İlk test için 4-5 mühür (ör. idle, kage_bunshin, tiger, snake, ram) yeterli!")
    print("Her biri için 1 kez SPACE'e basıp 120 örnek toplaman yaklaşık 2 dakika sürer.")

    with HandTracker() as tracker:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)  # Ayna görüntüsü
            obs = tracker.process(frame)
            tracker.draw(frame, obs)

            current_seal = seal_list[seal_idx]
            now = time.monotonic()

            if state == "countdown":
                if now >= countdown_end:
                    state = "recording"
                    burst_captured = 0
            elif state == "recording":
                if obs.num_hands > 0:
                    packed = pack_raw_sample(obs.left_lm, obs.right_lm)
                    dataset[current_seal.id].append(packed)
                    burst_captured += 1
                    if burst_captured >= args.burst:
                        save_seal_samples(SAMPLES_DIR, current_seal.id, dataset[current_seal.id])
                        state = "idle"
                        status_msg = f"Kaydedildi! {current_seal.id}: toplam {len(dataset[current_seal.id])} ornek."
                        status_until = now + 4.0
                        print(f"[KAYIT] {current_seal.id}: toplam {len(dataset[current_seal.id])} örnek")

            shown_msg = status_msg if now < status_until else ""
            counts_now = {s.id: len(dataset[s.id]) for s in seal_list}
            draw_panel(
                frame=frame,
                seal_list=seal_list,
                seal_idx=seal_idx,
                counts=counts_now,
                num_hands=obs.num_hands,
                state=state,
                countdown_left=max(0.0, countdown_end - now),
                burst_captured=burst_captured,
                burst_target=args.burst,
                status_msg=shown_msg,
            )

            cv2.imshow("Shinobi Seals - Veri Toplama", frame)
            key = cv2.waitKey(1) & 0xFF

            if key in (ord("q"), 27):  # Q veya ESC
                if state == "recording":
                    save_seal_samples(SAMPLES_DIR, current_seal.id, dataset[current_seal.id])
                break
            elif key in (ord(" "), ord("r"), ord("R")):
                if state == "idle":
                    state = "countdown"
                    countdown_end = time.monotonic() + args.countdown
                    burst_captured = 0
                else:
                    save_seal_samples(SAMPLES_DIR, current_seal.id, dataset[current_seal.id])
                    state = "idle"
                    status_msg = f"Kayit durduruldu. {current_seal.id}: {len(dataset[current_seal.id])} ornek."
                    status_until = time.monotonic() + 3.0
            elif key in (ord("n"), ord("N"), ord("]")):
                if state == "idle":
                    seal_idx = (seal_idx + 1) % len(seal_list)
            elif key in (ord("p"), ord("P"), ord("[")):
                if state == "idle":
                    seal_idx = (seal_idx - 1) % len(seal_list)
            elif key in (ord("x"), ord("X")):
                if state == "idle":
                    dataset[current_seal.id].clear()
                    save_seal_samples(SAMPLES_DIR, current_seal.id, [])
                    status_msg = f"{current_seal.id} verileri temizlendi."
                    status_until = time.monotonic() + 3.0
                    print(f"[TEMİZLENDİ] {current_seal.id}")

    cap.release()
    cv2.destroyAllWindows()

    print("\n=== Toplanan Veri Özeti ===")
    for s in seal_list:
        cnt = len(dataset[s.id])
        if cnt > 0:
            print(f"  - {s.id:<15}: {cnt} örnek")


if __name__ == "__main__":
    main()
