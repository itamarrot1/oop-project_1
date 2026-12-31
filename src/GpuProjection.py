"""Computes the slices on an NVIDIA GPU, with CuPy. The images are the same as those of src/Projection.py.

This is the only file that knows about CuPy. The same code works with the CuPy package of any CUDA version.
"""
import ctypes
import importlib.metadata
import importlib.util
import os
import re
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


def driver_cuda_version():
    """The newest CUDA version that the NVIDIA driver supports, for example (11, 5). None without a driver."""
    try:
        driver = ctypes.WinDLL("nvcuda.dll") if os.name == "nt" else ctypes.CDLL("libcuda.so.1")
    except OSError:
        return None
    version = ctypes.c_int()
    if driver.cuDriverGetVersion(ctypes.byref(version)):
        return None
    return version.value // 1000, version.value % 1000 // 10


def check_driver():
    """
    Raises an error if the installed CuPy package is too new for the driver.
    Without this check, CuPy can crash the whole program, and then the CPU could not be used instead.
    """
    driver = driver_cuda_version()
    if driver is None:
        raise ImportError("There is no NVIDIA driver that works")
    names = [package.metadata["Name"] or "" for package in importlib.metadata.distributions()]
    needed = [int(match[1]) for name in names if (match := re.fullmatch(r"cupy-cuda(\d+)x", name))]
    if needed and max(needed) > driver[0]:
        raise ImportError(f"The package cupy-cuda{max(needed)}x is too new: the NVIDIA driver supports only "
                          f"CUDA {driver[0]}.{driver[1]}. Update the driver, or install another package (step 4 in README.md)")


def import_cupy():
    """Imports CuPy, after making sure that it fits the driver, and that Windows can find the files of its compiler."""
    package = importlib.util.find_spec("cupy")
    if package is None:
        raise ImportError("CuPy is not installed")
    check_driver()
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
    import sys

    def short(path):
        name = ctypes.create_unicode_buffer(1024)
        found = ctypes.windll.kernel32.GetShortPathNameW(ctypes.c_wchar_p(str(path)), name, 1024)
        return name.value if found else str(path)

    if not str(packages).isascii():
        sys.path.insert(0, short(packages))
    for folder in [*packages.glob("nvidia/*/bin"), *packages.glob("nvidia/*/bin/x86_64")]:     # CUDA 11 and 12, CUDA 13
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
