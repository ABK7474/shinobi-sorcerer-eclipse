"""NVIDIA EGL / MediaPipe GPU delegate otomatik yapılandırması (CPU yedekli)."""

from __future__ import annotations

import locale
import os
from pathlib import Path

NVIDIA_EGL_ICD = Path("/usr/share/glvnd/egl_vendor.d/10_nvidia.json")


def configure_runtime_env(prefer_gpu: bool = True) -> bool:
    """MediaPipe başlatılmadan önce locale ve NVIDIA EGL ortam değişkenini ayarlar.

    NVIDIA EGL ICD bulunduysa True döner.
    """
    try:
        locale.setlocale(locale.LC_ALL, "C")
    except locale.Error:
        pass

    if prefer_gpu and NVIDIA_EGL_ICD.exists():
        os.environ.setdefault("__EGL_VENDOR_LIBRARY_FILENAMES", str(NVIDIA_EGL_ICD))
        return True
    return False
