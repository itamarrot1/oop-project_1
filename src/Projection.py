import numpy as np

from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import EPS, Plane


def frame_corners(plane: Plane):
    """
    The corners of the frame: a1, a2 at the top and b, c at the base.
    The order in the CSV is a1, b, a2, c. In a triangle (a, b, c) both top corners are a.
    """
    points = plane.get_points_as_numpy()
    if len(points) == 3:
        a, b, c = points
        return a, a, b, c
    a1, b, a2, c = points
    return a1, a2, b, c


def square_around_frame(plane: Plane):
    """
    The square in the volume that the image shows. It surrounds a frame of any shape, with the frame in its center.
    Returns its top left corner, and the vectors along its top side and its left side.
    Both vectors have the same length, so the image is never stretched.
    """
    a1, a2, b, c = frame_corners(plane)
    top, base = (a1 + a2) / 2, (b + c) / 2
    right = (a2 - a1) + (c - b)
    down = base - top
    height, length = np.linalg.norm(down), np.linalg.norm(right)

    side = max(np.linalg.norm(a2 - a1), np.linalg.norm(c - b), height)
    right = right / length * side
    down = down / height * side
    return (top + base) / 2 - right / 2 - down / 2, right, down


def columns_in_frame(plane: Plane, side: float, resolution: int):
    """
    The part of each row that is inside the frame: its first column, and the column after its last one.
    Two points go down together, from a1 to b and from a2 to c. In each row, the frame is between them.
    """
    a1, a2, b, c = frame_corners(plane)
    top_width, base_width = np.linalg.norm(a2 - a1), np.linalg.norm(c - b)
    height = np.linalg.norm((b + c) / 2 - (a1 + a2) / 2)

    from_center = np.linspace(-side / 2, side / 2, resolution)   # the distance of each row and column
    progress = from_center / height + 0.5                        # 0 at the top of the frame, 1 at its base
    width = top_width + progress * (base_width - top_width)      # the distance between the two points
    half = np.where(np.abs(from_center) <= height / 2 + EPS, width / 2 + EPS, -1)     # -1: above or below the frame
    first = np.searchsorted(from_center, -half, side="left")
    end = np.searchsorted(from_center, half, side="right")
    return first, end


def scan_lines(plane: Plane, resolution: int):
    """
    Everything that is needed to compute the pixels of the image, on the CPU or on the GPU:
    the place of the pixel in a row and a column is rows[row] + columns[column],
    and it is inside the frame if first[row] <= column < end[row].
    """
    origin, right, down = square_around_frame(plane)
    steps = np.linspace(0, 1, resolution, dtype=np.float32)[:, np.newaxis]
    first, end = columns_in_frame(plane, np.linalg.norm(right), resolution)
    return origin + steps * down, steps * right, first, end


def project_plane_to_2d(plane: Plane, volume: DenseMatrix3D, resolution: int = 256) -> np.ndarray:
    """
    Creates the image of the part of the volume that is inside the frame of the plane.
    The top of the frame is at the top of the image. Pixels outside the frame or the volume are 0.
    """
    # 1. Find where the rows and the columns of the image lie in the volume
    rows, columns, first, end = scan_lines(plane, resolution)

    # 2. Find the closest voxel of all the pixels together. Shape: (resolution, resolution, 3)
    voxels = np.rint(rows[:, np.newaxis] + columns).astype(np.intp)

    # 3. Choose the pixels that are inside the volume and inside the frame
    in_volume = ((voxels >= 0) & (voxels < volume.shape)).all(axis=-1)
    column = np.arange(resolution)
    in_frame = (column >= first[:, np.newaxis]) & (column < end[:, np.newaxis])
    visible = in_volume & in_frame

    # 4. Copy the values of the visible pixels, and leave the others black
    x, y, z = voxels[visible].T
    values = volume.get_voxels(x, y, z)
    image = np.zeros((resolution, resolution), dtype=values.dtype)
    image[visible] = values
    return image
