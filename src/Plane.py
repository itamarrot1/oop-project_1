from dataclasses import dataclass
from typing import List, Tuple, Union

import numpy as np

EPS = 0.001


class Plane:
    """
    A frame in the volume: an isosceles triangle a, b, c or an isosceles trapezoid a1, b, a2, c.
    a, a1 and a2 are the top, and b, c are the base. A square and a rectangle are also trapezoids.
    """
    def __init__(self, points: Union[List[Tuple[float, float, float]], np.ndarray]):
        exact = np.asarray(points, dtype=np.float64)
        check_points(exact)
        self.points = exact.astype(np.float32)

    def get_points_as_numpy(self) -> np.ndarray:
        """
        Returns all points of the plane as a continuous NumPy array of shape (N, 3),
        optimized for high-performance vectorized computations.
        """
        return self.points

    @property
    def point_count(self) -> int:
        """Returns the number of points defining this plane."""
        return self.points.shape[0]


@dataclass
class InvalidPlane:
    """A row of the CSV file that is not a valid plane. It becomes an error frame in the video."""
    line: int
    error: str


def check_points(points: np.ndarray) -> None:
    """Raises a ValueError that explains the problem, if the points are not a valid frame."""
    if points.shape not in ((3, 3), (4, 3)):
        raise ValueError("A plane must have 3 or 4 points, with x, y and z for each point.")
    if not np.isfinite(points).all():
        raise ValueError("The coordinates must be finite numbers.")

    a1, b, a2, c = points if len(points) == 4 else points[[0, 1, 0, 2]]
    top, base = a2 - a1, c - b
    top_width, base_width = np.linalg.norm(top), np.linalg.norm(base)
    if base_width < EPS:
        raise ValueError("The points b and c are the same point.")
    right = base / base_width
    if np.linalg.norm(np.cross(a1 - b, right)) < EPS:         # the distance of a1 from the base
        raise ValueError("The points are on one line.")

    left_side, right_side = np.linalg.norm(b - a1), np.linalg.norm(c - a2)
    if abs(left_side - right_side) >= EPS:
        raise ValueError(f"The two sides are not equal: {left_side:.3f} and {right_side:.3f}.")
    if len(points) == 3:
        return

    normal = np.cross(b - a1, base)
    if abs(top @ normal) / np.linalg.norm(normal) >= EPS:     # the distance of a2 from the plane of the others
        raise ValueError("The 4 points are not on one plane.")
    if np.linalg.norm(np.cross(top, right)) >= EPS:
        raise ValueError("The top is not parallel to the base.")
    if top @ right <= -EPS:
        raise ValueError("The sides cross each other: a1 and a2 are swapped.")
    if top_width > base_width + EPS:
        raise ValueError("The top is longer than the base.")
    down = (b + c) / 2 - (a1 + a2) / 2
    if abs(down @ right) > EPS * left_side:                   # a parallelogram, for example
        raise ValueError("The frame leans to one side.")
