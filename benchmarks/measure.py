"""Measures one version of the project, always in the same way, for docs/progress.md.

python benchmarks/measure.py v4      (from the project root, a few minutes)

Measures the CPU, and also the GPU if this Python has CuPy and there is a suitable GPU.
Saves docs/<version>/measurements.json and one video of each object.
Close other programs before measuring, and connect the computer to power.

The CPU and the GPU take turns, and each turn is a separate program, as when Ex0.py is used.
Inside one program, the GPU slows down to save power while the CPU works, and its numbers would be wrong.
"""
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.CSVPointLoader import CSVPointLoader
from src.DenseMatrix3D import DenseMatrix3D
from src.VolumeLoader import VolumeLoader
from src.pipeline import create_video
from src.projector import create_projector

OBJECTS = {"head": "MRHead_1", "croissant": "croissant", "cake": "biscuit_cake"}
RUNS = 5                                  # runs of the whole CSV file, at 256 x 256
SCALING_RUNS, SCALING_PLANES = 3, 30      # shorter runs, to compare image sizes
SIZES = (256, 512, 1024)


def one_turn(name, device, folder, with_sizes):
    """One turn of one device: the whole CSV file once, and the image sizes once. Runs in its own program."""
    file = OBJECTS[name]
    volume = DenseMatrix3D(VolumeLoader(str(ROOT / f"data/nrrd/{file}.nrrd")).load())
    csv = "head" if name == "head" else file
    planes = CSVPointLoader(str(ROOT / f"data/csvFiles/{csv}.csv")).load_planes()
    start = time.perf_counter()
    projector = create_projector(volume, device)
    setup = time.perf_counter() - start

    def run(some_planes, size, output):
        return create_video(volume, some_planes, Path(folder) / f"{device}_{output}.mp4", resolution=size, projector=projector)

    run(planes, 256, "full")                                                       # a warm-up
    turn = {"volume": list(volume.shape), "setup": setup, "full": run(planes, 256, "full"), "sizes": []}
    if with_sizes:
        some = [planes[i] for i in np.linspace(0, len(planes) - 1, SCALING_PLANES).astype(int)]
        turn["sizes"] = [run(some, size, size) for size in SIZES]
    return turn


def take_turn(name, device, folder, with_sizes):
    """Runs one_turn in a new program."""
    output = Path(folder) / "turn.json"
    output.unlink(missing_ok=True)
    subprocess.run([sys.executable, __file__, "--turn", name, device, str(folder), str(int(with_sizes)), str(output)], check=True)
    return json.loads(output.read_text())


def summary(results, resolution):
    """The median of several runs, and the slowest and fastest one."""
    fps = [r["fps"] for r in results]
    middle = min(results, key=lambda r: abs(r["fps"] - statistics.median(fps)))
    per_frame = {part: round(middle[part] / middle["frames"] * 1000, 2)
                 for part in ("projection", "normalization", "writing")}
    return {"resolution": resolution, "frames": middle["frames"], "blank": middle["blank"], "runs": len(results),
            "fps": round(statistics.median(fps), 1), "fps_min": round(min(fps), 1), "fps_max": round(max(fps), 1),
            "ms_per_frame": per_frame}


def find_devices():
    """The CPU, and the GPU if it works."""
    try:
        name = create_projector(DenseMatrix3D(np.zeros((2, 2, 2), np.uint8)), "gpu").name
        return {"cpu": platform.processor(), "gpu": name}
    except RuntimeError as error:
        print(f"Only the CPU is measured. {error}")
        return {"cpu": platform.processor()}


def main(version):
    folder = ROOT / "docs" / version
    (folder / "videos").mkdir(parents=True, exist_ok=True)
    devices = find_devices()
    report = {"version": version, "devices": devices, "system": platform.platform(),
              "python": platform.python_version(), "numpy": np.__version__, "opencv": cv2.__version__, "objects": {}}
    for name in OBJECTS:
        with tempfile.TemporaryDirectory() as scratch:
            turns = {device: [] for device in devices}
            for number in range(RUNS):
                for device in devices:
                    turns[device].append(take_turn(name, device, scratch, number < SCALING_RUNS))
            result = report["objects"][name] = {"volume": turns["cpu"][0]["volume"]}
            for device, items in turns.items():
                result[device] = {
                    "setup_seconds": round(statistics.median(turn["setup"] for turn in items), 2),
                    "full": summary([turn["full"] for turn in items], 256),
                    "scaling": [summary([turn["sizes"][i] for turn in items[:SCALING_RUNS]], size) for i, size in enumerate(SIZES)],
                }
            files = {device: [(Path(scratch) / f"{device}_{part}.mp4").read_bytes() for part in ("full", *SIZES)] for device in devices}
            result["same_videos"] = all(videos == files["cpu"] for videos in files.values())
            (folder / "videos" / f"{name}.mp4").write_bytes(files["cpu"][0])
        print(name, json.dumps(result), flush=True)
    (folder / "measurements.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1] == "--turn":
        name, device, folder, with_sizes, output = sys.argv[2:]
        Path(output).write_text(json.dumps(one_turn(name, device, folder, with_sizes == "1")))
    else:
        main(sys.argv[1])
