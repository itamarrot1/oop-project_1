"""The backend of the UI: python server.py, and open http://localhost:8130

The browser only sends the points of a plane and shows the image it gets back.
The image is computed here, by the same classes that Ex0.py uses.
"""
import base64
import json
import sys
import time
from functools import lru_cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import Plane
from src.Projection import project_plane_to_2d
from src.VolumeLoader import VolumeLoader

ROOT = Path(__file__).resolve().parent
VOLUMES = {
    "head": "MRHead_1.nrrd",
    "croissant": "croissant.nrrd",
    "cake": "biscuit_cake.nrrd",
}
ALGORITHM = "הגרסה שהגשתי"


@lru_cache(maxsize=None)
def load_volume(name):
    return DenseMatrix3D(VolumeLoader(str(ROOT / "data" / "nrrd" / VOLUMES[name])).load())


def image_position(points):
    """Where the image of project_plane_to_2d lies in the volume.

    Its top left pixel is the first point, the second point is at its top right
    and the third point is at its bottom left.
    """
    first, second, third = points[:3]
    return {"origin": first, "right": second - first, "down": third - first}


def compute_slice(name, points):
    """Runs the projection, and normalizes the image in the same way as Ex0.py."""
    volume = load_volume(name)
    plane = Plane(points)

    start = time.perf_counter()
    image = project_plane_to_2d(plane, volume)
    milliseconds = (time.perf_counter() - start) * 1000

    frame = cv2.normalize(image, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    png = cv2.imencode(".png", frame)[1]
    position = image_position(plane.get_points_as_numpy())
    return {
        "image": base64.b64encode(png).decode("ascii"),
        "milliseconds": round(milliseconds, 2),
        "algorithm": ALGORITHM,
        **{key: vector.tolist() for key, vector in position.items()},
    }


class Handler(SimpleHTTPRequestHandler):
    """Serves the files of ui/, and POST /api/slice with {"volume": name, "points": [[x, y, z], ...]}."""

    def do_POST(self):
        if self.path != "/api/slice":
            return self.send_json(404, {"error": "Unknown address"})
        try:
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            points = np.asarray(request["points"], dtype=np.float32)
            if request["volume"] not in VOLUMES:
                raise ValueError(f"Unknown volume: {request['volume']}")
            if points.shape not in ((3, 3), (4, 3)) or not np.isfinite(points).all():
                raise ValueError("A plane is 3 or 4 points of 3 numbers")
        except (KeyError, TypeError, ValueError) as error:
            return self.send_json(400, {"error": str(error)})
        self.send_json(200, compute_slice(request["volume"], points))

    def send_json(self, status, content):
        body = json.dumps(content).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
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
