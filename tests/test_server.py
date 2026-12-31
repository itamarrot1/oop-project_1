"""Checks that the UI gets exactly the image that the Python projection computes."""
import base64
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import cv2
import nrrd
import numpy as np
import pytest

from src.CSVPointLoader import CSVPointLoader
from src.Projection import project_plane_to_2d
from src.compare import choose_planes
from src.pipeline import make_frame
from src.projector import create_projector
from src.server import load_volume, make_server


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
    volume = load_volume("head")
    expected = make_frame(project_plane_to_2d(plane, volume), volume.brightness_range)
    assert np.array_equal(cv2.imdecode(png, cv2.IMREAD_GRAYSCALE), expected)


@pytest.mark.parametrize("device", ["auto", "cpu"])
def test_answer_says_where_it_was_computed(address, device):
    volume = load_volume("head")
    points = [[60, 60, 60], [60, 160, 60], [160, 60, 60]]
    answer = post(address, {"volume": "head", "points": points, "device": device})
    assert answer["device"] == create_projector(volume, device).name
    if device == "cpu":
        assert answer["device"] == "CPU"


@pytest.mark.parametrize("content", [
    {"volume": "head", "points": [[0, 0, 0], [0, 9, 0], [9, 0, 0]], "device": "tpu"},
    {"volume": "../secret", "points": [[0, 0, 0], [0, 9, 0], [9, 0, 0]]},
    {"volume": "head", "points": [[0, 0, 0], [0, 9, 0]]},
    {"volume": "head", "points": [[0, 0, 0], [0, 9, 0], [9, 0, "a"]]},
    {"volume": "head"},
], ids=["device", "volume", "two points", "not a number", "no points"])
def test_bad_request_gets_an_error(address, content):
    with pytest.raises(urllib.error.HTTPError) as error:
        post(address, content)
    assert error.value.code == 400


def test_page_is_served_and_other_files_are_not(address):
    assert b"app.js" in urllib.request.urlopen(address + "/", timeout=5).read()
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(address + "/../src/server.py", timeout=5)


def send(address, path, content=b""):
    with urllib.request.urlopen(urllib.request.Request(address + path, content), timeout=60) as response:
        return json.load(response)


def get(address, path):
    with urllib.request.urlopen(address + path, timeout=60) as response:
        return response.read()


def small_nrrd(tmp_path, shape=(20, 30, 40)):
    path = tmp_path / "small.nrrd"
    data = np.zeros(shape, np.uint16)
    data[tuple(slice(5, -5) for _ in shape)] = 900
    nrrd.write(str(path), data)
    return path.read_bytes()


CSV = b"points,x1,y1,z1,x2,y2,z2,x3,y3,z3\n3,10,0,20,0,29,20,20,29,20\n3,10,0,99,0,29,99,20,29,99\n3,10,0,20,0,29,20,20,29,abc\n"


def test_files_of_the_user_become_a_video(address, tmp_path):
    view = send(address, "/api/nrrd", small_nrrd(tmp_path))
    assert view["size"] == [20, 30, 40]
    assert json.loads(get(address, "/api/planes/custom"))["planes"] == []
    assert len(send(address, "/api/csv/custom", CSV)["planes"]) == 3

    send(address, "/api/video/custom")
    result = wait_for_video(address)
    assert (result["state"], result["frames"], result["blank"], result["errors"]) == ("done", 3, 1, 1)
    assert result["fps"] == pytest.approx(result["frames"] / result["seconds"])


def test_a_file_with_only_bad_rows_can_be_opened(address, tmp_path):
    """As in Ex0.py, every row becomes an error frame."""
    send(address, "/api/nrrd", small_nrrd(tmp_path))
    content = open("data/csvFiles/correct_format_planes.csv", "rb").read()
    planes = send(address, "/api/csv/custom", content)["planes"]
    assert len(planes) == 36 and all("error" in plane for plane in planes)
    send(address, "/api/video/custom")
    result = wait_for_video(address)
    assert (result["state"], result["frames"], result["errors"]) == ("done", 36, 36)


