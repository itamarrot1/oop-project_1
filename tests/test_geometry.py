"""Checks that the projected image shows the true shape of the slice.

The volumes here are built by us, so we know in advance what each image must show.
The order of the points is the order in the CSV: a, b, c or a1, b, a2, c.
"""
import numpy as np
import pytest

from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import Plane
from src.Projection import project_plane_to_2d

SIZE = 100

# Three frames on the slice z = 50. The top of each frame is at y = 5 and the base at y = 95.
SQUARE = [(5, 5, 50), (5, 95, 50), (95, 5, 50), (95, 95, 50)]
TRAPEZOID = [(30, 5, 50), (5, 95, 50), (70, 5, 50), (95, 95, 50)]
TRIANGLE = [(50, 5, 50), (5, 95, 50), (95, 95, 50)]


def ball(center, radius):
    """A volume with a ball: 200 inside it and 0 outside."""
    x, y, z = np.indices((SIZE, SIZE, SIZE))
    inside = (x - center[0]) ** 2 + (y - center[1]) ** 2 + (z - center[2]) ** 2 <= radius ** 2
    return DenseMatrix3D(np.where(inside, 200, 0).astype(np.uint8))


def full():
    """A volume where every voxel is 200."""
    return DenseMatrix3D(np.full((SIZE, SIZE, SIZE), 200, np.uint8))


def roundness(image):
    """1.0 for a circle, and less when the shape is stretched in any direction."""
    rows, columns = np.nonzero(image)
    spread = np.linalg.eigvalsh(np.cov(rows, columns))
    return np.sqrt(spread[0] / spread[1])


@pytest.mark.parametrize("points", [SQUARE, TRAPEZOID, TRIANGLE], ids=["square", "trapezoid", "triangle"])
def test_slice_of_a_ball_is_a_circle(points):
    image = project_plane_to_2d(Plane(points), ball((50, 50, 50), 15))
    assert roundness(image) == pytest.approx(1, abs=0.03)


def test_top_right_of_the_frame_is_top_right_in_the_image():
    """The ball is next to a2, the top right corner of the frame."""
    image = project_plane_to_2d(Plane(SQUARE), ball((80, 20, 50), 8))
    rows, columns = np.nonzero(image)
    height, width = image.shape
    assert rows.mean() < height / 2, "the ball should be in the top half"
    assert columns.mean() > width / 2, "the ball should be in the right half"


@pytest.mark.parametrize("points, expected", [(SQUARE, 1), (TRAPEZOID, 65 / 90), (TRIANGLE, 1 / 2)],
                         ids=["square", "trapezoid", "triangle"])
def test_only_the_inside_of_the_frame_is_drawn(points, expected):
    """In a full volume, the bright part of the image is the area of the frame."""
    image = project_plane_to_2d(Plane(points), full())
    assert np.mean(image > 0) == pytest.approx(expected, abs=0.03)
