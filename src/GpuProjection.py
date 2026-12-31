"""Computes the slices on an NVIDIA GPU, with CuPy. The images are the same as those of src/Projection.py.

This is the only file that knows about CuPy. The same code works with the CuPy package of any CUDA version.
"""
import importlib.util
import os
import warnings
from pathlib import Path

import numpy as np

from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import Plane
from src.Projection import scan_lines

# The GPU runs these lines for all the pixels, many pixels at the same time. i is the number of the pixel.
PIXEL = """
    int row = i / resolution, column = i % resolution;
    value = 0;
    if (column >= first[row] && column < end[row]) {
        int x = (int) rintf(rows[3 * row] + columns[3 * column]);
        int y = (int) rintf(rows[3 * row + 1] + columns[3 * column + 1]);
        int z = (int) rintf(rows[3 * row + 2] + columns[3 * column + 2]);
        if (x >= 0 && x < size_x && y >= 0 && y < size_y && z >= 0 && z < size_z)
            value = volume[((ptrdiff_t) x * size_y + y) * size_z + z];
    }
"""


def import_cupy():
    """Imports CuPy, after making sure that Windows can find the files of its compiler."""
    package = importlib.util.find_spec("cupy")
    if package is None:
        raise ImportError("CuPy is not installed")
    if os.name == "nt":
        help_windows(Path(package.origin).parent.parent)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="CUDA path could not be detected")
        import cupy
    return cupy


def help_windows(packages: Path):
    """
    The compiler of NVIDIA cannot read a path with letters that are not English, for example in Hebrew.
    Windows has also a short English name for each folder, so CuPy is imported from there.
    """
    import ctypes
    import sys

    def short(path):
        name = ctypes.create_unicode_buffer(1024)
        found = ctypes.windll.kernel32.GetShortPathNameW(ctypes.c_wchar_p(str(path)), name, 1024)
        return name.value if found else str(path)

    if not str(packages).isascii():
        sys.path.insert(0, short(packages))
    for folder in packages.glob("nvidia/*/bin"):
        os.add_dll_directory(short(folder))
        os.environ["PATH"] = short(folder) + os.pathsep + os.environ["PATH"]


class GpuProjector:
    """Holds a copy of the volume in the memory of the GPU, and computes slices there."""

    def __init__(self, volume: DenseMatrix3D):
        self.cupy = import_cupy()
        self.name = self.cupy.cuda.runtime.getDeviceProperties(0)["name"].decode()
        self.volume_on_cpu = volume
        self.shape = volume.shape
        data = np.ascontiguousarray(volume._data)
        self.volume = self.cupy.asarray(data.astype(data.dtype.newbyteorder("="), copy=False)).ravel()
        self.kernel = self.cupy.ElementwiseKernel(
            "raw T volume, raw float32 rows, raw float32 columns, raw int32 first, raw int32 end,"
            "int32 resolution, int32 size_x, int32 size_y, int32 size_z", "T value", PIXEL, "project_plane")
        # The first slice is slow, because the code is compiled. It also shows that the GPU really works.
        self.project(Plane([(0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 0)]), 2)

    def project(self, plane: Plane, resolution: int = 256) -> np.ndarray:
        """The same image as project_plane_to_2d, copied back to the memory of the CPU."""
        rows, columns, first, end = scan_lines(plane, resolution)
        send = self.cupy.asarray
        image = self.kernel(self.volume, send(rows), send(columns), send(first.astype(np.int32)),
                            send(end.astype(np.int32)), resolution, *self.shape, size=resolution * resolution)
        return self.cupy.asnumpy(image).reshape(resolution, resolution)
