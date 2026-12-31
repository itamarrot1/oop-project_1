"""Checks that the GPU gives exactly the images of the CPU. Without a suitable GPU, these tests are skipped."""
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from src import GpuProjection
from src.CSVPointLoader import CSVPointLoader
from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import Plane
from src.Projection import project_plane_to_2d
from src.VolumeLoader import VolumeLoader
from src.projector import create_projector

SQUARE = [(5, 5, 20), (5, 45, 20), (45, 5, 20), (45, 45, 20)]


@pytest.fixture(scope="module")
def gpu():
    """Creates a projector on the GPU, or skips the test."""
    try:
        create_projector(DenseMatrix3D(np.zeros((2, 2, 2), np.uint8)), "gpu")
    except RuntimeError as error:
        pytest.skip(str(error).splitlines()[0])
    return lambda volume: create_projector(volume, "gpu")


@pytest.mark.parametrize("nrrd, csv", [("MRHead_1", "head"), ("croissant", "croissant"), ("biscuit_cake", "biscuit_cake")])
def test_all_the_planes_are_equal(gpu, nrrd, csv):
    volume = DenseMatrix3D(VolumeLoader(f"data/nrrd/{nrrd}.nrrd").load())
    projector = gpu(volume)
    planes = CSVPointLoader(f"data/csvFiles/{csv}.csv").load_planes()
    for number, plane in enumerate(planes):
        assert np.array_equal(projector.project(plane), project_plane_to_2d(plane, volume)), f"plane {number + 1}"


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.int16, np.uint32, np.float32, ">i2"])
@pytest.mark.parametrize("order", ["C", "F"])
def test_every_kind_of_volume(gpu, dtype, order):
    """The 3 sizes are different, so an error in the order of the axes gives a different image."""
    data = np.random.default_rng(1).integers(0, 250, (50, 60, 30)).astype(dtype, order=order)
    volume = DenseMatrix3D(data)
    planes = [SQUARE, [(25, -9, 10), (3, 70, 25), (47, 70, 25)], [(5, 5, 900), (5, 45, 900), (45, 5, 900), (45, 45, 900)]]
    projector = gpu(volume)
    for points in planes:
        for resolution in (31, 300):
            image = projector.project(Plane(points), resolution)
            assert np.array_equal(image, project_plane_to_2d(Plane(points), volume, resolution))


def test_without_a_gpu_the_cpu_is_used(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "cupy", None)            # importing CuPy fails
    volume = DenseMatrix3D(np.ones((50, 50, 50), np.uint8))
    projector = create_projector(volume, "auto")
    assert projector.name == "CPU" and "Using the CPU" in capsys.readouterr().out
    assert np.array_equal(projector.project(Plane(SQUARE)), project_plane_to_2d(Plane(SQUARE), volume))
    with pytest.raises(RuntimeError, match="GPU"):
        create_projector(volume, "gpu")


@pytest.mark.parametrize("driver, package, message", [
    (None, "cupy-cuda11x", "no NVIDIA driver"),
    ((11, 5), "cupy-cuda13x", "supports only CUDA 11.5"),
    ((13, 0), "cupy-cuda13x", None),
    ((13, 0), "cupy-cuda11x", None),
])
def test_package_must_fit_the_driver(monkeypatch, driver, package, message):
    """A package that is too new for the driver crashes Python, so it must be found before it is used."""
    monkeypatch.setattr(GpuProjection, "driver_cuda_version", lambda: driver)
    installed = [SimpleNamespace(metadata={"Name": name}) for name in ("numpy", package)]
    monkeypatch.setattr(GpuProjection.importlib.metadata, "distributions", lambda: installed)
    if message is None:
        return GpuProjection.check_driver()
    with pytest.raises(ImportError, match=message):
        GpuProjection.check_driver()


def test_unknown_device():
    with pytest.raises(ValueError, match="auto, cpu, gpu"):
        create_projector(DenseMatrix3D(np.ones((2, 2, 2), np.uint8)), "tpu")
