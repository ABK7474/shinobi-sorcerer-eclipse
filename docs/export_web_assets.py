"""Trained 20-class MLP model ağırlıklarını ve Blender 3D .glb + portreleri Web/PWA (docs/) klasörüne aktarır."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import joblib
import numpy as np

ROOT = Path("/home/abk/Masaüstü/shinobi-seals")
DOCS = ROOT / "docs"
MODEL_OUT = DOCS / "model"
ASSETS_OUT = DOCS / "assets"


def export_mlp() -> None:
    MODEL_OUT.mkdir(parents=True, exist_ok=True)
    bundle = joblib.load(ROOT / "models" / "seal_model.joblib")
    pipe = bundle["model"]
    classes = [str(c) for c in bundle["classes"]]

    scaler = pipe.named_steps["scaler"]
    clf = pipe.named_steps["clf"]

    # Tüm Float32 tensörlerini tek bir hızlı binary dosyaya paketle
    chunks: list[np.ndarray] = []
    manifest: list[dict] = []
    offset = 0

    def _add(name: str, arr: np.ndarray) -> None:
        nonlocal offset
        f32 = np.ascontiguousarray(arr, dtype=np.float32)
        chunks.append(f32.ravel())
        manifest.append({"name": name, "shape": list(f32.shape), "offset": offset, "length": int(f32.size)})
        offset += int(f32.size)

    _add("scaler_mean", scaler.mean_)
    _add("scaler_scale", scaler.scale_)
    for i, (w, b) in enumerate(zip(clf.coefs_, clf.intercepts_)):
        _add(f"W{i}", w)
        _add(f"b{i}", b)

    all_f32 = np.concatenate(chunks).astype("<f4")
    bin_path = MODEL_OUT / "seal_mlp.bin"
    bin_path.write_bytes(all_f32.tobytes())

    meta = {
        "classes": classes,
        "feature_dim": int(scaler.mean_.shape[0]),
        "num_layers": len(clf.coefs_),
        "activation": str(clf.activation),
        "tensors": manifest,
    }
    (MODEL_OUT / "seal_mlp_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[WEB EXPORT] MLP exported: {bin_path.name} ({bin_path.stat().st_size / 1024:.1f} KB, {len(classes)} classes)")


def copy_assets() -> None:
    models_dst = ASSETS_OUT / "models"
    ui_dst = ASSETS_OUT / "ui"
    models_dst.mkdir(parents=True, exist_ok=True)
    ui_dst.mkdir(parents=True, exist_ok=True)

    for glb in (ROOT / "godot3d" / "assets" / "models").glob("*.glb"):
        shutil.copy2(glb, models_dst / glb.name)
    for png in (ROOT / "godot3d" / "assets" / "ui").glob("*.png"):
        shutil.copy2(png, ui_dst / png.name)
    print(f"[WEB EXPORT] Copied Blender .glb models & UI textures to {ASSETS_OUT}")


if __name__ == "__main__":
    export_mlp()
    copy_assets()
