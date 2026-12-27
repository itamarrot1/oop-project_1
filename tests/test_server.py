"""Checks that the UI gets exactly the image that the Python projection computes."""
import base64
import json
import threading
import urllib.error
import urllib.request

import cv2
import numpy as np
import pytest

from server import load_volume, make_server
from src.CSVPointLoader import CSVPointLoader
from src.Projection import project_plane_to_2d


@pytest.fixture(scope="module")
def address():
    server = make_server(0)         # 0: any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def post(address, content):
    request = urllib.request.Request(address + "/api/slice", json.dumps(content).encode())
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


@pytest.mark.parametrize("row", [65, 150, 250], ids=["straight", "oblique", "triangle"])
def test_image_is_the_image_of_the_projection(address, row):
    plane = CSVPointLoader("data/csvFiles/head.csv").load_planes()[row]
    answer = post(address, {"volume": "head", "points": plane.get_points_as_numpy().tolist()})
    png = np.frombuffer(base64.b64decode(answer["image"]), np.uint8)
    image = project_plane_to_2d(plane, load_volume("head"))
    expected = cv2.normalize(image, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    assert np.array_equal(cv2.imdecode(png, cv2.IMREAD_GRAYSCALE), expected)


@pytest.mark.parametrize("content", [
    {"volume": "../secret", "points": [[0, 0, 0], [0, 9, 0], [9, 0, 0]]},
    {"volume": "head", "points": [[0, 0, 0], [0, 9, 0]]},
    {"volume": "head", "points": [[0, 0, 0], [0, 9, 0], [9, 0, "a"]]},
    {"volume": "head"},
], ids=["volume", "two points", "not a number", "no points"])
def test_bad_request_gets_an_error(address, content):
    with pytest.raises(urllib.error.HTTPError) as error:
        post(address, content)
    assert error.value.code == 400


def test_page_is_served_and_other_files_are_not(address):
    assert b"app.js" in urllib.request.urlopen(address + "/", timeout=5).read()
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(address + "/../server.py", timeout=5)
