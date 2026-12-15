"""478 noktalı 3D MediaPipe FaceLandmarker + gerçekçi Gojo Six Eyes & Sukuna yüz efektleri.

Özellikler:
- Gojo Six Eyes (六眼): Göz kapaklarının tam içine kırpılmış, göz kırpınca kapanan
  parlak buz mavisi kristal iris + limbal halka + ince ışık yansıması.
- Sukuna Lanet Dövmeleri (呪いの紋様): 478 3D yüz noktasına oturan, Multiply cilt
  karışımıyla gerçek ten gölgelerinin altına işlenmiş gibi duran siyah dövmeler +
  elmacık kemiklerinde 2. çift kızıl lanet gözü.
- Dudak açıklığı ve baş yönü (Katon ağız çıkışı & Domain 3D paralaksı için).
"""

from __future__ import annotations

import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from shinobi.config import FACE_LANDMARKER_MODEL_PATH, FACE_LANDMARKER_URL
from shinobi.gpu import configure_runtime_env

# MediaPipe 478 Face Mesh anatomik indeksleri
EYE1_CONTOUR = (33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7)
EYE2_CONTOUR = (362, 398, 384, 385, 386, 387, 388, 466, 263, 249, 390, 373, 374, 380, 381, 382)
IRIS1_IDS = (468, 469, 470, 471, 472)
IRIS2_IDS = (473, 474, 475, 476, 477)

# Sukuna alın, burun köprüsü, yanak ve çene 3D yüz kontur dizileri
SUKUNA_FOREHEAD_TOP = (103, 67, 109, 10, 338, 297, 332)
SUKUNA_FOREHEAD_MID = (104, 69, 108, 151, 337, 299, 333)
SUKUNA_NOSE_BRIDGE = (193, 168, 417)
SUKUNA_CHEEK_L_OUT = (127, 234, 93, 132, 58, 172, 136)
SUKUNA_CHEEK_R_OUT = (356, 454, 323, 361, 288, 397, 365)
SUKUNA_CHEEK_L_IN = (226, 111, 117, 118, 50, 207, 214)
SUKUNA_CHEEK_R_IN = (446, 340, 346, 347, 280, 427, 434)
SUKUNA_CHIN_BAND = (176, 148, 152, 377, 400)


def ensure_face_landmarker_model(model_path: Path = FACE_LANDMARKER_MODEL_PATH) -> Path:
    if model_path.exists() and model_path.stat().st_size > 1_000_000:
        return model_path
    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"478 noktalı yüz modeli indiriliyor -> {model_path} ...")
    urllib.request.urlretrieve(FACE_LANDMARKER_URL, str(model_path))
    print("İndirme tamamlandı.")
    return model_path


