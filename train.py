"""Toplanan el mührü örnekleriyle modeli eğitir, doğrular ve kaydeder.

Özellikler:
- Pozitif geometrik çoğaltma (hafif eğim/ölçek/gürültü)
- Otomatik "Zor Negatif" (Hard Negative) üretimi:
    * Eller ayrıkken (aynı parmak şekli, yanlış konum) -> idle
    * Dikey/yatay yönelim bozukken (90°/180° dönük) -> idle
    * Tek elin açısı bozukken -> idle
    * 2 elli mühürde sadece 1 el varken -> idle

Kullanım:
    python train.py
    python train.py --aug 4 --model auto
"""

from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from shinobi.config import MODEL_PATH, SAMPLES_DIR
from shinobi.features import (
    FEATURE_DIM,
    augment_landmarks,
    extract_features,
    make_hard_negative,
    unpack_raw_sample,
)


def load_raw_dataset(samples_dir: Path) -> tuple[np.ndarray, np.ndarray, dict[str, int]]:
    """data/samples/*.npy dosyalarından ham landmark verilerini yükler."""
    if not samples_dir.exists():
        raise FileNotFoundError(
            f"Veri klasörü bulunamadı: {samples_dir}\n"
            "Önce `python collect.py` çalıştırıp el mühürlerini kaydetmelisin."
        )

    all_raw: list[np.ndarray] = []
    all_labels: list[str] = []
    counts: dict[str, int] = {}

    for npy_path in sorted(samples_dir.glob("*.npy")):
        seal_id = npy_path.stem
        arr = np.load(npy_path)
        if arr.ndim != 2 or arr.shape[1] != 128 or len(arr) == 0:
            print(f"[ATLANDI] {npy_path.name}: geçersiz şekil {arr.shape}")
            continue
        counts[seal_id] = int(len(arr))
        all_raw.append(arr.astype(np.float32))
        all_labels.extend([seal_id] * len(arr))

    if len(counts) < 2:
        raise ValueError(
            f"En az 2 farklı mühür sınıfı gerekli (mevcut: {list(counts.keys())}).\n"
            "`python collect.py` ile en az 2 sınıf (ör. idle + kage_bunshin) kaydet."
        )

    X_raw = np.vstack(all_raw)
    y = np.asarray(all_labels)
    return X_raw, y, counts


def _two_hand_classes(X_raw: np.ndarray, y: np.ndarray) -> set[str]:
    """Örneklerinin en az %80'i iki elle çekilmiş mühür sınıflarını tespit eder."""
    result: set[str] = set()
    for cls in set(str(c) for c in y):
        if cls == "idle":
            continue
        subset = X_raw[y == cls]
        ratio = float(((subset[:, 0] > 0.5) & (subset[:, 1] > 0.5)).mean())
        if ratio >= 0.80:
            result.add(cls)
    return result


