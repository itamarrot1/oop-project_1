"""The backend of the UI: python -m src.server, and open http://localhost:8130

The browser only sends files and planes, and shows what it gets back.
Everything is computed here, by the same classes that Ex0.py uses.
"""
import base64
import json
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import cv2
import numpy as np

from src.CSVPointLoader import CSVPointLoader
from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import InvalidPlane, Plane
from src.Projection import square_around_frame
from src.VolumeLoader import VolumeLoader
from src.build_volumes import prepare
from src.compare import MOST_PLANES, compare
from src.pipeline import create_video, make_error_frame, make_frame
from src.projector import create_projector

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ALGORITHM = "Shape, brightness and errors fixed"
MAX_UPLOAD = 2 ** 30

# The files of each object. "custom" is added when the user opens a file.
FILES = {
    "head": {"nrrd": DATA / "nrrd" / "MRHead_1.nrrd", "csv": DATA / "csvFiles" / "head.csv", "csv_name": "head.csv"},
    "croissant": {"nrrd": DATA / "nrrd" / "croissant.nrrd", "csv": DATA / "csvFiles" / "croissant.csv", "csv_name": "croissant.csv"},
    "cake": {"nrrd": DATA / "nrrd" / "biscuit_cake.nrrd", "csv": DATA / "csvFiles" / "biscuit_cake.csv", "csv_name": "biscuit_cake.csv"},
}
volumes = {}                                    # name: DenseMatrix3D, loaded once
projectors = {}                                 # (name, device): what computes the slices of this volume
video = {"state": "none"}                       # none, running, done or failed
comparison = {"state": "none"}                  # the same states
lock = threading.Lock()
projector_lock = threading.Lock()
work_folder = tempfile.TemporaryDirectory(prefix="mpr_ui_", ignore_cleanup_errors=True)
WORK = Path(work_folder.name)


def check_name(name):
    if name not in FILES:
        raise ValueError(f"Unknown volume: {name}")


def load_volume(name):
    check_name(name)
    with lock:
        if name not in volumes:
            volumes[name] = DenseMatrix3D(VolumeLoader(str(FILES[name]["nrrd"])).load())
        return volumes[name]


def get_projector(name, device):
    """What computes the slices of this volume. With "auto" it is the GPU if it works, and otherwise the CPU."""
    volume = load_volume(name)
    with projector_lock:
        projector = projectors.get((name, device))
        if projector is None or projector.volume_on_cpu is not volume:
            projector = projectors[name, device] = create_projector(volume, device)
        return projector


def to_text(frame):
    """A frame as a PNG image that the browser can show."""
    return base64.b64encode(cv2.imencode(".png", frame)[1]).decode("ascii")


def compute_slice(name, points, device="auto"):
    """Runs the projection, and makes the frame in the same way as Ex0.py."""
    volume = load_volume(name)
    plane = Plane(points)
    projector = get_projector(name, device)

    start = time.perf_counter()
    image = projector.project(plane)
    milliseconds = (time.perf_counter() - start) * 1000

    origin, right, down = square_around_frame(plane)       # where the image lies in the volume
    return {
        "image": to_text(make_frame(image, volume.brightness_range)),
        "milliseconds": round(milliseconds, 2),
        "algorithm": ALGORITHM,
        "device": projector.name,
        "origin": origin.tolist(),
        "right": right.tolist(),
        "down": down.tolist(),
    }


def read_slice_request(body):
    request = json.loads(body)
    check_name(request["volume"])
    return request["volume"], request["points"], request.get("device", "auto")


def open_nrrd(path):
    """Opens a file of the user as the object "custom", and returns it for the 3D view."""
    with open(path, "rb") as file:
        header = file.read(2 ** 16).split(b"\n\n")[0].lower()
    if b"data file:" in header or b"datafile:" in header:
        raise ValueError("The NRRD header points to another file. Save the volume as one .nrrd file")
    loader = VolumeLoader(str(path))
    data = loader.load()
    if data.ndim != 3 or min(data.shape) < 2:
        raise ValueError(f"The file must have 3 dimensions, but its size is {data.shape}")
    view = prepare(data, loader.get_header())
    with lock:
        FILES["custom"] = {"nrrd": path, "csv": None, "csv_name": ""}
        volumes["custom"] = DenseMatrix3D(data)
    return view


def read_planes(name):
    check_name(name)
    if FILES[name]["csv"] is None:
        return {"name": "", "planes": []}
    planes = CSVPointLoader(str(FILES[name]["csv"])).load_planes()
    return {"name": FILES[name]["csv_name"], "planes": [describe_plane(plane) for plane in planes]}


def describe_plane(plane):
    """The points of a plane, or its error frame if it is not valid."""
    if isinstance(plane, InvalidPlane):
        return {"line": plane.line, "error": plane.error, "image": to_text(make_error_frame(plane))}
    return {"points": plane.get_points_as_numpy().tolist()}


def open_csv(name, path, file_name):
    """Uses a CSV file of the user for one object; a file without any row changes nothing."""
    check_name(name)
    if not CSVPointLoader(str(path)).load_planes():
        raise ValueError("There are no planes in the file")
    FILES[name].update(csv=path, csv_name=file_name)
    return read_planes(name)


def check_nothing_runs():
    """Two jobs at the same time would slow each other, and the measurements would be wrong."""
    if "running" in (video["state"], comparison["state"]):
        raise ValueError("Another video or comparison is running now")


