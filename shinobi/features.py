"""İki elli, konum, yönelim ve temas duyarlı el mührü özellik çıkarıcısı.

MediaPipe'tan gelen sol ve sağ el (21, 3) landmark koordinatlarını alır ve
hem parmak şekillerini, hem dikey/yatay yönelimleri, hem de iki elin
birbirine göre konum/temas/kesişim geometrisini yakalayan 235 boyutlu
özellik vektörüne dönüştürür.
"""

from __future__ import annotations

import numpy as np

FINGERTIP_IDS = (4, 8, 12, 16, 20)
INDEX_MID_SEG_IDS = (6, 7, 8, 10, 11, 12)  # İşaret ve orta parmak gövde + uçları

# (prev, joint, next) üçlüleri: her parmağın bükülme açısı
FINGER_ANGLE_TRIPLETS = (
    (1, 2, 4),    # Başparmak
    (5, 6, 8),    # İşaret
    (9, 10, 12),  # Orta
    (13, 14, 16), # Yüzük
    (17, 18, 20), # Serçe
)
# (mcp, pip, tip) üçlüleri: uzama oranı
FINGER_EXT_TRIPLETS = (
    (2, 3, 4),
    (5, 6, 8),
    (9, 10, 12),
    (13, 14, 16),
    (17, 18, 20),
)

FEATURE_DIM = 2 + (2 * 60) + (2 * 34) + 45  # 235 özellik
EPS = 1e-6


def _palm_scale(lm: np.ndarray) -> float:
    """Elin ölçeğini parmak bükülmesinden bağımsız olarak hesaplar."""
    d_mid = float(np.linalg.norm(lm[9] - lm[0]))
    d_width = float(np.linalg.norm(lm[5] - lm[17]))
    return max(d_mid, d_width, 1e-4)


def _unit_vec(v: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(v))
    if norm < EPS:
        return np.zeros(3, dtype=np.float32)
    return (v / norm).astype(np.float32)


def _palm_normal(lm: np.ndarray) -> np.ndarray:
    """Avuç içi düzleminin birim normal vektörünü döner."""
    v1 = lm[5] - lm[0]
    v2 = lm[17] - lm[0]
    return _unit_vec(np.cross(v1, v2))


def _hand_direction(lm: np.ndarray) -> np.ndarray:
    """Bilekten orta parmak köküne yön birim vektörü (dikey/yatay duruş)."""
    return _unit_vec(lm[9] - lm[0])


def _index_direction(lm: np.ndarray) -> np.ndarray:
    """İşaret parmağı kökünden ucuna yön birim vektörü (dikey/yatay parmak yönü)."""
    return _unit_vec(lm[8] - lm[5])


