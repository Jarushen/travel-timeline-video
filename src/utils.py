"""Utility functions."""

from __future__ import annotations

import math
import urllib.request
import zipfile
from pathlib import Path
from typing import Tuple

import numpy as np


def ease_in_out(t: float) -> float:
    """Smooth easing function."""
    return 3 * t * t - 2 * t * t * t


def clamp(v: float, lo: float, hi: float) -> float:
    """Clamp value between min and max."""
    return max(lo, min(hi, v))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points using Haversine formula."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def slerp_gc(
    lat1: float, lon1: float, lat2: float, lon2: float, n: int
) -> Tuple[np.ndarray, np.ndarray]:
    """Spherical linear interpolation along great circle."""
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    def to_xyz(lat: float, lon: float) -> np.ndarray:
        return np.array(
            [
                math.cos(lat) * math.cos(lon),
                math.cos(lat) * math.sin(lon),
                math.sin(lat),
            ],
            dtype=float,
        )

    p0 = to_xyz(lat1, lon1)
    p1 = to_xyz(lat2, lon2)
    dot = float(np.clip(np.dot(p0, p1), -1.0, 1.0))
    omega = math.acos(dot)

    if omega < 1e-10:
        lats = np.linspace(lat1, lat2, n)
        lons = np.linspace(lon1, lon2, n)
        return np.degrees(lats), np.degrees(lons)

    sin_omega = math.sin(omega)
    ts = np.linspace(0, 1, n)

    pts = []
    for t in ts:
        a = math.sin((1 - t) * omega) / sin_omega
        b = math.sin(t * omega) / sin_omega
        v = a * p0 + b * p1
        v = v / np.linalg.norm(v)
        pts.append(v)
    pts = np.stack(pts, axis=0)

    lats = np.degrees(np.arcsin(pts[:, 2]))
    lons = np.degrees(np.arctan2(pts[:, 1], pts[:, 0]))
    return lats, lons


def ensure_zip(url: str, zip_path: Path, extract_dir: Path, must_exist: Path):
    """Download and extract zip file if needed."""
    extract_dir.mkdir(parents=True, exist_ok=True)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    
    if must_exist.exists():
        return
    
    print(f"Downloading {url} …")
    urllib.request.urlretrieve(url, zip_path)
    print("Unzipping…")
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(extract_dir)
    
    if not must_exist.exists():
        raise RuntimeError(
            f"Downloaded/unzipped but missing expected file: {must_exist}"
        )


def make_vignette(n: int, strength: float, power: float) -> np.ndarray:
    """Create vignette overlay."""
    y, x = np.ogrid[-1:1:n*1j, -1:1:n*1j]
    r = np.sqrt(x*x + y*y)
    r = np.clip(r, 0, 1)
    alpha = (r ** power) * strength
    img = np.zeros((n, n, 4), dtype=float)
    img[..., 3] = alpha
    return img
