"""Prepares the NRRD volumes for the 3D view of the browser UI (run from the project root: python -m src.build_volumes).

Each volume is scaled to equal voxel spacing and 8 bits, the noise in the air
around the object is set to 0, and the result is saved as a gzip inside a .js
file. The image of the slice does not use these files: server.py computes it
from the original NRRD files.
"""
import base64
import gzip
import json

import cv2
import nrrd
import numpy as np

# name: (file, spacing in the UI in units of the file's smallest spacing, tissue threshold)
VOLUMES = {
    "head": ("data/nrrd/MRHead_1.nrrd", 1.3, 0.10),
    "croissant": ("data/nrrd/croissant.nrrd", 2.0, 0.25),
    "cake": ("data/nrrd/biscuit_cake.nrrd", 1.3, 0.20),
}


def resample(v, axis, step):
    """Linear interpolation along one axis; a step of 2 averages pairs."""
    n = v.shape[axis]
    pos = np.arange(0, n - 1e-6 - (step - 1), step) + (step - 1) / 2
    pos = np.clip(pos, 0, n - 1)
    lo = np.floor(pos).astype(int)
    hi = np.minimum(lo + 1, n - 1)
    w = (pos - lo).astype(np.float32).reshape([-1 if a == axis else 1 for a in range(3)])
    return np.take(v, lo, axis) * (1 - w) + np.take(v, hi, axis) * w


def box(v, r):
    """Mean over a cube with radius r."""
    k = (2 * r + 1, 2 * r + 1)
    v = np.stack([cv2.blur(s, k) for s in v])
    return np.stack([cv2.blur(s, k) for s in v.transpose(2, 0, 1)]).transpose(1, 2, 0)


def grow(m):
    """Extends a mask by one voxel in the 6 directions."""
    o = m.copy()
    for a in range(3):
        f, b = [slice(None)] * 3, [slice(None)] * 3
        f[a], b[a] = slice(1, None), slice(None, -1)
        f, b = tuple(f), tuple(b)
        o[f] |= m[b]
        o[b] |= m[f]
    return o


def outside_air(v, threshold):
    """The air that is connected to the border of the volume (not cavities inside)."""
    tissue = box(v, 1) > threshold
    for _ in range(2):          # closes thin gaps, so the air does not leak in
        tissue = grow(tissue)
    free = ~tissue
    air = np.zeros_like(free)
    for a in range(3):
        for end in (0, -1):
            i = [slice(None)] * 3
            i[a] = end
            air[tuple(i)] = free[tuple(i)]
    count = -1
    while air.sum() != count:
        count = air.sum()
        for _ in range(8):
            air = grow(air) & free
    for _ in range(2):
        air = grow(air)
    return air


def voxel_steps(header):
    """The size of a voxel on each axis, relative to the smallest one."""
    steps = header.get("spacings")
    if "space directions" in header:
        steps = np.linalg.norm(np.asarray(header["space directions"], dtype=float), axis=1)
    if steps is None or len(steps) != 3 or not np.all(np.asarray(steps) > 0):     # also False for NaN
        return np.ones(3)
    return np.asarray(steps, dtype=float) / np.min(steps)


def prepare(data, header, spacing=None, threshold=None):
    """Returns the volume as the 3D view needs it: its size, the scale of each axis and gzipped base64 bytes."""
    steps = voxel_steps(header)
    if spacing is None:                           # at most about 200 voxels on the longest side
        spacing = max(1.0, float((np.array(data.shape) * steps).max()) / 200)
    ratio = spacing / steps                       # file voxels per UI voxel, on each axis
    v = data.astype(np.float32)
    for axis in range(3):
        if abs(ratio[axis] - 1) > 1e-3:
            v = resample(v, axis, float(ratio[axis]))
    low, high = np.percentile(v, (1, 99.7))
    v = np.clip((v - low) / max(high - low, 1e-6), 0, 1)
    if threshold is None:                         # Otsu's method separates the object from the air
        sample = (v[::2, ::2, ::2] * 255).astype(np.uint8).reshape(-1, 1)
        threshold = cv2.threshold(sample, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0] / 255 / 2
    air = outside_air(v, threshold)
    out = np.where(air, 0, np.maximum(v * 255, 14)).astype(np.uint8)
    raw = gzip.compress(out.tobytes(order="F"), 6, mtime=0)
    return {"size": list(out.shape), "ratio": [round(float(r), 4) for r in ratio],
            "base64": base64.b64encode(raw).decode("ascii")}


if __name__ == "__main__":
    for name, (path, spacing, threshold) in VOLUMES.items():
        view = prepare(*nrrd.read(path), spacing, threshold)
        text = view.pop("base64")
        with open(f"ui/volumes/{name}.js", "w", encoding="ascii") as f:
            f.write(f'registerVolume("{name}",{json.dumps(view)},"{text}");\n')
        print(name, view["size"], f"{len(text) / 2**20:.1f} MB")
