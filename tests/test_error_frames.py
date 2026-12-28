"""Checks which planes are valid, and that a bad plane becomes an error frame without stopping the video."""
import cv2
import numpy as np
import pytest

from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import InvalidPlane, Plane
from src.pipeline import create_video, make_error_frame

NAN, INF = float("nan"), float("inf")


@pytest.mark.parametrize("points", [
    [(50, 5, 50), (5, 95, 50), (95, 95, 50)],
    [(5, 5, 50), (5, 95, 50), (95, 5, 50), (95, 95, 50)],
    [(30, 5, 50), (5, 95, 50), (70, 5, 50), (95, 95, 50)],
    [(50, 5, 50), (5, 95, 50), (95.0005, 95, 50)],
    [(0, 0, 0), (0, 9, 0), (9, 0, 0)],
], ids=["triangle", "square", "trapezoid", "smaller than the tolerance", "right angle"])
def test_valid_planes(points):
    assert Plane(points).point_count == len(points)


@pytest.mark.parametrize("points, message", [
    ([(0, 0, 0), (0, 9, 0)], "3 or 4 points"),
    ([(0, 0, 0), (0, NAN, 0), (9, 9, 0)], "finite"),
    ([(0, 0, 0), (0, INF, 0), (9, 9, 0)], "finite"),
    ([(5, 0, 0), (0, 9, 0), (0, 9, 0)], "same point"),
    ([(5, 5, 5), (0, 0, 0), (10, 10, 10)], "one line"),
    ([(50, 5, 50), (5, 95, 50), (95.01, 95, 50)], "not equal"),
    ([(2, 0, 3), (0, 9, 0), (8, 0, -3), (10, 9, 0)], "one plane"),
    ([(2, 0, 0), (0, 9, 0), (8, 0, 0), (10, 10, 0)], "not equal"),
    ([(8, 0, 0), (0, 9, 0), (2, 0, 0), (10, 9, 0)], "cross"),
    ([(0, 0, 0), (2, 9, 0), (10, 0, 0), (8, 9, 0)], "longer"),
    ([(0, 0, 0), (5, 9, 0), (10, 0, 0), (15, 9, 0)], "leans"),
], ids=["2 points", "nan", "inf", "same point", "one line", "sides", "not flat", "trapezoid sides",
        "crossed", "long top", "parallelogram"])
def test_planes_that_are_not_valid(points, message):
    with pytest.raises(ValueError, match=message):
        Plane(points)


def test_a_bad_plane_does_not_stop_the_video(tmp_path):
    volume = DenseMatrix3D(np.indices((100, 100, 100)).sum(axis=0).astype(np.uint8))
    good = Plane([(5, 5, 50), (5, 95, 50), (95, 5, 50), (95, 95, 50)])
    outside = Plane([(5, 5, 500), (5, 95, 500), (95, 5, 500), (95, 95, 500)])
    planes = [good, InvalidPlane(3, "The points are on one line."), outside, good]
    result = create_video(volume, planes, tmp_path / "video.mp4")
    assert (result["frames"], result["errors"], result["blank"]) == (4, 1, 1)

    capture = cv2.VideoCapture(str(tmp_path / "video.mp4"))
    frames = [capture.read()[1] for _ in range(4)]
    capture.release()
    assert 0 < np.mean(frames[1] > 128) < 0.1            # a little white text on black
    assert cv2.absdiff(frames[0], frames[3]).mean() < 2  # the video is compressed, so not exactly equal


@pytest.mark.parametrize("resolution", [256, 512, 1024])
def test_the_whole_message_is_inside_the_frame(resolution):
    longest = "The two sides are not equal: 1234.567 and 1234.567. " * 2
    frame = make_error_frame(InvalidPlane(1000, longest), resolution)
    assert frame.shape == (resolution, resolution)
    border = resolution // 64
    assert not frame[:, -border:].any() and not frame[-border:].any()