class FaceMeshTracker:
    """478 3D yüz + iris noktasını GPU (veya CPU yedekli) olarak gerçek zamanlı çıkarır."""

    def __init__(self, model_path: Path = FACE_LANDMARKER_MODEL_PATH, prefer_gpu: bool = True) -> None:
        has_gpu = configure_runtime_env(prefer_gpu=prefer_gpu)
        resolved = ensure_face_landmarker_model(model_path)
        model_bytes = resolved.read_bytes()

        self.backend = "CPU"
        self._landmarker = None

        if prefer_gpu and has_gpu:
            try:
                opts = mp_vision.FaceLandmarkerOptions(
                    base_options=mp_python.BaseOptions(
                        model_asset_buffer=model_bytes,
                        delegate=mp_python.BaseOptions.Delegate.GPU,
                    ),
                    running_mode=mp_vision.RunningMode.VIDEO,
                    num_faces=1,
                    min_face_detection_confidence=0.45,
                    min_face_presence_confidence=0.45,
                    min_tracking_confidence=0.45,
                )
                self._landmarker = mp_vision.FaceLandmarker.create_from_options(opts)
                self.backend = "GPU"
            except Exception:
                self._landmarker = None

        if self._landmarker is None:
            opts = mp_vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_buffer=model_bytes),
                running_mode=mp_vision.RunningMode.VIDEO,
                num_faces=1,
                min_face_detection_confidence=0.45,
                min_face_presence_confidence=0.45,
                min_tracking_confidence=0.45,
            )
            self._landmarker = mp_vision.FaceLandmarker.create_from_options(opts)
            self.backend = "CPU"

        print(f"[FaceMeshTracker] Çalışma modu: {self.backend}")
        self._last_ts_ms = 0

    def detect(self, bgr_frame: np.ndarray) -> np.ndarray | None:
        """(478, 3) float32 normalize yüz landmark dizisi döner (yoksa None)."""
        # 320x240 ölçeği 478 nokta için çok net ve hızlıdır
        small = cv2.resize(bgr_frame, (320, 240), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        now_ms = int(time.monotonic() * 1000)
        ts_ms = max(now_ms, self._last_ts_ms + 1)
        self._last_ts_ms = ts_ms

        res = self._landmarker.detect_for_video(mp_image, ts_ms)
        if not res.face_landmarks:
            return None
        lms = res.face_landmarks[0]
        return np.array([[p.x, p.y, p.z] for p in lms], dtype=np.float32)

    def close(self) -> None:
        self._landmarker.close()


def extract_mouth_and_head(lms: np.ndarray) -> tuple[tuple[float, float], tuple[float, float], float]:
    """478 noktadan ((mouth_x, mouth_y), (yaw, pitch), mouth_openness) çıkarır."""
    # İç üst dudak=13, iç alt dudak=14, ağız köşeleri=61,291
    mouth_x = float(0.5 * (lms[13, 0] + lms[14, 0]))
    mouth_y = float(0.5 * (lms[13, 1] + lms[14, 1]))
    mouth_w = max(float(np.hypot(lms[291, 0] - lms[61, 0], lms[291, 1] - lms[61, 1])), 1e-4)
    mouth_h = float(np.hypot(lms[14, 0] - lms[13, 0], lms[14, 1] - lms[13, 1]))
    openness = float(np.clip(mouth_h / mouth_w, 0.0, 1.2))

    # Baş yönü (yaw / pitch): göz ortasına göre burun ucu(1) kayması
    e1 = lms[33, :2]
    e2 = lms[263, :2]
    emid = 0.5 * (e1 + e2)
    edist = max(float(np.linalg.norm(e2 - e1)), 0.05)
    yaw = float(np.clip((lms[1, 0] - emid[0]) / edist * 1.4, -1.2, 1.2))
    pitch = float(np.clip((lms[1, 1] - emid[1]) / edist - 0.35, -0.5, 0.5))

    return (
        (float(np.clip(mouth_x, 0.08, 0.92)), float(np.clip(mouth_y, 0.10, 0.90))),
        (yaw, pitch),
        openness,
    )


def render_gojo_six_eyes(frame: np.ndarray, lms: np.ndarray, now: float, flare_boost: float = 0.0) -> None:
    """478 nokta ile göz kapaklarının TAM İÇİNE kırpılmış, göz kırpınca kapanan Gojo Six Eyes.

    flare_boost (0..1): Domain açılışında gözlerden taşan ikonik yatay anime ışık hüzmesi.
    """
    if len(lms) < 478:
        return
    h, w = frame.shape[:2]
    pulse = 0.92 + 0.12 * float(np.sin(now * 6.5))

    for contour_ids, iris_ids in ((EYE1_CONTOUR, IRIS1_IDS), (EYE2_CONTOUR, IRIS2_IDS)):
        poly = np.array([[int(lms[i, 0] * w), int(lms[i, 1] * h)] for i in contour_ids], dtype=np.int32)
        x1 = max(0, int(poly[:, 0].min()) - 18)
        y1 = max(0, int(poly[:, 1].min()) - 18)
        x2 = min(w, int(poly[:, 0].max()) + 18)
        y2 = min(h, int(poly[:, 1].max()) + 18)
        if x2 - x1 < 6 or y2 - y1 < 6:
            continue

        # Göz kapağı açıklığını ölç (göz kırpınca ~0 olur ve efekt doğalca kapanır!)
        eye_h = max(1, int(poly[:, 1].max() - poly[:, 1].min()))
        eye_w = max(1, int(poly[:, 0].max() - poly[:, 0].min()))
        open_ratio = float(np.clip((eye_h / eye_w - 0.10) / 0.22, 0.0, 1.0))
        if open_ratio < 0.08:
            continue

        rw, rh = x2 - x1, y2 - y1
        local_poly = poly - np.array([x1, y1], dtype=np.int32)

        lid_mask = np.zeros((rh, rw), dtype=np.float32)
        cv2.fillPoly(lid_mask, [local_poly], 1.0, cv2.LINE_AA)
        lid_mask = cv2.GaussianBlur(lid_mask, (3, 3), 0)

        icx = int(lms[iris_ids[0], 0] * w) - x1
        icy = int(lms[iris_ids[0], 1] * h) - y1
        rim_pts = np.array([[lms[i, 0] * w - x1, lms[i, 1] * h - y1] for i in iris_ids[1:]], dtype=np.float32)
        iris_r = max(3, int(round(float(np.mean(np.hypot(rim_pts[:, 0] - icx, rim_pts[:, 1] - icy))) * 1.12)))

        iris_img = np.zeros((rh, rw, 3), dtype=np.uint8)
        iris_alpha = np.zeros((rh, rw), dtype=np.float32)

        cv2.circle(iris_img, (icx, icy), iris_r + 1, (140, 65, 18), -1, cv2.LINE_AA)
        cv2.circle(iris_img, (icx, icy), max(2, int(iris_r * 0.88)), (255, 200, 65), -1, cv2.LINE_AA)
        cv2.circle(iris_img, (icx, icy), max(2, int(iris_r * 0.62)), (255, 242, 165), -1, cv2.LINE_AA)

        for deg in range(0, 360, 30):
            rad = np.deg2rad(deg + (now * 24.0) % 30)
            p_in = (int(icx + np.cos(rad) * iris_r * 0.30), int(icy + np.sin(rad) * iris_r * 0.30))
            p_out = (int(icx + np.cos(rad) * iris_r * 0.86), int(icy + np.sin(rad) * iris_r * 0.86))
            cv2.line(iris_img, p_in, p_out, (255, 252, 225), 1, cv2.LINE_AA)

        cv2.circle(iris_img, (icx, icy), max(1, int(iris_r * 0.28)), (95, 45, 15), -1, cv2.LINE_AA)
        cv2.circle(iris_img, (icx - max(1, iris_r // 3), icy - max(1, iris_r // 3)), max(1, iris_r // 4), (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(iris_alpha, (icx, icy), iris_r + 1, 0.88 * open_ratio, -1, cv2.LINE_AA)

        final_a = cv2.GaussianBlur(iris_alpha * lid_mask, (3, 3), 0)
        roi = frame[y1:y2, x1:x2]
        roi[:] = cv2.blendLinear(iris_img, roi, final_a, 1.0 - final_a)

        glow = np.zeros((rh, rw, 3), dtype=np.uint8)
        cv2.circle(glow, (icx, icy), max(5, int(iris_r * 2.4 * pulse)), (255, 195, 65), -1, cv2.LINE_AA)
        glow = cv2.GaussianBlur(glow, (0, 0), sigmaX=max(3.5, iris_r * 0.85))
        cv2.addWeighted(roi, 1.0, glow, (0.45 + 0.45 * flare_boost) * open_ratio, 0, dst=roi)

        # Açılış anında gözlerden yatay fışkıran ikonik anime Six Eyes ışık çizgisi!
        if flare_boost > 0.05:
            gx, gy = int(lms[iris_ids[0], 0] * w), int(lms[iris_ids[0], 1] * h)
            fl_len = int(iris_r * (5.5 + 11.0 * flare_boost))
            c_out = (int(255 * flare_boost), int(215 * flare_boost), int(95 * flare_boost))
            c_in = (int(255 * flare_boost), int(252 * flare_boost), int(235 * flare_boost))
            cv2.line(frame, (gx - fl_len, gy), (gx + fl_len, gy), c_out, max(2, int(iris_r * 0.55)), cv2.LINE_AA)
            cv2.line(frame, (gx - fl_len, gy), (gx + fl_len, gy), c_in, max(1, int(iris_r * 0.25)), cv2.LINE_AA)


def render_sukuna_face(
    frame: np.ndarray,
    lms: np.ndarray,
    now: float,
    mark_prog: float = 1.0,
    sub_eye_open: float = 1.0,
) -> None:
    """478 3D yüz noktasına oturan animasyonlu Multiply Sukuna dövmeleri + açılan 2. çift kızıl göz."""
    if len(lms) < 478:
        return
    h, w = frame.shape[:2]
    mp_k = float(np.clip(mark_prog, 0.0, 1.0))
    se_k = float(np.clip(sub_eye_open, 0.0, 1.0))
    if mp_k <= 0.02:
        return

    xs = lms[:, 0] * w
    ys = lms[:, 1] * h
    x1 = max(0, int(xs.min()) - 20)
    y1 = max(0, int(ys.min()) - 25)
    x2 = min(w, int(xs.max()) + 20)
    y2 = min(h, int(ys.max()) + 20)
    if x2 - x1 < 24 or y2 - y1 < 24:
        return

    rw, rh = x2 - x1, y2 - y1
    eye_dist = max(float(np.hypot(xs[263] - xs[33], ys[263] - ys[33])), 28.0)

    def _pts(ids: tuple[int, ...]) -> np.ndarray:
        return np.array([[int(xs[i]) - x1, int(ys[i]) - y1] for i in ids], dtype=np.int32)

    ink = np.zeros((rh, rw), dtype=np.float32)
    t_bold = max(2, int(round(eye_dist * 0.055)))
    t_med = max(2, int(round(eye_dist * 0.040)))
    t_fine = max(1, int(round(eye_dist * 0.028)))

    cv2.polylines(ink, [_pts(SUKUNA_FOREHEAD_TOP)], False, 0.90, t_bold, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_FOREHEAD_MID)], False, 0.82, t_med, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_NOSE_BRIDGE)], False, 0.92, t_bold, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_CHEEK_L_OUT)], False, 0.88, t_bold, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_CHEEK_R_OUT)], False, 0.88, t_bold, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_CHEEK_L_IN)], False, 0.84, t_med, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_CHEEK_R_IN)], False, 0.84, t_med, cv2.LINE_AA)
    cv2.polylines(ink, [_pts(SUKUNA_CHIN_BAND)], False, 0.82, t_fine, cv2.LINE_AA)
    cv2.fillPoly(ink, [_pts((151, 108, 9, 337))], 0.88, cv2.LINE_AA)

    ink = cv2.GaussianBlur(ink, (3, 3), 0) * mp_k
    roi = frame[y1:y2, x1:x2]
    skin_keep = np.clip(1.0 - ink * 0.86, 0.14, 1.0).astype(np.float32)
    dark_ink = np.full_like(roi, (14, 10, 18))
    roi[:] = cv2.blendLinear(roi, dark_ink, skin_keep, (1.0 - skin_keep) * 0.35)

    for contour_ids, iris_ids in ((EYE1_CONTOUR, IRIS1_IDS), (EYE2_CONTOUR, IRIS2_IDS)):
        local_poly = _pts(contour_ids)
        lid = np.zeros((rh, rw), dtype=np.float32)
        cv2.fillPoly(lid, [local_poly], 1.0, cv2.LINE_AA)
        icx = int(xs[iris_ids[0]]) - x1
        icy = int(ys[iris_ids[0]]) - y1
        rim_pts = np.array([[xs[i] - x1, ys[i] - y1] for i in iris_ids[1:]], dtype=np.float32)
        ir = max(3, int(round(float(np.mean(np.hypot(rim_pts[:, 0] - icx, rim_pts[:, 1] - icy))) * 1.05)))

        red_eye = np.zeros((rh, rw, 3), dtype=np.uint8)
        red_a = np.zeros((rh, rw), dtype=np.float32)
        cv2.circle(red_eye, (icx, icy), ir, (18, 22, 235), -1, cv2.LINE_AA)
        cv2.circle(red_eye, (icx, icy), max(1, int(ir * 0.35)), (10, 8, 16), -1, cv2.LINE_AA)
        cv2.circle(red_a, (icx, icy), ir, 0.78 * mp_k, -1, cv2.LINE_AA)
        a_clip = cv2.GaussianBlur(red_a * lid, (3, 3), 0)
        roi[:] = cv2.blendLinear(red_eye, roi, a_clip, 1.0 - a_clip)

    # 3) Gözlerin hemen altında ANİMASYONLU AÇILAN 2. ÇİFT LANET GÖZÜ!
    ux = np.array([xs[263] - xs[33], ys[263] - ys[33]], dtype=np.float32)
    angle_deg = float(np.rad2deg(np.arctan2(ux[1], ux[0])))
    sub_rx = max(6, int(eye_dist * 0.14))
    sub_ry = max(1, int(round(eye_dist * 0.056 * se_k)))

    glow = np.zeros((rh, rw, 3), dtype=np.uint8)
    for cheek_ids in ((111, 117, 118, 119), (340, 346, 347, 348)):
        cx = int(np.mean([xs[i] for i in cheek_ids])) - x1
        cy = int(np.mean([ys[i] for i in cheek_ids])) - y1
        # Kapalıyken ince siyah yarık çizgisi -> açıldıkça kızıl göz bebeği ortaya çıkar!
        cv2.ellipse(roi, (cx, cy), (sub_rx + 3, sub_ry + 2), angle_deg, 0, 360, (16, 10, 22), -1, cv2.LINE_AA)
        if se_k > 0.22:
            cv2.ellipse(roi, (cx, cy), (sub_rx, sub_ry), angle_deg, 0, 360, (25, 42, 242), -1, cv2.LINE_AA)
            cv2.ellipse(roi, (cx, cy), (max(2, sub_rx // 3), max(1, sub_ry - 1)), angle_deg, 0, 360, (12, 8, 16), -1, cv2.LINE_AA)
            cv2.circle(roi, (cx - max(1, sub_rx // 4), cy - 1), 1, (220, 235, 255), -1, cv2.LINE_AA)
            cv2.ellipse(glow, (cx, cy), (int(sub_rx * 1.7), int(max(3, sub_ry * 2.5))), angle_deg, 0, 360, (15, 32, 235), -1, cv2.LINE_AA)

    if se_k > 0.22:
        glow = cv2.GaussianBlur(glow, (0, 0), sigmaX=max(3.0, eye_dist * 0.07))
        cv2.addWeighted(roi, 1.0, glow, 0.52 * se_k, 0, dst=roi)