def start_comparison(name, size=256):
    """Measures the CPU and the GPU in the background, with the current files of the object."""
    check_name(name)
    if size not in MOST_PLANES:
        raise ValueError(f"The size must be one of {', '.join(map(str, MOST_PLANES))}")
    files = dict(FILES[name])
    if files["csv"] is None:
        raise ValueError("Choose a CSV file first")
    with lock:
        check_nothing_runs()
        comparison.clear()
        comparison.update(state="running", volume=name, size=size, csv=files["csv_name"], done=0, total=1, device="cpu")

    def run():
        try:
            result = compare(files["nrrd"], files["csv"], size, WORK,
                             lambda done, total, device: comparison.update(done=done, total=total, device=device))
            comparison.update(result, state="done")
        except Exception as error:
            comparison.update(state="failed", error=str(error))

    threading.Thread(target=run, daemon=True).start()
    return dict(comparison)


def start_video(name, device="auto"):
    """Creates the video in the background, so that the browser can show the progress."""
    volume = load_volume(name)
    if FILES[name]["csv"] is None:
        raise ValueError("Choose a CSV file first")
    planes = CSVPointLoader(str(FILES[name]["csv"])).load_planes()
    projector = get_projector(name, device)
    with lock:
        check_nothing_runs()
        video.clear()
        video.update(state="running", volume=name, done=0, total=len(planes))

    def run():
        try:
            result = create_video(volume, planes, WORK / "video.mp4", lambda done: video.update(done=done), projector=projector)
            video.update(result, state="done")
        except Exception as error:
            video.update(state="failed", error=str(error))

    threading.Thread(target=run, daemon=True).start()
    return dict(video)


class Handler(SimpleHTTPRequestHandler):
    """Serves the files of ui/ and these addresses:

    POST /api/slice           {"volume": name, "points": [[x, y, z], ...], "device": "auto"} -> the image of one plane
    POST /api/nrrd            the bytes of an NRRD file -> the volume for the 3D view
    POST /api/csv/<volume>    the bytes of a CSV file -> its planes
    GET  /api/planes/<volume> the planes of the current CSV file
    POST /api/video/<volume>  "auto", "cpu" or "gpu" -> starts to create the video
    GET  /api/video           the progress, and the measurements at the end
    GET  /api/video.mp4       the video itself
    POST /api/compare/<volume> the size of the image, for example 256 -> starts to measure the CPU and the GPU
    GET  /api/compare         the progress, and the times of all the frames at the end
    GET  /api/compare.jpg     all the frames in one image
    """

    def do_GET(self):
        if not self.path.startswith("/api/"):
            return super().do_GET()
        action, _, name = self.path[5:].partition("?")[0].partition("/")
        if action == "planes":
            return self.answer(read_planes, name)
        if action == "video":
            return self.answer(dict, video)
        if action == "video.mp4" and video["state"] == "done":
            return self.send_video()
        if action == "compare":
            return self.answer(dict, comparison)
        if action == "compare.jpg" and comparison["state"] == "done":
            return self.send_content("image/jpeg", (WORK / "compare.jpg").read_bytes())
        self.send_json(404, {"error": "Unknown address"})

    def do_POST(self):
        action, _, name = self.path.removeprefix("/api/").partition("/")
        origin = self.headers.get("Origin")
        if origin and origin.split("//")[-1] != self.headers.get("Host"):
            return self.send_json(403, {"error": "Only the UI may send requests"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_UPLOAD:
            return self.send_json(413, {"error": "The file is larger than 1 GB"})
        if action == "slice":
            body = self.rfile.read(length)
            return self.answer(lambda: compute_slice(*read_slice_request(body)))
        if action == "nrrd":
            return self.answer(open_nrrd, self.save_upload(length, ".nrrd"))
        if action == "csv":
            return self.answer(open_csv, name, self.save_upload(length, ".csv"),
                               unquote(self.headers.get("X-File-Name", "")))
        if action == "video":
            return self.answer(start_video, name, self.rfile.read(length).decode() or "auto")
        if action == "compare":
            size = self.rfile.read(length).decode() or "256"
            return self.answer(lambda: start_comparison(name, int(size)))
        self.send_json(404, {"error": "Unknown address"})

    def save_upload(self, length, suffix):
        with tempfile.NamedTemporaryFile(dir=WORK, suffix=suffix, delete=False) as file:
            while length > 0 and (part := self.rfile.read(min(length, 2 ** 20))):
                file.write(part)
                length -= len(part)
        return Path(file.name)

    def answer(self, function, *args):
        """Sends the result of the function as JSON, or its error as a message for the user."""
        try:
            self.send_json(200, function(*args))
        except Exception as error:
            self.send_json(400, {"error": str(error) or type(error).__name__})

    def send_video(self):
        content = (WORK / "video.mp4").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Disposition", f'attachment; filename="{video["volume"]}.mp4"')
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, content):
        self.send_content("application/json", json.dumps(content).encode("utf-8"), status)

    def send_content(self, kind, body, status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_request(self, *args):
        pass                # one line for every slice would flood the terminal


def make_server(port):
    return ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT / "ui")))


if __name__ == "__main__":
    server = make_server(int(sys.argv[1]) if len(sys.argv) > 1 else 8130)
    print(f"Open http://localhost:{server.server_port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
