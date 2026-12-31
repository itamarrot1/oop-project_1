"""Chooses where the slices are computed: on the GPU if there is one that works, and otherwise on the CPU."""
from src.DenseMatrix3D import DenseMatrix3D
from src.Projection import project_plane_to_2d

DEVICES = ("auto", "cpu", "gpu")


class CpuProjector:
    """Computes the slices with NumPy."""

    def __init__(self, volume: DenseMatrix3D):
        self.name = "CPU"
        self.volume_on_cpu = volume

    def project(self, plane, resolution=256):
        return project_plane_to_2d(plane, self.volume_on_cpu, resolution)


def create_projector(volume: DenseMatrix3D, device: str = "auto"):
    """An object whose project(plane, resolution) returns an image. device is auto, cpu or gpu."""
    if device not in DEVICES:
        raise ValueError(f"The device must be one of {', '.join(DEVICES)}, and not '{device}'")
    if device == "cpu":
        return CpuProjector(volume)
    try:
        from src.GpuProjection import GpuProjector
        return GpuProjector(volume)
    except Exception as error:
        if device == "gpu":
            raise RuntimeError(f"The GPU cannot be used: {error}") from error
        print(f"Using the CPU, because the GPU cannot be used: {str(error).splitlines()[0]}")
        return CpuProjector(volume)
