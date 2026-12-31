"""Measures the CPU and the GPU on the same files, for the comparison screen of the UI.

Each run is a separate program that does the work of Ex0.py. Inside one program the numbers would be wrong:
while the CPU works, the GPU slows down to save power, and is measured before it is fast again.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from src.CSVPointLoader import CSVPointLoader
from src.DenseMatrix3D import DenseMatrix3D
from src.VolumeLoader import VolumeLoader
from src.pipeline import create_video
from src.projector import create_projector

ROOT = Path(__file__).resolve().parent.parent
RUNS = 3                        # of each device. The middle one is shown
MOST_PLANES = {256: None, 512: 300, 1024: 100}     # a large image takes long on the CPU, so fewer planes are enough
SHEET_PIXELS = 24_000_000       # the largest size of the image that holds all the frames


def choose_planes(planes, size):
    """All the planes, or some of them with equal steps from the first one to the last one."""
    most = MOST_PLANES[size]
    if most is None or len(planes) <= most:
        return planes
    return [planes[i] for i in np.linspace(0, len(planes) - 1, most).astype(int)]


def run_once(nrrd, csv, device, size, video):
    """One measured run. times holds the second in which each frame was ready."""
    volume = DenseMatrix3D(VolumeLoader(nrrd).load())
    planes = choose_planes(CSVPointLoader(csv).load_planes(), size)
    start = time.perf_counter()
    projector = create_projector(volume, device)
    setup = time.perf_counter() - start

    times = []
    result = create_video(volume, planes, video, lambda done: times.append(time.perf_counter()),
                          resolution=size, projector=projector)
    start = times[-1] - result["seconds"]           # the clock of the FPS starts after the video file is opened
    times = [moment - start for moment in times]
    return {"device": projector.name, "fps": result["fps"], "seconds": result["seconds"], "setup": setup, "times": times}


def run_program(nrrd, csv, device, size, folder):
    """Does run_once in a new program."""
    output = folder / f"compare_{device}.json"
    output.unlink(missing_ok=True)
    command = [sys.executable, "-m", "src.compare", nrrd, csv, device, size, folder / f"compare_{device}.mp4", output]
    process = subprocess.run([str(part) for part in command], cwd=ROOT, capture_output=True, text=True, errors="replace")
    if process.returncode or not output.exists():
        lines = process.stderr.strip().splitlines()
        raise RuntimeError(lines[-1] if lines else "The measurement stopped")
    return json.loads(output.read_text())


def middle_run(runs):
    chosen = sorted(runs, key=lambda run: run["fps"])[len(runs) // 2]
    return {**chosen, "all_fps": [round(run["fps"]) for run in runs]}


def compare(nrrd, csv, size, folder, on_step=lambda done, total, device: None):
    """Measures both devices in turns. Without a suitable GPU, gpu is None and problem says why."""
    runs, problem = {"cpu": [], "gpu": []}, ""
    for number in range(RUNS):
        for place, device in enumerate(("cpu", "gpu")):
            if device == "gpu" and problem:
                continue
            on_step(2 * number + place, 2 * RUNS, device)
            try:
                runs[device].append(run_program(nrrd, csv, device, size, folder))
            except RuntimeError as error:
                if device == "cpu":
                    raise
                problem = str(error).removeprefix("RuntimeError: ")
    result = {"cpu": middle_run(runs["cpu"]), "gpu": None, "problem": problem}
    if not problem:
        result["gpu"] = middle_run(runs["gpu"])
        videos = [(folder / f"compare_{device}.mp4").read_bytes() for device in ("cpu", "gpu")]
        result["same_video"] = videos[0] == videos[1]
    result["sheet"] = make_sheet(folder / "compare_cpu.mp4", len(result["cpu"]["times"]), folder / "compare.jpg")
    return result


def make_sheet(video, count, output):
    """One image with all the frames next to each other, because a browser cannot jump quickly inside a video."""
    columns = int(np.ceil(np.sqrt(count)))
    size = min(256, int(np.sqrt(SHEET_PIXELS) / columns))
    sheet = np.zeros((int(np.ceil(count / columns)) * size, columns * size), np.uint8)
    capture = cv2.VideoCapture(str(video))
    for number in range(count):
        found, frame = capture.read()
        if not found:
            break
        row, column = divmod(number, columns)
        frame = cv2.resize(frame[..., 0], (size, size), interpolation=cv2.INTER_AREA)
        sheet[row * size:(row + 1) * size, column * size:(column + 1) * size] = frame
    capture.release()
    output.write_bytes(cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())
    return {"columns": columns, "size": size}


if __name__ == "__main__":
    nrrd_path, csv_path, chosen_device, image_size, video_path, output_path = sys.argv[1:]
    Path(output_path).write_text(json.dumps(run_once(nrrd_path, csv_path, chosen_device, int(image_size), video_path)))
