"""Checks that the brightness of a value does not depend on the other pixels of its frame."""
import numpy as np
import pytest

from src.DenseMatrix3D import DenseMatrix3D
from src.pipeline import make_frame


def test_a_bright_point_does_not_change_the_rest_of_the_frame():
    image = np.full((50, 50), 100, np.int16)
    with_bright_point = image.copy()
    with_bright_point[0, 0] = 279
    first, second = make_frame(image, (0, 153)), make_frame(with_bright_point, (0, 153))
    assert first[25, 25] == second[25, 25] == 167        # 100 / 153 * 255
    assert second[0, 0] == 255                           # brighter than white is white


@pytest.mark.parametrize("dtype", [np.uint8, np.int16, np.uint16, np.float32])
def test_range_becomes_black_to_white(dtype):
    frame = make_frame(np.array([[10, 60, 110, 120]], dtype), (10, 110))
    assert frame.dtype == np.uint8
    assert frame[0, 0] == 0 and abs(int(frame[0, 1]) - 128) <= 1 and frame[0, 2] == frame[0, 3] == 255


def test_negative_values():
    """CT scans have negative values, and values below black are black."""
    frame = make_frame(np.array([[-1500, -1000, 0, 1000]], np.int16), (-1000, 1000))
    assert frame[0, 0] == frame[0, 1] == 0 and abs(int(frame[0, 2]) - 128) <= 1 and frame[0, 3] == 255


def test_black_with_a_fraction():
    frame = make_frame(np.array([[-0.5, 0, 0.5]], np.float32), (-0.5, 0.5))
    assert frame[0, 0] == 0 and abs(int(frame[0, 1]) - 128) <= 1 and frame[0, 2] == 255


def test_range_ignores_a_few_bright_points():
    data = np.random.default_rng(1).integers(0, 101, (90, 90, 90)).astype(np.int16)
    data[0, 0, 0] = 5000
    assert DenseMatrix3D(data).brightness_range == (0, 100)


def test_volume_with_one_value():
    black, white = DenseMatrix3D(np.zeros((5, 5, 5), np.uint8)).brightness_range
    assert white > black