def _single_hand_features(lm: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    """Tek el için (60 normalize koordinat, 34 geometrik+yönelim tanımlayıcı) döner."""
    if lm is None:
        return np.zeros(60, dtype=np.float32), np.zeros(34, dtype=np.float32)

    scale = _palm_scale(lm)
    rel = (lm - lm[0]) / scale  # Bilek merkezli, ölçek bağımsız (yönelimi korur!)
    coords_flat = rel[1:].reshape(-1).astype(np.float32)  # 20 * 3 = 60

    geom: list[float] = []

    # 1) Parmak uçlarının bileğe mesafesi (5)
    for tip in FINGERTIP_IDS:
        geom.append(float(np.linalg.norm(rel[tip])))

    # 2) Parmak uçları arası ikili mesafeler (10)
    for i in range(len(FINGERTIP_IDS)):
        for j in range(i + 1, len(FINGERTIP_IDS)):
            t1, t2 = FINGERTIP_IDS[i], FINGERTIP_IDS[j]
            geom.append(float(np.linalg.norm(rel[t1] - rel[t2])))

    # 3) Parmak bükülme açılarının kosinüsü (5)
    for a, b, c in FINGER_ANGLE_TRIPLETS:
        v1 = rel[a] - rel[b]
        v2 = rel[c] - rel[b]
        denom = float(np.linalg.norm(v1) * np.linalg.norm(v2)) + EPS
        cos_val = float(np.clip(np.dot(v1, v2) / denom, -1.0, 1.0))
        geom.append(cos_val)

    # 4) Parmak düz/bükülü oranı (5)
    for mcp, pip, tip in FINGER_EXT_TRIPLETS:
        direct = float(np.linalg.norm(rel[tip] - rel[mcp]))
        path = float(
            np.linalg.norm(rel[pip] - rel[mcp]) + np.linalg.norm(rel[tip] - rel[pip])
        ) + EPS
        geom.append(direct / path)

    # 5) Açık dünya ekseni yönelim vektörleri: dikey/yatay ve avuç yönü (9)
    h_dir = _hand_direction(lm)
    i_dir = _index_direction(lm)
    p_norm = _palm_normal(lm)
    geom.extend(h_dir.tolist())
    geom.extend(i_dir.tolist())
    geom.extend(p_norm.tolist())

    return coords_flat, np.asarray(geom, dtype=np.float32)


def _inter_hand_features(
    left_lm: np.ndarray | None,
    right_lm: np.ndarray | None,
) -> np.ndarray:
    """İki el arasındaki bağıl konum, temas, kesişim ve açı etkileşimleri (45 özellik)."""
    if left_lm is None or right_lm is None:
        return np.zeros(45, dtype=np.float32)

    combined_scale = max(0.5 * (_palm_scale(left_lm) + _palm_scale(right_lm)), 1e-4)

    # Bağıl konum vektörleri (12): bilek, avuç merkezi, işaret PIP, orta PIP
    wrist_vec = np.clip((right_lm[0] - left_lm[0]) / combined_scale, -8.0, 8.0)
    palm_l = left_lm[[0, 5, 9, 13, 17]].mean(axis=0)
    palm_r = right_lm[[0, 5, 9, 13, 17]].mean(axis=0)
    palm_vec = np.clip((palm_r - palm_l) / combined_scale, -8.0, 8.0)
    idx_pip_vec = np.clip((right_lm[6] - left_lm[6]) / combined_scale, -8.0, 8.0)
    mid_pip_vec = np.clip((right_lm[10] - left_lm[10]) / combined_scale, -8.0, 8.0)

    # Sol ve sağ parmak uçları arası 5x5 mesafe matrisi (25)
    tip_dists: list[float] = []
    for lt in FINGERTIP_IDS:
        for rt in FINGERTIP_IDS:
            d = float(np.linalg.norm(left_lm[lt] - right_lm[rt])) / combined_scale
            tip_dists.append(min(d, 8.0))

    # İki el temas & parmak gövdesi kesişim mesafeleri (4)
    diff_all = left_lm[:, None, :] - right_lm[None, :, :]
    dist_all = np.linalg.norm(diff_all, axis=-1) / combined_scale
    min_all_dist = min(float(dist_all.min()), 8.0)
    mean_all_dist = min(float(dist_all.mean()), 8.0)

    seg_l = left_lm[list(INDEX_MID_SEG_IDS)]
    seg_r = right_lm[list(INDEX_MID_SEG_IDS)]
    dist_seg = np.linalg.norm(seg_l[:, None, :] - seg_r[None, :, :], axis=-1) / combined_scale
    min_seg_dist = min(float(dist_seg.min()), 8.0)
    mean_seg_dist = min(float(dist_seg.mean()), 8.0)

    # İki el arası yönelim ilişkileri (4)
    i_dir_l = _index_direction(left_lm)
    i_dir_r = _index_direction(right_lm)
    idx_dir_dot = float(np.clip(np.dot(i_dir_l, i_dir_r), -1.0, 1.0))
    idx_cross_z = float(np.clip(i_dir_l[0] * i_dir_r[1] - i_dir_l[1] * i_dir_r[0], -1.0, 1.0))
    normal_dot = float(np.clip(np.dot(_palm_normal(left_lm), _palm_normal(right_lm)), -1.0, 1.0))
    dir_dot = float(np.clip(np.dot(_hand_direction(left_lm), _hand_direction(right_lm)), -1.0, 1.0))

    return np.concatenate(
        [
            wrist_vec.astype(np.float32),
            palm_vec.astype(np.float32),
            idx_pip_vec.astype(np.float32),
            mid_pip_vec.astype(np.float32),
            np.asarray(tip_dists, dtype=np.float32),
            np.asarray(
                [
                    min_all_dist,
                    mean_all_dist,
                    min_seg_dist,
                    mean_seg_dist,
                    idx_dir_dot,
                    idx_cross_z,
                    normal_dot,
                    dir_dot,
                ],
                dtype=np.float32,
            ),
        ]
    )


def extract_features(
    left_lm: np.ndarray | None,
    right_lm: np.ndarray | None,
) -> np.ndarray:
    """Sol ve sağ el landmark'larından 235 boyutlu özellik vektörü çıkarır."""
    presence = np.asarray(
        [1.0 if left_lm is not None else 0.0, 1.0 if right_lm is not None else 0.0],
        dtype=np.float32,
    )
    l_coords, l_geom = _single_hand_features(left_lm)
    r_coords, r_geom = _single_hand_features(right_lm)
    inter = _inter_hand_features(left_lm, right_lm)

    vec = np.concatenate([presence, l_coords, r_coords, l_geom, r_geom, inter])
    return np.nan_to_num(vec, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def pack_raw_sample(
    left_lm: np.ndarray | None,
    right_lm: np.ndarray | None,
) -> np.ndarray:
    """Ham örneği diskte saklamak için sabit (128,) vektörüne paketler."""
    out = np.zeros(128, dtype=np.float32)
    if left_lm is not None:
        out[0] = 1.0
        out[2:65] = left_lm.reshape(-1)
    if right_lm is not None:
        out[1] = 1.0
        out[65:128] = right_lm.reshape(-1)
    return out


def unpack_raw_sample(
    packed: np.ndarray,
) -> tuple[np.ndarray | None, np.ndarray | None]:
    """(128,) ham vektörden (left_lm, right_lm) döner."""
    left_lm = packed[2:65].reshape(21, 3).copy() if packed[0] > 0.5 else None
    right_lm = packed[65:128].reshape(21, 3).copy() if packed[1] > 0.5 else None
    return left_lm, right_lm


def _rotate_xy(lm: np.ndarray, pivot: np.ndarray, angle_deg: float) -> np.ndarray:
    rad = np.deg2rad(angle_deg)
    c, s = float(np.cos(rad)), float(np.sin(rad))
    rot = np.array([[c, -s], [s, c]], dtype=np.float32)
    shifted = lm - pivot
    out = shifted.copy()
    out[:, :2] = shifted[:, :2] @ rot.T
    return (out + pivot).astype(np.float32)


def augment_landmarks(
    left_lm: np.ndarray | None,
    right_lm: np.ndarray | None,
    rng: np.random.Generator,
    max_angle_deg: float = 8.0,
    noise_std: float = 0.004,
    scale_range: tuple[float, float] = (0.90, 1.10),
) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Pozitif örnekler için hafif ölçek/eğim/gürültü çoğaltması (dikey/yatayı bozmaz)."""
    pts = []
    if left_lm is not None:
        pts.append(left_lm[0])
    if right_lm is not None:
        pts.append(right_lm[0])
    if not pts:
        return None, None
    pivot = np.mean(pts, axis=0)

    angle_deg = float(rng.uniform(-max_angle_deg, max_angle_deg))
    scale = float(rng.uniform(scale_range[0], scale_range[1]))

    def _transform(lm: np.ndarray | None) -> np.ndarray | None:
        if lm is None:
            return None
        scaled = (lm - pivot) * scale + pivot
        rotated = _rotate_xy(scaled, pivot, angle_deg)
        jitter = rng.normal(0.0, noise_std, size=rotated.shape).astype(np.float32)
        return (rotated + jitter).astype(np.float32)

    return _transform(left_lm), _transform(right_lm)


def make_hard_negative(
    left_lm: np.ndarray | None,
    right_lm: np.ndarray | None,
    rng: np.random.Generator,
    kind: str,
) -> tuple[np.ndarray | None, np.ndarray | None] | None:
    """Gerçek bir mühür örneğinin SADECE konumunu veya dikey/yatay açısını bozarak 'idle' örneği üretir.

    kind:
        - "separate"     : Aynı parmak şekilleri ama eller birbirinden ayrık
        - "rotate_both"  : İki el birlikte 55-135° veya 180° dönük (dikey <-> yatay)
        - "rotate_one"   : Tek elin açısı diğerine göre 55-140° bozuk
        - "drop_one"     : İki elli mühürde sadece tek el mevcut
    """
    if kind == "separate":
        if left_lm is None or right_lm is None:
            return None
        scale = max(0.5 * (_palm_scale(left_lm) + _palm_scale(right_lm)), 1e-4)
        # Rastgele yönde (yatay/dikey/çapraz) en az 1.4 avuç boyu ayır
        theta = float(rng.uniform(0.0, 2.0 * np.pi))
        dist = float(rng.uniform(1.4, 3.8)) * scale
        delta = np.array([np.cos(theta) * dist * 0.5, np.sin(theta) * dist * 0.5, 0.0], dtype=np.float32)
        return (left_lm - delta).astype(np.float32), (right_lm + delta).astype(np.float32)

    if kind == "rotate_both":
        pts = [lm[0] for lm in (left_lm, right_lm) if lm is not None]
        if not pts:
            return None
        pivot = np.mean(pts, axis=0)
        # +55..135°, -135..-55° veya 155..205° (ters)
        band = int(rng.integers(0, 3))
        if band == 0:
            ang = float(rng.uniform(55.0, 135.0))
        elif band == 1:
            ang = float(rng.uniform(-135.0, -55.0))
        else:
            ang = float(rng.uniform(155.0, 205.0))
        l_out = _rotate_xy(left_lm, pivot, ang) if left_lm is not None else None
        r_out = _rotate_xy(right_lm, pivot, ang) if right_lm is not None else None
        return l_out, r_out

    if kind == "rotate_one":
        if left_lm is None or right_lm is None:
            return None
        sign = 1.0 if rng.random() < 0.5 else -1.0
        ang = sign * float(rng.uniform(55.0, 140.0))
        if rng.random() < 0.5:
            pivot = left_lm[[0, 5, 9, 13, 17]].mean(axis=0)
            return _rotate_xy(left_lm, pivot, ang), right_lm.copy()
        pivot = right_lm[[0, 5, 9, 13, 17]].mean(axis=0)
        return left_lm.copy(), _rotate_xy(right_lm, pivot, ang)

    if kind == "drop_one":
        if left_lm is None or right_lm is None:
            return None
        if rng.random() < 0.5:
            return left_lm.copy(), None
        return None, right_lm.copy()

    return None