def build_feature_matrix(
    X_raw: np.ndarray,
    y: np.ndarray,
    aug_factor: int = 0,
    hard_negatives: bool = False,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Ham landmark dizisini dengeli özellik matrisine dönüştürür (çoğaltma + dengeli zor negatiflerle)."""
    rng = np.random.default_rng(seed)
    feats: list[np.ndarray] = []
    labels: list[str] = []

    classes_present = sorted(set(str(c) for c in y))
    has_idle = "idle" in classes_present
    non_idle_classes = [c for c in classes_present if c != "idle"]
    two_hand_set = _two_hand_classes(X_raw, y) if hard_negatives and has_idle else set()

    # Zor negatif patlamasını önle: toplam yapay idle sayısı, tek bir mühür sınıfının ~2 katını geçmesin!
    avg_cls_augmented = max(200, int(np.median([int(np.sum(y == c)) for c in non_idle_classes]) * (aug_factor + 1))) if non_idle_classes else 400
    target_total_negs = int(avg_cls_augmented * 2.2)
    per_non_idle_sample_prob = (
        min(1.0, target_total_negs / max(1, int(np.sum(y != "idle")) * 3.5))
        if (hard_negatives and has_idle and non_idle_classes)
        else 0.0
    )

    for packed, label in zip(X_raw, y):
        lbl = str(label)
        left_lm, right_lm = unpack_raw_sample(packed)
        feats.append(extract_features(left_lm, right_lm))
        labels.append(lbl)

        for _ in range(aug_factor):
            aug_l, aug_r = augment_landmarks(
                left_lm,
                right_lm,
                rng,
                max_angle_deg=14.0,
                noise_std=0.008,
                scale_range=(0.86, 1.15),
            )
            feats.append(extract_features(aug_l, aug_r))
            labels.append(lbl)

        # idle.npy iki elle çekildiyse otomatik tek el serbest idle örnekleri de üret!
        if lbl == "idle" and left_lm is not None and right_lm is not None and aug_factor > 0:
            al, ar = augment_landmarks(left_lm, right_lm, rng, max_angle_deg=16.0, noise_std=0.008)
            feats.append(extract_features(al, None))
            labels.append("idle")
            feats.append(extract_features(None, ar))
            labels.append("idle")

        # Dengeli zor negatifler: konum veya 55-180° dikey/yatay açı bozuksa 'idle' öğret
        if per_non_idle_sample_prob > 0.0 and lbl != "idle":
            neg_kinds = ["separate", "rotate_both", "rotate_one"]
            if lbl in two_hand_set:
                neg_kinds.append("drop_one")
            for kind in neg_kinds:
                if rng.random() > per_non_idle_sample_prob:
                    continue
                neg = make_hard_negative(left_lm, right_lm, rng, kind)
                if neg is not None:
                    feats.append(extract_features(neg[0], neg[1]))
                    labels.append("idle")

    return np.asarray(feats, dtype=np.float32), np.asarray(labels)


def make_candidates(seed: int = 42) -> dict[str, object]:
    """Hızlı ve yüksek doğruluklu aday modeller."""
    return {
        "mlp": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    MLPClassifier(
                        hidden_layer_sizes=(256, 128),
                        activation="relu",
                        alpha=2e-3,
                        learning_rate_init=1e-3,
                        max_iter=400,
                        early_stopping=True,
                        n_iter_no_change=18,
                        random_state=seed,
                    ),
                ),
            ]
        ),
        "svm": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    CalibratedClassifierCV(
                        SVC(kernel="rbf", C=10.0, gamma="scale", random_state=seed),
                        cv=3,
                        ensemble=False,
                    ),
                ),
            ]
        ),
        "rf": RandomForestClassifier(
            n_estimators=250,
            max_depth=None,
            min_samples_leaf=1,
            random_state=seed,
            n_jobs=-1,
        ),
    }


def print_confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray, classes: list[str]) -> None:
    cm = confusion_matrix(y_true, y_pred, labels=classes)
    col_w = max(max(len(c) for c in classes), 6) + 2
    print("\nKarışıklık Matrisi (Satır=Gerçek, Sütun=Tahmin):")
    header = " " * col_w + "".join(f"{c[:col_w-1]:>{col_w}}" for c in classes)
    print(header)
    for cls, row in zip(classes, cm):
        row_str = "".join(f"{val:>{col_w}d}" for val in row)
        print(f"{cls[:col_w-1]:>{col_w}}{row_str}")


def evaluate_geometry_robustness(
    model: object,
    X_test_raw: np.ndarray,
    y_test_raw: np.ndarray,
    seed: int = 99,
) -> dict[str, float]:
    """Konum veya dikey/yatay açısı bozulmuş mühürlerin 'idle' olarak reddedilme oranını ölçer."""
    if "idle" not in set(str(c) for c in y_test_raw):
        return {}
    rng = np.random.default_rng(seed)
    two_hand_set = _two_hand_classes(X_test_raw, y_test_raw)
    report: dict[str, float] = {}

    for kind, label_tr in (
        ("separate", "Eller ayrık (yanlış konum)"),
        ("rotate_both", "90°/180° dönük (dikey/yatay yanlış)"),
        ("rotate_one", "Tek elin açısı bozuk"),
        ("drop_one", "Tek el eksik (2 elli mühürde)"),
    ):
        feats = []
        for packed, lbl in zip(X_test_raw, y_test_raw):
            if str(lbl) == "idle":
                continue
            if kind == "drop_one" and str(lbl) not in two_hand_set:
                continue
            l_lm, r_lm = unpack_raw_sample(packed)
            neg = make_hard_negative(l_lm, r_lm, rng, kind)
            if neg is not None:
                feats.append(extract_features(neg[0], neg[1]))
        if not feats:
            continue
        preds = model.predict(np.asarray(feats, dtype=np.float32))
        reject_rate = float(np.mean(preds == "idle"))
        report[kind] = reject_rate
        print(f"  - {label_tr:<38}: {reject_rate:.1%} doğru reddedildi (idle)")
    return report


def train_and_save(
    samples_dir: Path = SAMPLES_DIR,
    model_path: Path = MODEL_PATH,
    aug_factor: int = 4,
    hard_negatives: bool = True,
    model_choice: str = "auto",
    test_size: float = 0.2,
    seed: int = 42,
) -> dict:
    X_raw, y, counts = load_raw_dataset(samples_dir)
    classes = sorted(counts.keys())

    print("=== Veri Seti Özeti ===")
    for cid in classes:
        warn = "  (az örnek! en az ~80 önerilir)" if counts[cid] < 50 else ""
        print(f"  - {cid:<15}: {counts[cid]:>4d} örnek{warn}")
    print(f"  Toplam ham örnek: {len(X_raw)}\n")

    min_count = min(counts.values())
    stratify_y = y if min_count >= 5 else None
    X_train_raw, X_test_raw, y_train_raw, y_test_raw = train_test_split(
        X_raw, y, test_size=test_size, random_state=seed, stratify=stratify_y
    )

    neg_note = " + zor negatifler (konum/açı)" if (hard_negatives and "idle" in counts) else ""
    print(f"Özellikler çıkarılıyor (x{aug_factor + 1} çoğaltma{neg_note})...")
    X_train, y_train = build_feature_matrix(
        X_train_raw, y_train_raw, aug_factor=aug_factor, hard_negatives=hard_negatives, seed=seed
    )
    X_test, y_test = build_feature_matrix(
        X_test_raw, y_test_raw, aug_factor=0, hard_negatives=False, seed=seed
    )

    # Aday modelleri hem gerçek test seti HEM de geometrik zor negatifler üzerinde değerlendir
    X_neg_eval, y_neg_eval = None, None
    if hard_negatives and "idle" in counts:
        rng_ev = np.random.default_rng(seed + 77)
        two_hand_set = _two_hand_classes(X_test_raw, y_test_raw)
        nf = []
        for packed, lbl in zip(X_test_raw, y_test_raw):
            if str(lbl) == "idle":
                continue
            l_lm, r_lm = unpack_raw_sample(packed)
            kinds = ["separate", "rotate_both", "rotate_one"]
            if str(lbl) in two_hand_set:
                kinds.append("drop_one")
            for k in kinds:
                neg = make_hard_negative(l_lm, r_lm, rng_ev, k)
                if neg is not None:
                    nf.append(extract_features(neg[0], neg[1]))
        if nf:
            X_neg_eval = np.asarray(nf, dtype=np.float32)
            y_neg_eval = np.asarray(["idle"] * len(nf))

    candidates = make_candidates(seed=seed)
    if model_choice != "auto":
        if model_choice not in candidates:
            raise ValueError(f"Bilinmeyen model: {model_choice}. Seçenekler: auto, mlp, svm, rf")
        candidates = {model_choice: candidates[model_choice]}

    best_name = ""
    best_score = -1.0
    best_f1 = 0.0
    best_acc = 0.0
    best_pred = None
    best_clf = None

    print("\n=== Model Karşılaştırması ===")
    for name, clf in candidates.items():
        clf.fit(X_train, y_train)
        pred = clf.predict(X_test)
        acc = float(accuracy_score(y_test, pred))
        f1 = float(f1_score(y_test, pred, average="macro", zero_division=0))

        neg_acc = 1.0
        if X_neg_eval is not None and y_neg_eval is not None:
            neg_acc = float(accuracy_score(y_neg_eval, clf.predict(X_neg_eval)))
            combined = 0.60 * f1 + 0.40 * neg_acc
            print(
                f"  [{name.upper():<3}] Gerçek Acc: {acc:.2%} | Macro-F1: {f1:.2%} | "
                f"Konum/Açı Reddi: {neg_acc:.2%}"
            )
        else:
            combined = f1
            print(f"  [{name.upper():<3}] Gerçek Acc: {acc:.2%} | Macro-F1: {f1:.2%}")

        if combined > best_score:
            best_score = combined
            best_f1 = f1
            best_acc = acc
            best_name = name
            best_pred = pred
            best_clf = clf

    print(f"\n>>> Kazanan Model: {best_name.upper()} (Gerçek Acc: {best_acc:.2%}, Macro-F1: {best_f1:.2%})")
    print("\nSınıf Bazlı Rapor (Gerçek Test Seti):")
    print(classification_report(y_test, best_pred, labels=classes, zero_division=0))
    print_confusion_matrix(y_test, best_pred, classes)

    if best_clf is not None and "idle" in counts:
        print("\n=== Geometrik Dayanıklılık Testi (Konum & Dikey/Yatay Açı) ===")
        evaluate_geometry_robustness(best_clf, X_test_raw, y_test_raw)

    # Final modeli tüm veriler + çoğaltma + zor negatiflerle eğit
    print(f"\nFinal {best_name.upper()} modeli tüm veriyle eğitiliyor...")
    X_full, y_full = build_feature_matrix(
        X_raw, y, aug_factor=aug_factor, hard_negatives=hard_negatives, seed=seed + 1
    )
    final_model = make_candidates(seed=seed)[best_name]
    final_model.fit(X_full, y_full)
    # Tek kare canlı tahminde thread açma gecikmesini önlemek için RF'yi tek çekirdeğe çek
    if hasattr(final_model, "n_jobs"):
        final_model.n_jobs = 1

    bundle = {
        "model": final_model,
        "model_name": best_name,
        "classes": list(final_model.classes_),
        "feature_dim": FEATURE_DIM,
        "sample_counts": counts,
        "test_accuracy": best_acc,
        "test_macro_f1": best_f1,
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, model_path)
    print(f"\nModel kaydedildi: {model_path}")
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Naruto el mührü sınıflandırıcısını eğitir.")
    parser.add_argument("--aug", type=int, default=4, help="Örnek başına geometrik çoğaltma sayısı (varsayılan: 4)")
    parser.add_argument(
        "--no-hard-negatives",
        action="store_true",
        help="Otomatik konum/açı zor negatif üretimini kapat",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="mlp",
        choices=["auto", "mlp", "svm", "rf"],
        help="Kullanılacak model (varsayılan: mlp — <1 ms canlı hız ve keskin olasılıklar)",
    )
    parser.add_argument("--test-size", type=float, default=0.2, help="Test oranı (varsayılan: 0.2)")
    args = parser.parse_args()

    train_and_save(
        aug_factor=args.aug,
        hard_negatives=not args.no_hard_negatives,
        model_choice=args.model,
        test_size=args.test_size,
    )


if __name__ == "__main__":
    main()
