"""Measures one version of the project, always in the same way, for docs/progress.md.

python benchmarks/measure.py v1      (from the project root, about a minute)

Saves docs/<version>/measurements.json and one video of each object.
Close other programs before measuring, and connect the computer to power.
"""
import json
import platform
import statistics
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.CSVPointLoader import CSVPointLoader
from src.DenseMatrix3D import DenseMatrix3D
from src.VolumeLoader import VolumeLoader
from src.pipeline import create_video

OBJECTS = {"head": "MRHead_1", "croissant": "croissant", "cake": "biscuit_cake"}
RUNS = 5                                  # runs of the whole CSV file, at 256 x 256
SCALING_RUNS, SCALING_PLANES = 3, 30      # shorter runs, to compare image sizes
SIZES = (256, 512, 1024)


def measure(volume, planes, output, resolution, runs):
    """The median of several runs, and the slowest and fastest one."""
    results = [create_video(volume, planes, output, resolution=resolution) for _ in range(runs)]
    fps = [r["fps"] for r in results]
    middle = min(results, key=lambda r: abs(r["fps"] - statistics.median(fps)))
    per_frame = {part: round(middle[part] / middle["frames"] * 1000, 2)
                 for part in ("projection", "normalization", "writing")}
    return {"resolution": resolution, "frames": middle["frames"], "blank": middle["blank"], "runs": runs,
            "fps": round(statistics.median(fps), 1), "fps_min": round(min(fps), 1), "fps_max": round(max(fps), 1),
            "ms_per_frame": per_frame}


def main(version):
    folder = ROOT / "docs" / version
    (folder / "videos").mkdir(parents=True, exist_ok=True)
    report = {"version": version, "processor": platform.processor(), "system": platform.platform(),
              "python": platform.python_version(), "numpy": np.__version__, "opencv": cv2.__version__, "objects": {}}
    with tempfile.TemporaryDirectory() as temporary:
        scratch = Path(temporary) / "scratch.mp4"
        for name, file in OBJECTS.items():
            volume = DenseMatrix3D(VolumeLoader(str(ROOT / f"data/nrrd/{file}.nrrd")).load())
            csv = "head" if name == "head" else file
            planes = CSVPointLoader(str(ROOT / f"data/csvFiles/{csv}.csv")).load_planes()
            create_video(volume, planes, folder / "videos" / f"{name}.mp4")        # also a warm-up
            some = [planes[i] for i in np.linspace(0, len(planes) - 1, SCALING_PLANES).astype(int)]
            report["objects"][name] = {
                "volume": list(volume.shape),
                "full": measure(volume, planes, scratch, 256, RUNS),
                "scaling": [measure(volume, some, scratch, size, SCALING_RUNS) for size in SIZES],
            }
            print(name, json.dumps(report["objects"][name]), flush=True)
    (folder / "measurements.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