def wait_for_video(address, path="/api/video"):
    for _ in range(600):
        result = json.loads(get(address, path))
        if result["state"] != "running":
            return result
        time.sleep(0.1)
    raise TimeoutError("The video was not created")


@pytest.mark.parametrize("size", [256, 512])
def test_comparison_measures_every_frame(address, tmp_path, size):
    send(address, "/api/nrrd", small_nrrd(tmp_path))
    send(address, "/api/csv/custom", CSV)
    send(address, "/api/compare/custom", str(size).encode())
    with pytest.raises(urllib.error.HTTPError):           # two jobs together would spoil the measurement
        send(address, "/api/video/custom")
    result = wait_for_video(address, "/api/compare")
    assert result["state"] == "done", result
    assert result["size"] == size and len(result["cpu"]["all_fps"]) == 3
    for side in filter(None, (result["cpu"], result["gpu"])):
        assert len(side["times"]) == 3 and side["times"] == sorted(side["times"])
        assert side["times"][-1] == pytest.approx(side["seconds"], abs=0.001) and side["times"][0] > 0
    assert result["same_video"] if result["gpu"] else "GPU" in result["problem"]
    sheet = cv2.imdecode(np.frombuffer(get(address, "/api/compare.jpg?1"), np.uint8), cv2.IMREAD_GRAYSCALE)
    assert sheet.shape == (512, 512) and sheet[:256, :256].max() > 200


def test_comparison_of_a_wrong_size(address):
    with pytest.raises(urllib.error.HTTPError) as error:
        send(address, "/api/compare/head", b"100000")
    assert "256, 512, 1024" in json.load(error.value)["error"]


def test_large_images_use_fewer_planes():
    planes = list(range(280))
    assert choose_planes(planes, 256) == planes
    some = choose_planes(planes, 1024)
    assert len(some) == 100 and (some[0], some[-1]) == (0, 279) and some == sorted(set(some))


def read_frames(path):
    capture = cv2.VideoCapture(str(path))
    frames = []
    while (item := capture.read())[0]:
        frames.append(item[1])
    capture.release()
    return np.array(frames)


def test_video_is_the_video_of_ex0(address, tmp_path):
    """The UI and the original command line program must give the same video."""
    lines = open("data/csvFiles/head.csv").read().splitlines()
    csv = tmp_path / "planes.csv"
    csv.write_text("\n".join([lines[0]] + lines[1::14]))
    expected = tmp_path / "ex0.mp4"
    subprocess.run([sys.executable, "Ex0.py", "data/nrrd/MRHead_1.nrrd", str(csv), str(expected)],
                   check=True, capture_output=True, env={**os.environ, "PYTHONUTF8": "1"})

    send(address, "/api/csv/head", csv.read_bytes())
    send(address, "/api/video/head")
    assert wait_for_video(address)["state"] == "done"
    actual = tmp_path / "ui.mp4"
    actual.write_bytes(get(address, "/api/video.mp4"))
    frames = read_frames(expected)
    assert len(frames) == 20
    assert np.array_equal(read_frames(actual), frames)


@pytest.mark.parametrize("path, content, message", [
    ("/api/csv/head", b"header\n", "no planes"),
    ("/api/csv/other", CSV, "Unknown volume"),
    ("/api/nrrd", b"not a volume", "NRRD"),
    ("/api/nrrd", b"NRRD0004\ntype: short\ndata file: c:/secret.raw\n\n", "another file"),
], ids=["empty csv", "volume", "not nrrd", "detached"])
def test_bad_file_gets_a_message(address, path, content, message):
    with pytest.raises(urllib.error.HTTPError) as error:
        send(address, path, content)
    assert message.lower() in json.load(error.value)["error"].lower()
